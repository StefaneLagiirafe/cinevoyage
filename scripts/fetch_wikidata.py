"""Complète le catalogue avec Wikidata (données CC0, réutilisables commercialement).

Pour chaque œuvre de data/catalogue.yaml :
  1. retrouve son identifiant Wikidata (QID) si le champ `wikidata` est vide ;
  2. récupère ses lieux de tournage (P915) et lieux de l'action (P840), ceux de chacun de ses
     films ou épisodes (éléments « fait partie de la série » P179), avec saison et numéro d'épisode ;
  3. écarte les lieux trop vagues pour être visités (pays, régions, villes, villages) ;
  4. écrit le tout dans data/wikidata.json, lu ensuite par build.py.

Le script utilise uniquement l'API classique de Wikidata (wbgetentities, recherche intégrée),
et non le service de requêtes SPARQL : celui-ci est saturé et limite fortement les robots.

Les QID trouvés automatiquement sont marqués "a_verifier" : un mauvais rapprochement
(ex. le film au lieu de la série) se corrige en renseignant `wikidata` dans le catalogue.

Usage : python scripts/fetch_wikidata.py
"""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

import requests
import yaml

RACINE = Path(__file__).resolve().parent.parent
API = "https://www.wikidata.org/w/api.php"
COMMONS = "https://commons.wikimedia.org/w/api.php"
# Wikimedia demande un User-Agent qui permet de contacter l'auteur du robot.
UA = {"User-Agent": "CineVoyage/0.2 (https://github.com/StefaneLagiirafe/cinevoyage) python-requests"}

# Mots attendus dans la description Wikidata selon le type d'œuvre.
INDICES = {
    "film": ("film", "franchise", "series of films", "saga"),
    "serie": ("television series", "série télévisée", "tv series"),
    "livre": ("novel", "roman", "book", "fictional detective", "literary"),
}

# Natures de lieux trop vagues pour une visite. Un lieu qui a une population (P1082) est aussi
# écarté : c'est presque toujours une ville, une région ou un pays, jamais un château ou une rue.
VAGUES = {
    "Q6256", "Q3624078", "Q5107", "Q515", "Q1549591", "Q5119", "Q200250", "Q1637706", "Q486972",
    "Q532", "Q3957", "Q7930989", "Q484170", "Q15284", "Q747074", "Q2074737", "Q1093829", "Q22865",
    "Q82794", "Q35657", "Q107390", "Q10864048", "Q13220204", "Q180673", "Q1907114", "Q123705",
    # Lieux non visitables ou sans intérêt pour un voyageur : studios, aéroports, bases militaires.
    "Q330389", "Q1762059", "Q1135405", "Q1248784", "Q644371", "Q245016", "Q695850", "Q2042028",
    # Étendues trop vastes : mers, fleuves, chaînes de montagnes, déserts, anciens États ou régions.
    "Q165", "Q4022", "Q46831", "Q8514", "Q3024240", "Q1620908",
}


def appel(params: dict, essais: int = 5, url: str = API) -> dict:
    """Requête polie : en cas de limite (429) ou d'erreur serveur, attend puis réessaie."""
    params = {"format": "json", "formatversion": 2, **params}
    for n in range(essais):
        try:
            r = requests.get(url, params=params, headers=UA, timeout=30)
        except requests.RequestException as e:
            attente = 5 * 2 ** n
            print(f"[…] {type(e).__name__}, nouvel essai dans {attente} s")
            time.sleep(attente)
            continue
        if r.status_code in (429, 500, 502, 503, 504):
            attente = int(r.headers.get("Retry-After", "0") or 0) or 5 * 2 ** n
            print(f"[…] {r.status_code} de Wikidata, nouvel essai dans {attente} s")
            time.sleep(min(attente, 120))
            continue
        r.raise_for_status()
        time.sleep(0.5)  # politesse envers l'API
        return r.json()
    raise requests.RequestException(f"Wikidata injoignable après {essais} essais")


def entites(ids: list[str]) -> dict[str, dict]:
    """Fiches Wikidata complètes, par paquets de 50 (limite de l'API)."""
    sortie: dict[str, dict] = {}
    ids = sorted(set(ids))
    for i in range(0, len(ids), 50):
        rep = appel({"action": "wbgetentities", "ids": "|".join(ids[i:i + 50]),
                     "props": "claims|labels", "languages": "fr|mul|en"})
        sortie.update({k: v for k, v in rep.get("entities", {}).items() if "missing" not in v})
    return sortie


