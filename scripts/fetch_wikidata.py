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


# Trois requêtes simples par œuvre, plutôt qu'une grosse requête qui dépasse le délai de Wikidata.
# 1. Lieux rattachés directement à l'œuvre (tournage P915, action P840).
REQUETE_DIRECTS = """
SELECT ?lieu ?lieuLabel ?coord ?image ?tournage WHERE {
  { wd:%(qid)s wdt:P915 ?lieu . BIND(true AS ?tournage) }
  UNION { wd:%(qid)s wdt:P840 ?lieu . BIND(false AS ?tournage) }
  ?lieu wdt:P625 ?coord .
  OPTIONAL { ?lieu wdt:P18 ?image . }
  SERVICE wikibase:label { bd:serviceParam wikibase:language "fr,en". }
}
"""
# 2. Lieux des films ou épisodes qui font partie de l'œuvre (P179 « fait partie de la série »).
REQUETE_PARTIES = """
SELECT ?partie ?partieLabel ?lieu ?lieuLabel ?coord ?image ?tournage WHERE {
  ?partie wdt:P179 wd:%(qid)s .
  { ?partie wdt:P915 ?lieu . BIND(true AS ?tournage) }
  UNION { ?partie wdt:P840 ?lieu . BIND(false AS ?tournage) }
  ?lieu wdt:P625 ?coord .
  OPTIONAL { ?lieu wdt:P18 ?image . }
  SERVICE wikibase:label { bd:serviceParam wikibase:language "fr,en". }
}
"""
# 3. Numéros de saison et d'épisode, seulement pour les épisodes trouvés à l'étape 2.
REQUETE_NUMEROS = """
SELECT ?partie ?numEp ?numSaison WHERE {
  VALUES ?partie { %s }
  ?partie p:P4908 ?st . ?st pq:P1545 ?numEp ; ps:P4908 ?saison .
  OPTIONAL { ?saison p:P179 ?ss . ?ss pq:P1545 ?numSaison . }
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


def sparql(requete: str, etiquette: str) -> list[dict]:
    debut = time.monotonic()
    r = appel("GET", SPARQL, params={"query": requete, "format": "json"}, timeout=65)
    lignes = r.json()["results"]["bindings"]
    print(f"    {etiquette} : {len(lignes)} lignes en {time.monotonic() - debut:.1f} s")
    time.sleep(1)  # politesse envers le service
    return lignes


def lieux_oeuvre(qid: str) -> list[dict]:
    print(f"  {qid}")
    index: dict[str, dict] = {}

    def entree(b: dict) -> dict:
        lieu = dernier(b["lieu"]["value"])
        if lieu not in index:
            lon, lat = b["coord"]["value"].removeprefix("Point(").rstrip(")").split()
            image = b.get("image", {}).get("value")
            index[lieu] = {
                "qid": lieu,
                "nom": b["lieuLabel"]["value"],
                "lat": round(float(lat), 5),
                "lon": round(float(lon), 5),
                "propriete": "tournage" if b["tournage"]["value"] == "true" else "action",
                # Special:FilePath redirige vers la miniature ; la licence est sur la page du fichier.
                "image": f"{image}?width=640" if image else None,
                "apparitions": [],  # films d'une saga ou épisodes d'une série où apparaît le lieu
            }
        return index[lieu]

    for b in sparql(REQUETE_DIRECTS % {"qid": qid}, "lieux directs"):
        entree(b)
    parties: dict[str, dict] = {}
    for b in sparql(REQUETE_PARTIES % {"qid": qid}, "lieux des films ou épisodes"):
        pq = dernier(b["partie"]["value"])
        app = parties.setdefault(pq, {"qid": pq, "titre": b.get("partieLabel", {}).get("value", ""),
                                      "saison": None, "episode": None})
        e = entree(b)
        if app not in e["apparitions"]:
            e["apparitions"].append(app)  # même objet partagé : les numéros s'y ajoutent ensuite
    if parties:
        liste = sorted(parties)
        for i in range(0, len(liste), 200):
            for b in sparql(REQUETE_NUMEROS % " ".join(f"wd:{q}" for q in liste[i:i + 200]), "numéros d'épisode"):
                app = parties[dernier(b["partie"]["value"])]
                app["episode"] = nombre(b, "numEp")
                app["saison"] = nombre(b, "numSaison") or app["saison"]
    for l in index.values():
        l["apparitions"] = [dict(a) for a in l["apparitions"]]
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
