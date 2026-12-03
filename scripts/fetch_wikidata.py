"""Complète le catalogue avec Wikidata (données CC0, réutilisables commercialement).

Pour chaque œuvre de data/catalogue.yaml :
  1. retrouve son identifiant Wikidata (QID) si le champ `wikidata` est vide ;
  2. récupère ses lieux de tournage (P915) et lieux de l'action (P840) avec coordonnées (P625)
     et photo Wikimedia Commons (P18) ;
  3. écrit le tout dans data/wikidata.json, lu ensuite par build.py.

Les QID trouvés automatiquement sont marqués "a_verifier" : un mauvais rapprochement
(ex. le film au lieu de la série) se corrige en renseignant `wikidata` dans le catalogue.

Usage : python scripts/fetch_wikidata.py
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import requests
import yaml

RACINE = Path(__file__).resolve().parent.parent
SPARQL = "https://query.wikidata.org/sparql"
API = "https://www.wikidata.org/w/api.php"
# Wikimedia demande un User-Agent qui permet de contacter l'auteur du robot.
UA = {"User-Agent": "CineVoyage/0.1 (https://github.com/StefaneLagiirafe/cinevoyage) python-requests"}


def appel(methode: str, url: str, essais: int = 5, **kwargs) -> requests.Response:
    """Requête polie : en cas de limite (429) ou d'erreur serveur, attend puis réessaie."""
    for n in range(essais):
        r = requests.request(methode, url, headers=UA, **kwargs)
        if r.status_code not in (429, 500, 502, 503, 504):
            r.raise_for_status()
            return r
        attente = int(r.headers.get("Retry-After", "0") or 0) or 5 * 2 ** n
        print(f"[…] {r.status_code} de Wikidata, nouvel essai dans {attente} s")
        time.sleep(min(attente, 120))
    r.raise_for_status()
    return r

# Mots attendus dans la description Wikidata selon le type d'œuvre.
INDICES = {
    "film": ("film", "franchise", "series of films", "saga"),
    "serie": ("television series", "série télévisée", "tv series"),
    "livre": ("novel", "roman", "book", "fictional detective", "literary"),
}


def chercher_qid(oeuvre: dict) -> str | None:
    """Cherche le QID par le titre original, en filtrant sur la description."""
    for langue, titre in (("en", oeuvre["titre_original"]), ("fr", oeuvre["titre"])):
        r = appel("GET", API, params={
            "action": "wbsearchentities", "search": titre, "language": langue,
            "type": "item", "limit": 10, "format": "json",
        }, timeout=30)
        time.sleep(1.5)  # politesse envers l'API
        for res in r.json().get("search", []):
            desc = (res.get("description") or "").lower()
            if any(mot in desc for mot in INDICES[oeuvre["type"]]):
                return res["id"]
    return None


# Une requête légère par œuvre : ses lieux, et ceux de chacun de ses films ou épisodes.
REQUETE_LIEUX = """
SELECT ?prop ?lieu ?lieuLabel ?coord ?image ?partie ?partieLabel ?numSaison ?numEp WHERE {
  VALUES ?prop { wdt:P915 wdt:P840 }
  # L'œuvre elle-même, ou chaque film / épisode d'une saga (P179 « fait partie de la série »).
  { wd:%(qid)s ?prop ?lieu . }
  UNION
  {
    ?partie wdt:P179 wd:%(qid)s . ?partie ?prop ?lieu .
    # Pour un épisode : sa saison (P4908) avec son numéro dans la saison (qualificatif P1545),
    # et le numéro de la saison dans la série. Placé DANS cette branche, où ?partie est connu :
    # dehors, ?partie serait libre et la requête parcourrait tous les épisodes de Wikidata.
    OPTIONAL {
      ?partie p:P4908 ?st . ?st pq:P1545 ?numEp ; ps:P4908 ?saison .
      OPTIONAL { ?saison p:P179 ?ss . ?ss pq:P1545 ?numSaison . }
    }
  }
  ?lieu wdt:P625 ?coord .
  OPTIONAL { ?lieu wdt:P18 ?image . }
  SERVICE wikibase:label { bd:serviceParam wikibase:language "fr,en". }
}
"""

# Puis une seule requête pour repérer, parmi les lieux trouvés, ceux trop vagues pour être visités.
REQUETE_VAGUES = """
SELECT DISTINCT ?lieu WHERE {
  VALUES ?lieu { %s }
  VALUES ?classe { wd:Q56061 wd:Q486972 wd:Q82794 }  # entité administrative, établissement humain, région
  ?lieu wdt:P31/wdt:P279* ?classe .
}
"""

