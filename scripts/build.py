"""Construit le site statique dans dist/.

Entrées : config.yaml, data/catalogue.yaml, et s'ils existent data/wikidata.json, data/offres.json.
Sorties :
  dist/index.html                  carte + catalogue + fiches (navigation par #ancre)
  dist/oeuvres/<slug>/index.html   une page statique par œuvre, pour le référencement
  dist/sitemap.xml, dist/robots.txt, dist/assets/...

Options :
  --apercu   version pour l'aperçu claude.ai : pas de tuiles OpenStreetMap ni de pages par œuvre.

Usage : python scripts/build.py [--apercu]
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import unicodedata
import shutil
from datetime import date
from pathlib import Path
from urllib.parse import quote_plus, urlencode

import yaml
from jinja2 import Environment, FileSystemLoader, select_autoescape

RACINE = Path(__file__).resolve().parent.parent
TYPES = {"film": "Film", "serie": "Série", "livre": "Livre"}
ACCES = {
    "libre": "Accès libre",
    "payant": "Entrée payante",
    "exterieur": "Visible de l'extérieur",
    "restreint": "Accès restreint",
}


def lire_json(chemin: Path) -> dict:
    return json.loads(chemin.read_text(encoding="utf-8")) if chemin.exists() else {}


def distance_m(a: dict, b: dict) -> float:
    """Distance approximative en mètres entre deux points."""
    dx = math.radians(b["lon"] - a["lon"]) * math.cos(math.radians((a["lat"] + b["lat"]) / 2))
    dy = math.radians(b["lat"] - a["lat"])
    return 6_371_000 * math.hypot(dx, dy)


def lien_recherche(modele: dict, mots: str) -> str:
    url = modele["url"].format(q=quote_plus(mots))
    aff = modele.get("param_affiliation") or {}
    valeur = os.environ.get(aff.get("env", ""), "")
    if valeur:
        url += ("&" if "?" in url else "?") + urlencode({aff["nom"]: valeur})
    return url


MOTS_VIDES = {"de", "du", "des", "la", "le", "les", "the", "of", "and", "et", "set", "movie",
              "plateau", "tournage", "mount", "mont", "chateau", "castle", "place", "jardin", "palais",
              "royal", "rue", "parvis", "square", "pont", "gare", "musee", "museum", "eglise",
              "cathedrale", "chapelle", "parc", "national", "lacs", "plage", "port", "harbour", "hotel",
              "cafe", "house", "hall", "street", "road", "avenue", "boulevard", "quai", "saint", "sainte"}


def mots(nom: str) -> set[str]:
    nom = unicodedata.normalize("NFD", nom.lower())
    nom = "".join(c for c in nom if not unicodedata.combining(c))
    return {m for m in re.findall(r"[a-z0-9]+", nom) if len(m) > 3 and m not in MOTS_VIDES} or {nom}


def meme_nom(a: dict, b: dict) -> bool:
    """Même nom (un mot significatif commun) à moins de 20 km."""
    return distance_m(a, b) <= 20_000 and bool(mots(a["nom"]) & mots(b["nom"]))


def meme_lieu(a: dict, b: dict) -> bool:
    """Même endroit : même nom, ou moins de 50 m d'écart."""
    return meme_nom(a, b) or distance_m(a, b) <= 50


def libelle_apparition(a: dict, type_oeuvre: str, titre_oeuvre: str = "") -> str:
    """« Saison 2, épisode 1 · Le Nord se souvient » pour un épisode, le titre pour un film."""
    titre = a.get("titre", "")
    # « Le Seigneur des anneaux : Les Deux Tours » → « Les Deux Tours » sur la fiche de l'œuvre.
    # Retiré seulement s'il est suivi de deux-points : « Harry Potter à l'école des sorciers » reste entier.
    if titre_oeuvre and titre.lower().startswith(titre_oeuvre.lower()):
        reste = titre[len(titre_oeuvre):]
        if reste.lstrip().startswith(":") and len(reste.strip(" :")) > 3:
            titre = reste.strip(" :")
    if a.get("saison") and a.get("episode"):
        return f"Saison {a['saison']}, épisode {a['episode']}" + (f" · {titre}" if titre else "")
    if a.get("episode") and type_oeuvre == "serie":
        return f"Épisode {a['episode']}" + (f" · {titre}" if titre else "")
    return titre


