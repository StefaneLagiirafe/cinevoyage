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
UA = {"User-Agent": "CineVoyage/0.1 (prototype de site de ciné-tourisme)"}

# Mots attendus dans la description Wikidata selon le type d'œuvre.
INDICES = {
    "film": ("film", "franchise", "series of films", "saga"),
    "serie": ("television series", "série télévisée", "tv series"),
    "livre": ("novel", "roman", "book", "fictional detective", "literary"),
}


def chercher_qid(oeuvre: dict) -> str | None:
    """Cherche le QID par le titre original, en filtrant sur la description."""
    for langue, titre in (("en", oeuvre["titre_original"]), ("fr", oeuvre["titre"])):
        r = requests.get(API, params={
            "action": "wbsearchentities", "search": titre, "language": langue,
            "type": "item", "limit": 10, "format": "json",
        }, headers=UA, timeout=30)
        r.raise_for_status()
        for res in r.json().get("search", []):
            desc = (res.get("description") or "").lower()
            if any(mot in desc for mot in INDICES[oeuvre["type"]]):
                return res["id"]
    return None


REQUETE = """
SELECT ?oeuvre ?prop ?lieu ?lieuLabel ?coord ?image WHERE {
  VALUES ?oeuvre { %s }
  VALUES ?prop { wdt:P915 wdt:P840 }
  ?oeuvre ?prop ?lieu .
  ?lieu wdt:P625 ?coord .
  FILTER NOT EXISTS { ?lieu wdt:P31 wd:Q6256 }   # exclut les pays entiers
  OPTIONAL { ?lieu wdt:P18 ?image . }
  SERVICE wikibase:label { bd:serviceParam wikibase:language "fr,en". }
}
"""


def lieux_wikidata(qids: list[str]) -> dict[str, list[dict]]:
    r = requests.get(SPARQL, params={
        "query": REQUETE % " ".join(f"wd:{q}" for q in qids), "format": "json",
    }, headers=UA, timeout=120)
    r.raise_for_status()
    sortie: dict[str, list[dict]] = {}
    vus = set()
    for b in r.json()["results"]["bindings"]:
        qid = b["oeuvre"]["value"].rsplit("/", 1)[1]
        lieu = b["lieu"]["value"].rsplit("/", 1)[1]
        if (qid, lieu) in vus:
            continue
        vus.add((qid, lieu))
        lon, lat = b["coord"]["value"].removeprefix("Point(").rstrip(")").split()
        image = b.get("image", {}).get("value")
        sortie.setdefault(qid, []).append({
            "qid": lieu,
            "nom": b["lieuLabel"]["value"],
            "lat": round(float(lat), 5),
            "lon": round(float(lon), 5),
            "propriete": "tournage" if b["prop"]["value"].endswith("P915") else "action",
            # Special:FilePath redirige vers la miniature ; la licence est sur la page du fichier.
            "image": f"{image}?width=640" if image else None,
        })
    return sortie


def main() -> None:
    catalogue = yaml.safe_load((RACINE / "data/catalogue.yaml").read_text(encoding="utf-8"))
    cache_path = RACINE / "data/wikidata.json"
    cache = json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.exists() else {}

    correspondances = {}
    for o in catalogue["oeuvres"]:
        qid = o.get("wikidata") or cache.get(o["slug"], {}).get("qid")
        auto = not o.get("wikidata")
        if not qid:
            qid = chercher_qid(o)
            time.sleep(0.5)  # politesse envers l'API
        if qid:
            correspondances[o["slug"]] = (qid, auto)
        else:
            print(f"[!] Aucun QID trouvé pour {o['titre']}")

    lieux = lieux_wikidata([q for q, _ in correspondances.values()]) if correspondances else {}
    resultat = {
        slug: {"qid": qid, "a_verifier": auto, "lieux": lieux.get(qid, [])}
        for slug, (qid, auto) in correspondances.items()
    }
    cache_path.write_text(json.dumps(resultat, ensure_ascii=False, indent=1), encoding="utf-8")
    total = sum(len(v["lieux"]) for v in resultat.values())
    print(f"{len(resultat)} œuvres rapprochées, {total} lieux Wikidata enregistrés.")


if __name__ == "__main__":
    main()
