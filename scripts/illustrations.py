"""Génère les illustrations du site (SVG) à partir de data/illustrations.yaml.

Chaque œuvre est dessinée comme une petite affiche plate : un ciel, des plans successifs et un motif
principal tiré de ses lieux (remparts, viaduc, tour, château…). Jamais de personnage d'œuvre, de logo ni
d'élément distinctif d'un film : on dessine des lieux réels, dans un style propre au site. Seule figure
humaine autorisée : le « voyageur », silhouette anonyme inventée pour le site.

Sorties : static/illustrations/<slug>.svg et static/illustrations/panorama.svg (bandeau d'accueil).

Usage : python scripts/illustrations.py
"""
from __future__ import annotations

import random
from pathlib import Path

import yaml

RACINE = Path(__file__).resolve().parent.parent
W, H = 400, 200

# Palettes : ciel, astre, lointain, milieu, proche, sol ou eau, pierre, accent.
PALETTES = {
    "crepuscule": dict(ciel="#F4D3C2", astre="#E2643F", loin="#D9A79A", milieu="#B9786E", proche="#8A4A48",
                       eau="#2F6E8C", reflet="#7FB0C8", pierre="#D8B88A", ombre="#C9A673", toit="#B4462E"),
    "highlands": dict(ciel="#DCE7ED", astre="#F2E3B3", loin="#8FA99A", milieu="#6F8D6B", proche="#4E6A52",
                      eau="#8EB2C6", reflet="#C3D8E3", pierre="#C8C0B2", ombre="#A9A08F", toit="#8A1B2C"),
    "mediterranee": dict(ciel="#FBE3C4", astre="#F2A541", loin="#E3C39A", milieu="#C99B6A", proche="#9C6B45",
                         eau="#2F6E8C", reflet="#86BBD2", pierre="#F5EFE6", ombre="#D9CDBD", toit="#2F5F9E"),
    "desert": dict(ciel="#F7DDB0", astre="#E2643F", loin="#E7B57A", milieu="#D0915A", proche="#B0683C",
                   eau="#D9A066", reflet="#F0C891", pierre="#C9774A", ombre="#A85A35", toit="#8A1B2C"),
    "tropiques": dict(ciel="#CFEAE4", astre="#F6C453", loin="#7FB59A", milieu="#3F8C5E", proche="#25603F",
                      eau="#2A8C9C", reflet="#8FD0D6", pierre="#F1D9A6", ombre="#D9BC84", toit="#8A1B2C"),
    "nuit": dict(ciel="#232846", astre="#F4E9C8", loin="#353B63", milieu="#2A2F52", proche="#181C36",
                 eau="#2D3560", reflet="#5B6699", pierre="#3D4370", ombre="#2E3359", toit="#8A1B2C"),
    "alpes": dict(ciel="#D6E6F2", astre="#FFF4D6", loin="#A9B7C6", milieu="#7D8C9C", proche="#3E6650",
                  eau="#7FA9C9", reflet="#C6DCEC", pierre="#F7F7F2", ombre="#D5DBE1", toit="#8A1B2C"),
    "londres": dict(ciel="#E6E0DA", astre="#F3D6A4", loin="#B7AFA7", milieu="#958C84", proche="#6E6660",
                    eau="#7FA3B5", reflet="#B9CFDA", pierre="#D9CFC2", ombre="#BFB3A4", toit="#5E6B7D"),
    "paris": dict(ciel="#F3DCE0", astre="#F2B6A0", loin="#D9C3C0", milieu="#B9A2A0", proche="#8C7473",
                  eau="#7F9FB8", reflet="#BCD0DF", pierre="#EADBC6", ombre="#D2C0A8", toit="#6F7E96"),
    "campagne": dict(ciel="#E3ECE6", astre="#F4E2B0", loin="#A9C2A8", milieu="#7FA27D", proche="#557A56",
                     eau="#8EB2C6", reflet="#C3D8E3", pierre="#E2D6C0", ombre="#C7B89C", toit="#6B6F7A"),
}