def assembler(config: dict) -> list[dict]:
    catalogue = yaml.safe_load((RACINE / "data/catalogue.yaml").read_text(encoding="utf-8"))
    wikidata = lire_json(RACINE / "data/wikidata.json")
    # Descriptions de scènes rédigées pour les lieux venus de Wikidata, par œuvre puis par QID du lieu.
    chemin_scenes = RACINE / "data/scenes.yaml"
    scenes = (yaml.safe_load(chemin_scenes.read_text(encoding="utf-8")) or {}) if chemin_scenes.exists() else {}
    offres_api = lire_json(RACINE / "data/offres.json")

    oeuvres = []
    for o in catalogue["oeuvres"]:
        lieux = [dict(l, source="catalogue", apparitions=[]) for l in o.get("lieux", [])]
        # Ajoute les lieux Wikidata absents du catalogue (à plus de 300 m d'un lieu connu) ;
        # pour un lieu déjà connu, récupère seulement ses films ou épisodes.
        wd = wikidata.get(o["slug"], {})
        for l in wd.get("lieux", []):
            apps = [x for x in (libelle_apparition(a, o["type"], o["titre"]) for a in l.get("apparitions", []))
                    if x]
            # D'abord un lieu du même nom, sinon un lieu à moins de 50 m.
            proche = (next((x for x in lieux if meme_nom(l, x)), None)
                      or next((x for x in lieux if distance_m(l, x) <= 50), None))
            if proche:
                proche["apparitions"] += [a for a in apps if a not in proche["apparitions"]]
                if l.get("photo") and not proche.get("photo"):
                    proche["photo"] = l["photo"]
                if proche["source"] == "catalogue" and distance_m(l, proche) > 300:
                    # Les coordonnées de Wikidata sont plus précises que celles saisies à la main.
                    proche["lat"], proche["lon"] = l["lat"], l["lon"]
            else:
                redige = (scenes.get(o["slug"]) or {}).get(l["qid"]) or {}
                if redige.get("masquer"):  # lieu trop vague ou rattachement douteux, écarté à la main
                    continue
                lieux.append({
                    "nom": l["nom"], "ville": redige.get("ville", ""), "pays": redige.get("pays", ""),
                    "lat": l["lat"], "lon": l["lon"], "qid": l["qid"],
                    "scene": redige.get("scene") or (
                        "Lieu de tournage" if l["propriete"] == "tournage" else "Lieu de l'action"),
                    "acces": redige.get("acces", ""), "photo": l.get("photo"), "source": "wikidata",
                    "apparitions": apps,
                })
        # Ordre d'affichage : lieux du catalogue, puis lieux Wikidata avec une scène rédigée, puis les autres.
        lieux.sort(key=lambda l: 0 if l["source"] == "catalogue" else 1 if l.get("ville") else 2)
        for l in lieux:
            # Le champ « episode » du catalogue (saisi à la main) passe en premier.
            if l.get("episode"):
                l["apparitions"] = [l["episode"]] + [a for a in l["apparitions"] if a != l["episode"]]
            l["acces_libelle"] = ACCES.get(l.get("acces", ""), "")
            l["osm"] = (f"https://www.openstreetmap.org/?mlat={l['lat']}&mlon={l['lon']}"
                        f"#map=16/{l['lat']}/{l['lon']}")

        offres = list(o.get("offres_fixes", [])) + offres_api.get(o["slug"], [])
        recherches = [{"fournisseur": m["fournisseur"], "url": lien_recherche(m, o["recherche"])}
                      for m in config["recherche_offres"]]
        oeuvres.append(dict(
            o, lieux=lieux, offres=offres, recherches=recherches,
            type_libelle=TYPES[o["type"]], wikidata_qid=wd.get("qid", o.get("wikidata", "")),
            illustration=(RACINE / "static/illustrations" / f"{o['slug']}.svg").exists(),
            villes=sorted({l["ville"] for l in lieux if l.get("ville")}),
        ))
    return oeuvres


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--apercu", action="store_true")
    args = p.parse_args()

    config = yaml.safe_load((RACINE / "config.yaml").read_text(encoding="utf-8"))
    oeuvres = assembler(config)
    sortie = RACINE / ("dist-apercu" if args.apercu else "dist")
    if sortie.exists():
        shutil.rmtree(sortie)
    (sortie / "assets").mkdir(parents=True)
    shutil.copytree(RACINE / "static", sortie / "assets", dirs_exist_ok=True)

    env = Environment(loader=FileSystemLoader(RACINE / "templates"),
                      autoescape=select_autoescape(["html", "xml"]))
    contexte = dict(
        site=config, oeuvres=oeuvres, apercu=args.apercu, maj=date.today().strftime("%d/%m/%Y"),
        tuiles=config.get("tuiles_osm") and not args.apercu,
        nb_lieux=sum(len(o["lieux"]) for o in oeuvres),
        nb_pays=len({l["pays"] for o in oeuvres for l in o["lieux"] if l.get("pays")}),
        donnees=json.dumps([{k: o[k] for k in (
            "slug", "titre", "titre_original", "type", "type_libelle", "annees", "pitch",
            "lieux", "offres", "recherches", "villes", "pays", "illustration")} for o in oeuvres],
            ensure_ascii=False).replace("</", "<\\/"),
    )
    (sortie / "index.html").write_text(
        env.get_template("index.html").render(racine="", **contexte), encoding="utf-8")

    if not args.apercu:
        for o in oeuvres:
            dossier = sortie / "oeuvres" / o["slug"]
            dossier.mkdir(parents=True)
            (dossier / "index.html").write_text(env.get_template("oeuvre.html").render(
                racine="../../", oeuvre=o, **contexte), encoding="utf-8")
        base = config["url_site"].rstrip("/")
        urls = [f"{base}/"] + [f"{base}/oeuvres/{o['slug']}/" for o in oeuvres]
        (sortie / "sitemap.xml").write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            + "".join(f"  <url><loc>{u}</loc></url>\n" for u in urls) + "</urlset>\n",
            encoding="utf-8")
        (sortie / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {base}/sitemap.xml\n")

    nb_app = sum(1 for o in oeuvres for l in o["lieux"] if l["apparitions"])
    print(f"{nb_app} lieux rattachés à un film, un épisode ou une scène datée.")
    print(f"Site construit dans {sortie.name}/ : {len(oeuvres)} œuvres, {contexte['nb_lieux']} lieux.")


if __name__ == "__main__":
    main()