def valeurs(entite: dict, prop: str) -> list:
    """Valeurs « normales » d'une propriété (les déclarations dépréciées sont ignorées)."""
    return [c["mainsnak"]["datavalue"]["value"] for c in entite.get("claims", {}).get(prop, [])
            if c.get("rank") != "deprecated" and c["mainsnak"].get("snaktype") == "value"]


def ids_de(entite: dict, prop: str) -> list[str]:
    return [v["id"] for v in valeurs(entite, prop) if isinstance(v, dict) and "id" in v]


def libelle(entite: dict) -> str:
    # « mul » : étiquette multilingue par défaut, que Wikidata utilise de plus en plus à la place de « en ».
    labels = entite.get("labels", {})
    return (labels.get("fr") or labels.get("mul") or labels.get("en") or {}).get("value", entite.get("id", ""))


def qualificatif_numero(declaration: dict) -> int | None:
    for q in declaration.get("qualifiers", {}).get("P1545", []):
        v = q.get("datavalue", {}).get("value", "")
        if str(v).isdigit():
            return int(v)
    return None


def chercher_qid(oeuvre: dict) -> str | None:
    """Cherche le QID par le titre original, en filtrant sur la description."""
    for langue, titre in (("en", oeuvre["titre_original"]), ("fr", oeuvre["titre"])):
        rep = appel({"action": "wbsearchentities", "search": titre, "language": langue,
                     "type": "item", "limit": 10})
        for res in rep.get("search", []):
            desc = (res.get("description") or "").lower()
            if any(mot in desc for mot in INDICES[oeuvre["type"]]):
                return res["id"]
    return None


def parties(qid: str) -> list[str]:
    """Films ou épisodes déclarés « fait partie de la série » de l'œuvre, via la recherche intégrée."""
    trouves, decalage = [], 0
    while decalage is not None and decalage < 2000:
        rep = appel({"action": "query", "list": "search", "srsearch": f"haswbstatement:P179={qid}",
                     "srnamespace": 0, "srlimit": 500, "sroffset": decalage, "srinfo": "", "srprop": ""})
        trouves += [r["title"] for r in rep.get("query", {}).get("search", [])]
        decalage = rep.get("continue", {}).get("sroffset")
    return trouves


def lieux_oeuvre(qid: str) -> list[dict]:
    oeuvre = entites([qid]).get(qid, {})
    ids_parties = parties(qid)
    fiches_parties = entites(ids_parties) if ids_parties else {}

    # Lieux (id → propriété) et apparitions (id du lieu → liste des parties où il apparaît).
    lieux: dict[str, str] = {}
    apparitions: dict[str, list[dict]] = {}
    saisons_a_lire: set[str] = set()
    episodes: dict[str, dict] = {}
    for prop, nature in (("P915", "tournage"), ("P840", "action")):
        for l in ids_de(oeuvre, prop):
            lieux.setdefault(l, nature)
    for pid, fiche in fiches_parties.items():
        app = {"qid": pid, "titre": libelle(fiche), "saison": None, "episode": None, "_saison_id": None}
        for decl in fiche.get("claims", {}).get("P4908", []):  # saison, avec le numéro d'épisode
            if decl["mainsnak"].get("snaktype") == "value":
                app["_saison_id"] = decl["mainsnak"]["datavalue"]["value"]["id"]
                app["episode"] = qualificatif_numero(decl)
                saisons_a_lire.add(app["_saison_id"])
                break
        episodes[pid] = app
        for prop, nature in (("P915", "tournage"), ("P840", "action")):
            for l in ids_de(fiche, prop):
                lieux.setdefault(l, nature)
                if app not in apparitions.setdefault(l, []):
                    apparitions[l].append(app)

    # Numéro de chaque saison dans la série (qualificatif P1545 de sa déclaration P179).
    if saisons_a_lire:
        for sid, saison in entites(list(saisons_a_lire)).items():
            numero = next((qualificatif_numero(d) for d in saison.get("claims", {}).get("P179", [])
                           if qualificatif_numero(d)), None)
            for app in episodes.values():
                if app["_saison_id"] == sid:
                    app["saison"] = numero

    sortie = []
    for lid, fiche in entites(list(lieux)).items():
        coords = valeurs(fiche, "P625")
        if not coords or set(ids_de(fiche, "P31")) & VAGUES or valeurs(fiche, "P1082"):
            continue
        image = valeurs(fiche, "P18")
        apps = [{k: v for k, v in a.items() if not k.startswith("_")} for a in apparitions.get(lid, [])]
        apps.sort(key=lambda a: (a["saison"] or 0, a["episode"] or 0, a["titre"]))
        sortie.append({
            "qid": lid,
            "nom": libelle(fiche),
            "lat": round(coords[0]["latitude"], 5),
            "lon": round(coords[0]["longitude"], 5),
            "propriete": lieux[lid],
            "image": image[0] if image else None,  # nom du fichier Commons, complété par photos_commons()
            "apparitions": apps,
        })
    print(f"  {qid} : {len(ids_parties)} films ou épisodes, {len(lieux)} lieux trouvés, "
          f"{len(sortie)} gardés, {sum(1 for l in sortie if l['apparitions'])} avec épisode")
    return sortie


