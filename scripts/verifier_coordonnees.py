"""Contrôle des coordonnées saisies à la main dans data/catalogue.yaml.

Pour chaque lieu, interroge Nominatim (OpenStreetMap) avec « nom, ville, pays » et compare la
position trouvée à celle du catalogue. Écrit un rapport (Markdown) ; ne modifie aucune donnée.
Usage : python scripts/verifier_coordonnees.py [rapport.md]
Politesse envers le service : un User-Agent explicite et une requête par seconde au plus.
"""
import math
import sys
import time
from pathlib import Path

import requests
import yaml

RACINE = Path(__file__).resolve().parent.parent
UA = {"User-Agent": "CineVoyage/0.1 (+https://github.com/StefaneLagiirafe/cinevoyage)"}
URL = "https://nominatim.openstreetmap.org/search"
SEUIL_M = 300


def distance_m(a_lat, a_lon, b_lat, b_lon):
    r = 6371000
    p1, p2 = math.radians(a_lat), math.radians(b_lat)
    dp, dl = p2 - p1, math.radians(b_lon - a_lon)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


def chercher(requete):
    for essai in range(3):
        try:
            rep = requests.get(URL, params={"q": requete, "format": "jsonv2", "limit": 5}, headers=UA, timeout=30)
            if rep.status_code == 200:
                return rep.json()
        except requests.RequestException:
            pass
        time.sleep(3 * (essai + 1))
    return None


def main():
    sortie = Path(sys.argv[1]) if len(sys.argv) > 1 else RACINE / "rapport-coordonnees.md"
    oeuvres = yaml.safe_load((RACINE / "data" / "catalogue.yaml").read_text(encoding="utf-8"))["oeuvres"]
    lignes = ["| Œuvre | Lieu | Écart (m) | Catalogue | Nominatim | Trouvé |", "|---|---|---|---|---|---|"]
    ecarts = 0
    total = 0
    for o in oeuvres:
        for l in o.get("lieux", []):
            total += 1
            requete = f"{l['nom']}, {l.get('ville', '')}, {l.get('pays', '')}"
            res = chercher(requete)
            time.sleep(1.1)
            cat = f"{l['lat']:.4f}, {l['lon']:.4f}"
            if not res:
                lignes.append(f"| {o['slug']} | {l['nom']} | ? | {cat} | introuvable | |")
                continue
            meilleur = min(res, key=lambda r: distance_m(l["lat"], l["lon"], float(r["lat"]), float(r["lon"])))
            d = distance_m(l["lat"], l["lon"], float(meilleur["lat"]), float(meilleur["lon"]))
            drapeau = " ⚠" if d > SEUIL_M else ""
            if d > SEUIL_M:
                ecarts += 1
            nom = meilleur.get("display_name", "")[:70].replace("|", "/")
            lignes.append(f"| {o['slug']} | {l['nom']}{drapeau} | {d:.0f} | {cat} | {float(meilleur['lat']):.4f}, {float(meilleur['lon']):.4f} | {nom} |")
    lignes.append("")
    lignes.append(f"{total} lieux contrôlés, {ecarts} écarts supérieurs à {SEUIL_M} m.")
    sortie.write_text("\n".join(lignes) + "\n", encoding="utf-8")
    print("\n".join(lignes))


if __name__ == "__main__":
    main()
