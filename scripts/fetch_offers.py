"""Récupère les visites et circuits liés à chaque œuvre auprès des plateformes partenaires.

Tant qu'aucune clé n'est configurée, le script ne fait rien et le site affiche des liens de
recherche (voir config.yaml). Les clés se rangent dans les secrets GitHub, jamais dans le code.

  VIATOR_API_KEY   clé de l'API partenaire Viator (accès accordé après inscription)
  GYG_API_KEY      clé de l'API partenaire GetYourGuide (accès sur demande)

Les appels ci-dessous suivent la documentation publique de l'API partenaire Viator (v2) ;
le format exact des réponses est à confirmer une fois l'accès obtenu.

Usage : python scripts/fetch_offers.py
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import requests
import yaml

RACINE = Path(__file__).resolve().parent.parent


def offres_viator(cle: str, recherche: str, nombre: int = 6) -> list[dict]:
    r = requests.post(
        "https://api.viator.com/partner/search/freetext",
        headers={
            "exp-api-key": cle,
            "Accept": "application/json;version=2.0",
            "Accept-Language": "fr-FR",
        },
        json={
            "searchTerm": recherche,
            "currency": "EUR",
            "searchTypes": [{"searchType": "PRODUCTS", "pagination": {"start": 1, "count": nombre}}],
        },
        timeout=60,
    )
    r.raise_for_status()
    produits = r.json().get("products", {}).get("results", [])
    return [{
        "titre": p.get("title"),
        "url": p.get("productUrl"),
        "fournisseur": "Viator",
        "prix_des": (p.get("pricing", {}).get("summary") or {}).get("fromPrice"),
        "genre": "visite",
    } for p in produits if p.get("productUrl")]


def main() -> None:
    cle_viator = os.environ.get("VIATOR_API_KEY")
    if not cle_viator and not os.environ.get("GYG_API_KEY"):
        print("Aucune clé d'API partenaire : le site garde les liens de recherche.")
        return

    catalogue = yaml.safe_load((RACINE / "data/catalogue.yaml").read_text(encoding="utf-8"))
    resultat: dict[str, list[dict]] = {}
    for o in catalogue["oeuvres"]:
        offres: list[dict] = []
        if cle_viator:
            try:
                offres += offres_viator(cle_viator, o["recherche"])
            except requests.RequestException as e:
                print(f"[!] Viator, {o['titre']} : {e}")
        # GetYourGuide : à brancher quand l'accès partenaire est accordé.
        resultat[o["slug"]] = offres

    (RACINE / "data/offres.json").write_text(
        json.dumps(resultat, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Offres enregistrées pour {len(resultat)} œuvres.")


if __name__ == "__main__":
    main()