def texte_brut(html: str) -> str:
    """Le champ « Artist » de Commons est du HTML (liens, balises) : on garde le texte."""
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html or "")).strip()


def photos_commons(fichiers: set[str]) -> dict[str, dict]:
    """Miniature, page, auteur et licence de chaque photo, par paquets de 50 (API de Commons)."""
    infos: dict[str, dict] = {}
    liste = sorted(fichiers)
    for i in range(0, len(liste), 50):
        rep = appel({"action": "query", "prop": "imageinfo", "iiprop": "url|extmetadata", "iiurlwidth": 480,
                     "iiextmetadatafilter": "Artist|LicenseShortName|LicenseUrl",
                     "titles": "|".join(f"File:{f}" for f in liste[i:i + 50])}, url=COMMONS)
        for page in rep.get("query", {}).get("pages", []):
            ii = (page.get("imageinfo") or [{}])[0]
            meta = ii.get("extmetadata", {})
            if not ii.get("thumburl"):
                continue
            infos[page["title"].removeprefix("File:")] = {
                "miniature": ii["thumburl"],
                "page": ii.get("descriptionurl"),
                "auteur": texte_brut(meta.get("Artist", {}).get("value", ""))[:120] or "Auteur inconnu",
                "licence": meta.get("LicenseShortName", {}).get("value", ""),
                "licence_url": meta.get("LicenseUrl", {}).get("value", ""),
            }
    return infos


def main() -> None:
    catalogue = yaml.safe_load((RACINE / "data/catalogue.yaml").read_text(encoding="utf-8"))
    cache_path = RACINE / "data/wikidata.json"
    cache = json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.exists() else {}

    resultat = {}
    for o in catalogue["oeuvres"]:
        precedent = cache.get(o["slug"], {})
        qid = o.get("wikidata") or precedent.get("qid")
        auto = not o.get("wikidata")
        try:
            qid = qid or chercher_qid(o)
            if not qid:
                print(f"[!] Aucun QID trouvé pour {o['titre']}")
                continue
            lieux = lieux_oeuvre(qid)
        except (requests.RequestException, KeyError, ValueError) as e:
            # Une œuvre en échec garde ses données précédentes et n'arrête pas les autres.
            print(f"[!] {o['titre']} : {e} ; version précédente conservée")
            if precedent:
                resultat[o["slug"]] = precedent
            continue
        # Les QID trouvés sont enregistrés : le prochain passage ne les recherche plus.
        resultat[o["slug"]] = {"qid": qid, "a_verifier": auto, "lieux": lieux}

    # Photos : on ne garde que celles dont l'auteur et la licence sont connus (crédit obligatoire).
    fichiers = {l["image"] for v in resultat.values() for l in v["lieux"] if isinstance(l.get("image"), str)}
    try:
        infos = photos_commons(fichiers)
    except requests.RequestException as e:
        print(f"[!] Crédits des photos indisponibles, photos non affichées : {e}")
        infos = {}
    for v in resultat.values():
        for l in v["lieux"]:
            if isinstance(l.get("image"), str):
                info = infos.get(l["image"].replace("_", " ")) or infos.get(l["image"])
                l["photo"] = info if info and info["licence"] else None
            l.pop("image", None)

    cache_path.write_text(json.dumps(resultat, ensure_ascii=False, indent=1), encoding="utf-8")
    total = sum(len(v["lieux"]) for v in resultat.values())
    avec = sum(1 for v in resultat.values() for l in v["lieux"] if l.get("apparitions"))
    photos = sum(1 for v in resultat.values() for l in v["lieux"] if l.get("photo"))
    print(f"{len(resultat)} œuvres rapprochées, {total} lieux Wikidata enregistrés, {avec} avec film ou épisode, "
          f"{photos} avec photo créditée.")


if __name__ == "__main__":
    main()