class Dessin:
    def __init__(self, p: dict, graine: str):
        self.p, self.parts = p, []
        self.r = random.Random(graine)

    def add(self, s: str) -> None:
        self.parts.append(s)

    def c(self, couleur: str) -> str:
        """Couleur de la palette (« proche », « pierre »…) ou couleur précise (« #4F6B4A »)."""
        return couleur if couleur.startswith("#") else self.p[couleur]

    # --- Fonds -----------------------------------------------------------------------------------
    def ciel(self):
        self.add(f'<rect width="{W}" height="{H}" fill="{self.p["ciel"]}"/>')

    def astre(self, x=310, y=58, r=24):
        self.add(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{self.p["astre"]}"/>')

    def etoiles(self, n=26):
        for _ in range(n):
            x, y = self.r.uniform(8, W - 8), self.r.uniform(8, 110)
            self.add(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{self.r.choice([0.8, 1, 1.3])}" fill="#F4E9C8" opacity="0.8"/>')

    def montagnes(self, base, sommets, couleur="loin", neige=False):
        pts = [f"0,{base}"] + [f"{x},{base - h}" for x, h in sommets] + [f"{W},{base}", f"{W},{H}", f"0,{H}"]
        self.add(f'<polygon points="{" ".join(pts)}" fill="{self.c(couleur)}"/>')
        if neige:
            for x, h in sommets:
                if h > 40:
                    self.add(f'<polygon points="{x - 12},{base - h + 16} {x},{base - h} {x + 12},{base - h + 16} '
                             f'{x + 4},{base - h + 12} {x - 4},{base - h + 14}" fill="#FFFFFF"/>')

    def collines(self, base, amp=14, couleur="milieu", n=4):
        d = f"M0 {base}"
        pas = W / n
        for i in range(n):
            x0 = i * pas
            d += f" Q{x0 + pas / 2:.0f} {base - self.r.uniform(amp * .5, amp * 1.4):.0f} {x0 + pas:.0f} {base}"
        self.add(f'<path d="{d} L{W} {H} L0 {H} Z" fill="{self.c(couleur)}"/>')

    def eau(self, y, couleur="eau"):
        self.add(f'<rect x="0" y="{y}" width="{W}" height="{H - y}" fill="{self.c(couleur)}"/>')
        for i in range(5):
            yy = y + 6 + i * 6
            if yy < H - 2:
                x = self.r.uniform(0, W - 80)
                self.add(f'<path d="M{x:.0f} {yy} h{self.r.uniform(30, 70):.0f}" stroke="{self.p["reflet"]}" stroke-width="1.5"/>')

    def dunes(self, base, couleur="milieu"):
        self.collines(base, amp=18, couleur=couleur, n=3)

    def mesa(self, x, w, h, base, couleur="pierre"):
        self.add(f'<polygon points="{x},{base} {x + 10},{base - h} {x + w - 10},{base - h} {x + w},{base}" fill="{self.c(couleur)}"/>')
        self.add(f'<rect x="{x + 10}" y="{base - h}" width="{w - 20}" height="4" fill="{self.p["ombre"]}"/>')

    def falaises(self, base, couleur="proche"):
        d = f"M0 {base}"
        x = 0
        while x < W:
            w = self.r.uniform(40, 64)
            d += (f" Q{x + w * .3:.0f} {base - self.r.uniform(60, 90):.0f} {x + w / 2:.0f} {base - self.r.uniform(95, 120):.0f}"
                  f" Q{x + w * .7:.0f} {base - self.r.uniform(60, 90):.0f} {x + w:.0f} {base - self.r.uniform(40, 55):.0f}")
            x += w
        self.add(f'<path d="{d} L{W} {H} L0 {H} Z" fill="{self.c(couleur)}"/>')

    def jungle(self, base, couleur="milieu"):
        for i in range(14):
            x = i * 30 + self.r.uniform(-6, 6)
            r = self.r.uniform(16, 24)
            self.add(f'<circle cx="{x:.0f}" cy="{base - r * .4:.0f}" r="{r:.0f}" fill="{self.c(couleur)}"/>')
        self.add(f'<rect x="0" y="{base}" width="{W}" height="{H - base}" fill="{self.c(couleur)}"/>')

    def route(self, couleur="#4A4440"):
        self.add(f'<path d="M190 {H} C200 170 230 160 250 150 S300 140 320 138" stroke="{couleur}" stroke-width="10" fill="none"/>')
        self.add('<path d="M190 200 C200 170 230 160 250 150 S300 140 320 138" stroke="#F2E3B3" stroke-width="1.2" stroke-dasharray="5 6" fill="none"/>')

    # --- Motifs bâtis ----------------------------------------------------------------------------
    def remparts(self, x0, x1, y, h=34):
        p = self.p
        self.add(f'<rect x="{x0}" y="{y}" width="{x1 - x0}" height="{h}" fill="{p["pierre"]}"/>')
        for x in range(x0, x1, 12):
            self.add(f'<rect x="{x}" y="{y - 6}" width="7" height="6" fill="{p["pierre"]}"/>')

    def maisons(self, x0, x1, base, hmin=14, hmax=30, toits=True):
        x = x0
        while x < x1:
            w = self.r.randint(16, 26)
            h = self.r.randint(hmin, hmax)
            self.add(f'<rect x="{x}" y="{base - h}" width="{w}" height="{h}" fill="{self.p["pierre"]}"/>')
            if toits:
                self.add(f'<polygon points="{x - 1},{base - h} {x + w / 2},{base - h - 10} {x + w + 1},{base - h}" fill="{self.p["toit"]}"/>')
            for wx in range(x + 4, x + w - 4, 7):
                self.add(f'<rect x="{wx}" y="{base - h + 6}" width="3" height="4" fill="{self.p["ombre"]}"/>')
            x += w + self.r.randint(1, 4)

    def immeubles(self, x0, x1, base, couleur="milieu", hmin=30, hmax=70):
        x = x0
        while x < x1:
            w = self.r.randint(14, 24)
            h = self.r.randint(hmin, hmax)
            self.add(f'<rect x="{x}" y="{base - h}" width="{w}" height="{h}" fill="{self.c(couleur)}"/>')
            x += w + self.r.randint(2, 5)

    def chateau(self, x, base, s=1.0, couleur="pierre"):
        c = self.c(couleur)
        w, h = 90 * s, 46 * s
        self.add(f'<rect x="{x}" y="{base - h}" width="{w}" height="{h}" fill="{c}"/>')
        for tx in (x - 8 * s, x + w - 10 * s):
            self.add(f'<rect x="{tx}" y="{base - h - 26 * s}" width="{18 * s}" height="{h + 26 * s}" fill="{c}"/>')
            self.add(f'<polygon points="{tx - 2 * s},{base - h - 26 * s} {tx + 9 * s},{base - h - 46 * s} {tx + 20 * s},{base - h - 26 * s}" fill="{self.p["toit"]}"/>')
        for cx in range(int(x), int(x + w), int(10 * s)):
            self.add(f'<rect x="{cx}" y="{base - h - 5 * s}" width="{6 * s}" height="{5 * s}" fill="{c}"/>')
        self.add(f'<path d="M{x + w / 2 - 9 * s} {base} v{-14 * s} a{9 * s} {9 * s} 0 0 1 {18 * s} 0 v{14 * s} Z" fill="{self.p["ombre"]}"/>')

    def forteresse_ilot(self, x, base):
        p = self.p
        self.add(f'<ellipse cx="{x + 50}" cy="{base + 2}" rx="70" ry="10" fill="{p["proche"]}"/>')
        self.add(f'<rect x="{x}" y="{base - 30}" width="100" height="30" fill="{p["pierre"]}"/>')
        self.add(f'<rect x="{x + 34}" y="{base - 56}" width="32" height="26" fill="{p["pierre"]}"/>')
        for cx in range(x, x + 100, 10):
            self.add(f'<rect x="{cx}" y="{base - 35}" width="6" height="5" fill="{p["pierre"]}"/>')
        for tx in (x + 4, x + 84):
            self.add(f'<rect x="{tx}" y="{base - 44}" width="12" height="44" fill="{p["ombre"]}"/>')

    def manoir(self, x, base, w=150, couleur="pierre", tours=False):
        p = self.p
        h = 46
        self.add(f'<rect x="{x}" y="{base - h}" width="{w}" height="{h}" fill="{p[couleur]}"/>')
        self.add(f'<polygon points="{x + w / 2 - 22},{base - h} {x + w / 2},{base - h - 16} {x + w / 2 + 22},{base - h}" fill="{p["ombre"]}"/>')
        for wx in range(x + 8, x + w - 8, 14):
            for wy in (base - h + 8, base - h + 26):
                self.add(f'<rect x="{wx}" y="{wy}" width="6" height="10" fill="{p["ombre"]}"/>')
        if tours:
            for tx in (x - 6, x + w - 10, x + w / 2 - 8):
                self.add(f'<rect x="{tx}" y="{base - h - 22}" width="16" height="{h + 22}" fill="{p[couleur]}"/>')
                for cx in range(int(tx), int(tx + 16), 6):
                    self.add(f'<rect x="{cx}" y="{base - h - 26}" width="4" height="4" fill="{p[couleur]}"/>')

    def croissant(self, base):
        """Rangée de maisons géorgiennes en arc."""
        p = self.p
        for i in range(9):
            x = 30 + i * 38
            dy = abs(i - 4) * 4
            self.add(f'<rect x="{x}" y="{base - 44 + dy}" width="36" height="{44 - dy}" fill="{p["pierre"]}"/>')
            for c in range(3):
                self.add(f'<rect x="{x + 4 + c * 11}" y="{base - 38 + dy}" width="5" height="12" fill="{p["ombre"]}"/>')
            self.add(f'<rect x="{x}" y="{base - 46 + dy}" width="36" height="3" fill="{p["ombre"]}"/>')

    def palais(self, x, base, w=200):
        p = self.p
        self.add(f'<rect x="{x}" y="{base - 50}" width="{w}" height="50" fill="{p["pierre"]}"/>')
        self.add(f'<rect x="{x}" y="{base - 54}" width="{w}" height="4" fill="{p["ombre"]}"/>')
        for i in range(8):
            cx = x + w / 2 - 28 + i * 8
            self.add(f'<rect x="{cx}" y="{base - 48}" width="4" height="34" fill="{p["ombre"]}"/>')
        self.add(f'<polygon points="{x + w / 2 - 34},{base - 54} {x + w / 2},{base - 70} {x + w / 2 + 34},{base - 54}" fill="{p["pierre"]}"/>')
        for wx in range(x + 8, x + w - 8, 12):
            if not (x + w / 2 - 34 < wx < x + w / 2 + 30):
                self.add(f'<rect x="{wx}" y="{base - 40}" width="5" height="9" fill="{p["ombre"]}"/>')
        self.add(f'<line x1="{x + w / 2}" y1="{base - 70}" x2="{x + w / 2}" y2="{base - 90}" stroke="{p["proche"]}" stroke-width="1.5"/>')
        self.add(f'<rect x="{x + w / 2}" y="{base - 90}" width="14" height="8" fill="{p["toit"]}"/>')

    def cathedrale(self, x, base, s=1.0, couleur="pierre"):
        c = self.c(couleur)
        self.add(f'<rect x="{x}" y="{base - 50 * s}" width="{80 * s}" height="{50 * s}" fill="{c}"/>')
        self.add(f'<polygon points="{x},{base - 50 * s} {x + 40 * s},{base - 74 * s} {x + 80 * s},{base - 50 * s}" fill="{c}"/>')
        for tx in (x - 14 * s, x + 80 * s):
            self.add(f'<rect x="{tx}" y="{base - 86 * s}" width="{14 * s}" height="{86 * s}" fill="{c}"/>')
            self.add(f'<polygon points="{tx},{base - 86 * s} {tx + 7 * s},{base - 110 * s} {tx + 14 * s},{base - 86 * s}" fill="{c}"/>')
        self.add(f'<circle cx="{x + 40 * s}" cy="{base - 52 * s}" r="{9 * s}" fill="{self.p["ombre"]}"/>')
        for wx in (x + 12 * s, x + 60 * s):
            self.add(f'<path d="M{wx} {base - 10 * s} v{-20 * s} a{4 * s} {6 * s} 0 0 1 {8 * s} 0 v{20 * s} Z" fill="{self.p["ombre"]}"/>')

    def domes(self, x, base, s=1.0, couleur="pierre"):
        """Basilique à coupoles, façon Montmartre."""
        c = self.c(couleur)
        self.add(f'<rect x="{x}" y="{base - 30 * s}" width="{70 * s}" height="{30 * s}" fill="{c}"/>')
        for dx, r, hy in ((35, 18, 30), (10, 9, 30), (60, 9, 30)):
            cx = x + dx * s
            self.add(f'<rect x="{cx - r * s}" y="{base - (hy + 12) * s}" width="{2 * r * s}" height="{12 * s}" fill="{c}"/>')
            self.add(f'<path d="M{cx - r * s} {base - (hy + 12) * s} a{r * s} {r * 1.2 * s} 0 0 1 {2 * r * s} 0 Z" fill="{c}"/>')
            self.add(f'<rect x="{cx - 1.5 * s}" y="{base - (hy + 12 + r * 1.2 + 6) * s}" width="{3 * s}" height="{6 * s}" fill="{c}"/>')

    def bulbe(self, x, base):
        """Église autrichienne à clocher à bulbe."""
        p = self.p
        self.add(f'<rect x="{x}" y="{base - 34}" width="40" height="34" fill="{p["pierre"]}"/>')
        self.add(f'<polygon points="{x - 2},{base - 34} {x + 20},{base - 48} {x + 42},{base - 34}" fill="{p["toit"]}"/>')
        self.add(f'<rect x="{x + 44}" y="{base - 70}" width="16" height="70" fill="{p["pierre"]}"/>')
        self.add(f'<ellipse cx="{x + 52}" cy="{base - 78}" rx="10" ry="9" fill="{p["toit"]}"/>')
        self.add(f'<rect x="{x + 50}" y="{base - 96}" width="4" height="12" fill="{p["toit"]}"/>')

    def tour_eiffel(self, x, base, h=120, couleur="proche"):
        c = self.c(couleur)
        self.add(f'<path d="M{x - 26} {base} Q{x - 10} {base - h * .45} {x - 3} {base - h * .9} L{x + 3} {base - h * .9} '
                 f'Q{x + 10} {base - h * .45} {x + 26} {base} L{x + 14} {base} Q{x} {base - 26} {x - 14} {base} Z" fill="{c}"/>')
        self.add(f'<rect x="{x - 15}" y="{base - h * .32}" width="30" height="3" fill="{c}"/>')
        self.add(f'<rect x="{x - 8}" y="{base - h * .62}" width="16" height="3" fill="{c}"/>')
        self.add(f'<rect x="{x - 0.8}" y="{base - h}" width="1.6" height="{h * .12}" fill="{c}"/>')

    def gratte_ciel(self, x, base, h=150, couleur="proche"):
        c = self.c(couleur)
        pts = [(x - 16, base), (x - 16, base - h * .3), (x - 11, base - h * .3), (x - 11, base - h * .55),
               (x - 6, base - h * .55), (x - 6, base - h * .78), (x - 2, base - h * .78), (x, base - h),
               (x + 2, base - h * .78), (x + 6, base - h * .78), (x + 6, base - h * .55), (x + 11, base - h * .55),
               (x + 11, base - h * .3), (x + 16, base - h * .3), (x + 16, base)]
        self.add(f'<polygon points="{" ".join(f"{a:.0f},{b:.0f}" for a, b in pts)}" fill="{c}"/>')

    def viaduc(self, x0, x1, y, train=True):
        p = self.p
        self.add(f'<rect x="{x0}" y="{y}" width="{x1 - x0}" height="10" fill="{p["pierre"]}"/>')
        n = (x1 - x0) // 28
        for i in range(n + 1):
            px = x0 + i * 28
            self.add(f'<rect x="{px}" y="{y + 10}" width="8" height="{H - y}" fill="{p["pierre"]}"/>')
        if train:
            self.add(f'<rect x="{x0 + 60}" y="{y - 12}" width="16" height="12" rx="2" fill="#2E2A28"/>')
            self.add(f'<rect x="{x0 + 78}" y="{y - 10}" width="46" height="10" rx="2" fill="{p["toit"]}"/>')
            self.add(f'<rect x="{x0 + 126}" y="{y - 10}" width="30" height="10" rx="2" fill="{p["toit"]}"/>')
            for i, (dx, dy, r) in enumerate(((66, -22, 5), (74, -30, 7), (86, -36, 8))):
                self.add(f'<circle cx="{x0 + dx}" cy="{y + dy}" r="{r}" fill="#FFFFFF" opacity="{0.9 - i * .1:.1f}"/>')

    def pont(self, x0, x1, y, couleur="pierre"):
        c = self.c(couleur)
        self.add(f'<rect x="{x0}" y="{y}" width="{x1 - x0}" height="8" fill="{c}"/>')
        n = 4
        pas = (x1 - x0) / n
        for i in range(n):
            ax = x0 + i * pas
            self.add(f'<path d="M{ax:.0f} {y + 8} q{pas / 2:.0f} -14 {pas:.0f} 0" fill="none" stroke="{c}" stroke-width="6"/>')

    def palmier(self, x, base, h=60, couleur="proche"):
        c = self.c(couleur)
        self.add(f'<path d="M{x} {base} Q{x + 6} {base - h * .5} {x + 2} {base - h}" stroke="#7A5A3A" stroke-width="4" fill="none"/>')
        for dx, dy in ((-22, 6), (-16, -4), (20, 6), (16, -5), (2, -12)):
            self.add(f'<path d="M{x + 2} {base - h} q{dx / 2} {dy - 8} {dx} {dy + 6}" stroke="{c}" stroke-width="5" fill="none" stroke-linecap="round"/>')

    def sapins(self, x0, x1, base, couleur="proche"):
        x = x0
        while x < x1:
            h = self.r.randint(18, 30)
            self.add(f'<polygon points="{x},{base} {x + 6},{base - h} {x + 12},{base}" fill="{self.c(couleur)}"/>')
            x += self.r.randint(8, 14)

    def arbres(self, x0, x1, base, couleur="proche"):
        x = x0
        while x < x1:
            r = self.r.randint(8, 13)
            self.add(f'<rect x="{x - 1.5}" y="{base - r}" width="3" height="{r}" fill="#6B5240"/>')
            self.add(f'<circle cx="{x}" cy="{base - r - r * .6:.0f}" r="{r}" fill="{self.c(couleur)}"/>')
            x += self.r.randint(18, 34)

    def pins_parasols(self, x0, x1, base, couleur="proche"):
        x = x0
        while x < x1:
            h = self.r.randint(34, 50)
            self.add(f'<path d="M{x} {base} q2 {-h / 2} 0 {-h}" stroke="#6B5240" stroke-width="3" fill="none"/>')
            self.add(f'<ellipse cx="{x}" cy="{base - h}" rx="{self.r.randint(16, 22)}" ry="7" fill="{self.c(couleur)}"/>')
            x += self.r.randint(40, 70)

    def voilier(self, x, y, s=1.0):
        p = self.p
        self.add(f'<path d="M{x} {y} h{70 * s} l{-10 * s} {12 * s} h{-50 * s} Z" fill="#5A3A28"/>')
        for mx, hh in ((20, 56), (40, 66), (58, 48)):
            self.add(f'<line x1="{x + mx * s}" y1="{y}" x2="{x + mx * s}" y2="{y - hh * s}" stroke="#5A3A28" stroke-width="2"/>')
            for k in range(2):
                yy = y - hh * s + 6 * s + k * 22 * s
                self.add(f'<path d="M{x + (mx - 12) * s} {yy} q{12 * s} {6 * s} {24 * s} 0 v{16 * s} q{-12 * s} {5 * s} {-24 * s} 0 Z" fill="#F5EFE6"/>')

    def chapelle_rocher(self, x, base):
        p = self.p
        self.add(f'<polygon points="{x - 50},{base} {x - 20},{base - 60} {x + 10},{base - 72} {x + 40},{base - 50} {x + 70},{base}" fill="{p["proche"]}"/>')
        self.add(f'<rect x="{x - 2}" y="{base - 92}" width="26" height="20" fill="{p["pierre"]}"/>')
        self.add(f'<path d="M{x - 2} {base - 92} a13 10 0 0 1 26 0 Z" fill="{p["toit"]}"/>')

    def maisons_blanches(self, x0, x1, base):
        x = x0
        while x < x1:
            w, h = self.r.randint(14, 22), self.r.randint(12, 22)
            self.add(f'<rect x="{x}" y="{base - h}" width="{w}" height="{h}" fill="{self.p["pierre"]}"/>')
            self.add(f'<rect x="{x + w / 2 - 2}" y="{base - h + 5}" width="4" height="6" fill="{self.p["toit"]}"/>')
            x += w + self.r.randint(0, 3)

    def colisee(self, x, base):
        p = self.p
        self.add(f'<path d="M{x} {base} v-48 q60 -14 120 -6 v54 Z" fill="{p["pierre"]}"/>')
        for row, yy in enumerate((base - 14, base - 30)):
            for i in range(9):
                self.add(f'<path d="M{x + 6 + i * 12.5} {yy} v-8 a4 4 0 0 1 8 0 v8 Z" fill="{p["ombre"]}"/>')
        self.add(f'<path d="M{x + 92} {base - 54} l28 -2 v56 h-20 Z" fill="{p["ombre"]}"/>')

    def facade_rocheuse(self, x, base):
        p = self.p
        self.add(f'<rect x="{x}" y="{base - 110}" width="120" height="110" fill="{p["proche"]}"/>')
        self.add(f'<rect x="{x + 20}" y="{base - 90}" width="80" height="90" fill="{p["pierre"]}"/>')
        for i in range(6):
            self.add(f'<rect x="{x + 26 + i * 13}" y="{base - 52}" width="5" height="52" fill="{p["ombre"]}"/>')
        self.add(f'<polygon points="{x + 20},{base - 56} {x + 60},{base - 74} {x + 100},{base - 56}" fill="{p["ombre"]}"/>')
        self.add(f'<rect x="{x + 48}" y="{base - 90}" width="24" height="14" fill="{p["ombre"]}"/>')
        self.add(f'<path d="M{x + 52} {base} v-22 a8 8 0 0 1 16 0 v22 Z" fill="#5A3A28"/>')

    def hotel_plage(self, x, base):
        p = self.p
        for i, (dx, w, h) in enumerate(((0, 70, 34), (66, 90, 46), (150, 60, 28))):
            self.add(f'<rect x="{x + dx}" y="{base - h}" width="{w}" height="{h}" fill="{p["pierre"]}"/>')
            for fy in range(base - h + 6, base - 4, 10):
                self.add(f'<rect x="{x + dx + 4}" y="{fy}" width="{w - 8}" height="2" fill="{p["ombre"]}"/>')

    def maisons_londres(self, x0, x1, base):
        x = x0
        while x < x1:
            w, h = self.r.randint(22, 30), self.r.randint(40, 58)
            self.add(f'<rect x="{x}" y="{base - h}" width="{w}" height="{h}" fill="{self.p["proche"]}"/>')
            self.add(f'<rect x="{x + 4}" y="{base - h - 8}" width="5" height="8" fill="{self.p["proche"]}"/>')
            for wy in range(base - h + 8, base - 10, 14):
                for wx in (x + 4, x + w - 10):
                    self.add(f'<rect x="{wx}" y="{wy}" width="5" height="8" fill="#F2D27A" opacity="{self.r.choice([0.25, 0.9])}"/>')
            x += w + 1

    def reverbere(self, x, base):
        self.add(f'<rect x="{x}" y="{base - 52}" width="2" height="52" fill="#1A1E33"/>')
        self.add(f'<rect x="{x - 4}" y="{base - 62}" width="10" height="10" fill="#F2D27A"/>')
        self.add(f'<circle cx="{x + 1}" cy="{base - 57}" r="14" fill="#F2D27A" opacity="0.18"/>')

    def station_sommet(self, x, base):
        p = self.p
        self.add(f'<rect x="{x - 4}" y="{base - 6}" width="48" height="6" fill="{p["proche"]}"/>')
        self.add(f'<path d="M{x} {base - 6} h40 l-6 -12 h-28 Z" fill="#E9EEF2"/>')
        self.add(f'<ellipse cx="{x + 20}" cy="{base - 18}" rx="14" ry="3" fill="{p["milieu"]}"/>')

    def telepherique(self, x0, y0, x1, y1):
        self.add(f'<line x1="{x0}" y1="{y0}" x2="{x1}" y2="{y1}" stroke="#3A3A3A" stroke-width="1"/>')
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        self.add(f'<line x1="{mx}" y1="{my}" x2="{mx}" y2="{my + 8}" stroke="#3A3A3A" stroke-width="1"/>')
        self.add(f'<rect x="{mx - 7}" y="{my + 8}" width="14" height="10" rx="2" fill="{self.p["toit"]}"/>')

    def cascade(self, x, top, base):
        self.add(f'<rect x="{x}" y="{top}" width="8" height="{base - top}" fill="#E8F4F6"/>')
        self.add(f'<ellipse cx="{x + 4}" cy="{base}" rx="16" ry="4" fill="#E8F4F6"/>')

    def yuccas(self, x0, x1, base):
        x = x0
        while x < x1:
            self.add(f'<path d="M{x} {base} v-14 M{x} {base - 10} l-5 -6 M{x} {base - 10} l5 -6 M{x} {base - 14} l-3 -6 M{x} {base - 14} l3 -6" stroke="{self.p["proche"]}" stroke-width="2"/>')
            x += self.r.randint(30, 60)

    def sol(self, y=184, couleur="proche"):
        """Bande de terrain au premier plan, légèrement ondulée, pour poser un motif."""
        self.add(f'<path d="M0 {y} Q100 {y - 5} 200 {y} T400 {y - 2} V{H} H0 Z" fill="{self.c(couleur)}"/>')

    def voyageur(self, x, base, s=1.0, accessoire="sac", couleur="#2B2430", echarpe=None):
        """Voyageur anonyme (silhouette de dos, sac et chapeau) : mascotte du site, jamais un personnage d'œuvre."""
        e = self.c(echarpe) if echarpe else self.p["toit"]
        k = s
        def pt(dx, dy):
            return f"{x + dx * k:.1f} {base - dy * k:.1f}"
        # jambes
        self.add(f'<path d="M{pt(-3, 0)} L{pt(-2, 17)} M{pt(3, 0)} L{pt(2, 17)}" stroke="{couleur}" stroke-width="{3.6 * k:.1f}" stroke-linecap="round" fill="none"/>')
        # corps
        self.add(f'<path d="M{pt(-6, 16)} Q{pt(-7, 30)} {pt(-4, 35)} L{pt(4, 35)} Q{pt(7, 30)} {pt(6, 16)} Z" fill="{couleur}"/>')
        # sac à dos
        self.add(f'<rect x="{x - 12 * k:.1f}" y="{base - 34 * k:.1f}" width="{8 * k:.1f}" height="{15 * k:.1f}" rx="{2.5 * k:.1f}" fill="{e}"/>')
        # écharpe
        self.add(f'<rect x="{x - 4.5 * k:.1f}" y="{base - 36 * k:.1f}" width="{9 * k:.1f}" height="{3 * k:.1f}" rx="{1.5 * k:.1f}" fill="{e}"/>')
        # tête et chapeau
        self.add(f'<circle cx="{x:.1f}" cy="{base - 40 * k:.1f}" r="{4.2 * k:.1f}" fill="{couleur}"/>')
        self.add(f'<ellipse cx="{x:.1f}" cy="{base - 43 * k:.1f}" rx="{8 * k:.1f}" ry="{1.8 * k:.1f}" fill="{couleur}"/>')
        self.add(f'<path d="M{pt(-4, 43)} Q{pt(0, 50)} {pt(4, 43)} Z" fill="{couleur}"/>')
        if accessoire == "baton":
            self.add(f'<path d="M{pt(8, 0)} L{pt(6, 30)}" stroke="{couleur}" stroke-width="{1.8 * k:.1f}" stroke-linecap="round"/>')
            self.add(f'<path d="M{pt(5, 28)} L{pt(6, 30)}" stroke="{couleur}" stroke-width="{3 * k:.1f}" stroke-linecap="round"/>')
        elif accessoire == "photo":
            self.add(f'<path d="M{pt(5, 30)} L{pt(10, 38)}" stroke="{couleur}" stroke-width="{3 * k:.1f}" stroke-linecap="round"/>')
            self.add(f'<rect x="{x + 7 * k:.1f}" y="{base - 43 * k:.1f}" width="{7 * k:.1f}" height="{5 * k:.1f}" rx="{1 * k:.1f}" fill="{couleur}"/>')
        elif accessoire == "valise":
            self.add(f'<path d="M{pt(5, 20)} L{pt(8, 10)}" stroke="{couleur}" stroke-width="{2 * k:.1f}" stroke-linecap="round"/>')
            self.add(f'<rect x="{x + 6 * k:.1f}" y="{base - 11 * k:.1f}" width="{9 * k:.1f}" height="{11 * k:.1f}" rx="{1.5 * k:.1f}" fill="{e}"/>')

    def rendu(self, titre: str) -> str:
        corps = "".join(self.parts)
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" '
                f'preserveAspectRatio="xMidYMid slice"><title>{titre}</title>{corps}</svg>\n')


def dessiner(slug: str, spec: dict) -> str:
    d = Dessin(PALETTES[spec["palette"]], slug)
    d.ciel()
    for etape in spec["scene"]:
        nom, args = (etape, {}) if isinstance(etape, str) else next(iter(etape.items()))
        getattr(d, nom)(**(args or {}))
    return d.rendu(spec.get("titre", slug))


def panorama() -> str:
    """Bandeau d'accueil : une ligne d'horizon de lieux du catalogue, en silhouettes sur le rouge du site."""
    p = {k: "#7D0C21" for k in PALETTES["crepuscule"]}
    p.update(loin="#8E1229", milieu="#86102A", proche="#6E0A1D", pierre="#6E0A1D", ombre="#A3122C", toit="#6E0A1D")
    d = Dessin(p, "panorama")
    d.montagnes(200, [(40, 70), (95, 40), (140, 86), (190, 50)], "loin", neige=False)
    d.chateau(214, 200, 0.8, "proche")
    d.tour_eiffel(330, 200, 130, "proche")
    d.domes(360, 200, 0.6, "proche")
    d.gratte_ciel(140, 200, 150, "proche")
    d.palmier(60, 200, 66, "proche")
    d.palmier(80, 200, 54, "proche")
    d.add('<rect x="0" y="196" width="400" height="4" fill="#6E0A1D"/>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" preserveAspectRatio="xMaxYMax meet" '
            f'aria-hidden="true">{"".join(d.parts)}</svg>\n')


def main() -> None:
    specs = yaml.safe_load((RACINE / "data/illustrations.yaml").read_text(encoding="utf-8"))
    sortie = RACINE / "static/illustrations"
    sortie.mkdir(parents=True, exist_ok=True)
    for slug, spec in specs.items():
        (sortie / f"{slug}.svg").write_text(dessiner(slug, spec), encoding="utf-8")
    (sortie / "panorama.svg").write_text(panorama(), encoding="utf-8")
    print(f"{len(specs)} illustrations et le panorama écrits dans static/illustrations/.")


if __name__ == "__main__":
    main()