nombre = lambda b, cle: int(b[cle]["value"]) if b.get(cle, {}).get("value", "").isdigit() else None
dernier = lambda uri: uri.rsplit("/", 1)[1]


def lieux_oeuvre(qid: str) -> list[dict]:
    r = appel("GET", SPARQL, params={"query": REQUETE_LIEUX % {"qid": qid}, "format": "json"}, timeout=60)
    index: dict[str, dict] = {}
    for b in r.json()["results"]["bindings"]:
        lieu = dernier(b["lieu"]["value"])
        entree = index.get(lieu)
        if entree is None:
            lon, lat = b["coord"]["value"].removeprefix("Point(").rstrip(")").split()
            image = b.get("image", {}).get("value")
            entree = index[lieu] = {
                "qid": lieu,
                "nom": b["lieuLabel"]["value"],
                "lat": round(float(lat), 5),
                "lon": round(float(lon), 5),
                "propriete": "tournage" if b["prop"]["value"].endswith("P915") else "action",
                # Special:FilePath redirige vers la miniature ; la licence est sur la page du fichier.
                "image": f"{image}?width=640" if image else None,
                "apparitions": [],  # films d'une saga ou épisodes d'une série où apparaît le lieu
            }
        if "partie" in b:
            app = {"qid": dernier(b["partie"]["value"]), "titre": b.get("partieLabel", {}).get("value", ""),
                   "saison": nombre(b, "numSaison"), "episode": nombre(b, "numEp")}
            if app not in entree["apparitions"]:
                entree["apparitions"].append(app)
    for l in index.values():
        l["apparitions"].sort(key=lambda a: (a["saison"] or 0, a["episode"] or 0, a["titre"]))
    return list(index.values())


def lieux_vagues(qids: set[str]) -> set[str]:
    vagues: set[str] = set()
    liste = sorted(qids)
    for i in range(0, len(liste), 150):  # par paquets, pour garder des requêtes courtes
        r = appel("GET", SPARQL, params={
            "query": REQUETE_VAGUES % " ".join(f"wd:{q}" for q in liste[i:i + 150]), "format": "json",
        }, timeout=60)
        vagues |= {dernier(b["lieu"]["value"]) for b in r.json()["results"]["bindings"]}
        time.sleep(1)
    return vagues


def main() -> None:
    catalogue = yaml.safe_load((RACINE / "data/catalogue.yaml").read_text(encoding="utf-8"))
    cache_path = RACINE / "data/wikidata.json"
    cache = json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.exists() else {}

    correspondances = {}
    for o in catalogue["oeuvres"]:
        qid = o.get("wikidata") or cache.get(o["slug"], {}).get("qid")
        auto = not o.get("wikidata")
        if not qid:
            try:
                qid = chercher_qid(o)
            except requests.RequestException as e:  # une œuvre en échec n'arrête pas les autres
                print(f"[!] Recherche impossible pour {o['titre']} : {e}")
        if qid:
            correspondances[o["slug"]] = (qid, auto)
        else:
            print(f"[!] Aucun QID trouvé pour {o['titre']}")

    precedent = {v["qid"]: v["lieux"] for v in cache.values() if v.get("qid")}
    lieux: dict[str, list[dict]] = {}
    for qid, _ in correspondances.values():
        try:
            lieux[qid] = lieux_oeuvre(qid)
        except requests.RequestException as e:  # une œuvre en échec garde ses lieux précédents
            print(f"[!] Lieux de {qid} indisponibles, version précédente conservée : {e}")
            lieux[qid] = precedent.get(qid, [])
        time.sleep(1)
    try:
        vagues = lieux_vagues({l["qid"] for ls in lieux.values() for l in ls})
        lieux = {q: [l for l in ls if l["qid"] not in vagues] for q, ls in lieux.items()}
    except requests.RequestException as e:
        print(f"[!] Tri des lieux vagues impossible, lieux gardés tels quels : {e}")
    # Les QID trouvés sont enregistrés même sans lieux : le prochain passage ne les recherche plus.
    resultat = {
        slug: {"qid": qid, "a_verifier": auto, "lieux": lieux.get(qid, [])}
        for slug, (qid, auto) in correspondances.items()
    }
    cache_path.write_text(json.dumps(resultat, ensure_ascii=False, indent=1), encoding="utf-8")
    total = sum(len(v["lieux"]) for v in resultat.values())
    print(f"{len(resultat)} œuvres rapprochées, {total} lieux Wikidata enregistrés.")


if __name__ == "__main__":
    main()
