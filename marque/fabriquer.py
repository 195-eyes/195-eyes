"""Fabrique les images de partage : une par onglet et par langue, une par pays et par langue. Le vrai site les dessine, dans Edge ou Chromium.

    node site/construire.mjs …            un site construit, même avec une édition inventée
    python marque/fabriquer.py <site construit> <dossier de sortie> [--langues fr,ar] [--codes FR,VG] [--part 1/4] [--generale]

À refaire seulement quand le design ou un nom change. Les yeux y sont tous ouverts et de la même taille : l'image ne dit rien d'un jour ni d'un pays.
"""
import argparse
import html
import os
import pathlib
import re
import subprocess
import sys
import urllib.request

from playwright.sync_api import sync_playwright

ICI = pathlib.Path(__file__).resolve().parent
ONGLETS = ("aujourdhui", "sujets", "comparer", "inapercu", "pays", "donnees")
STYLE = """
html { scrollbar-width: none; } .tete, .barre, .lecture, .pied, .garde, .fil, .haut > :not(.mur, .image, [data-repos]) { display: none !important; }
main { block-size: 630px; overflow: hidden; } .haut { inline-size: VARpx !important; margin-block: 0 !important; padding: PADpx 44px 40px !important; }
.avec-mur { --h: 630px !important; } .foule { --haut: 176px !important; } .seul { --r: 150px !important; --haut: 202px !important; }
.image { position: relative; z-index: 1; block-size: HAUpx; display: flex; flex-direction: column; align-items: center; justify-content: space-between; text-align: center; }
.image p { font-weight: 600; line-height: 1.16; margin: auto 0; text-wrap: balance; color: var(--encre); }
.image div { display: flex; flex-direction: column; align-items: center; gap: 8px; } .image i { inline-size: 232px; block-size: 45px; background: var(--encre); mask: var(--logo) center / contain no-repeat; }
.image b { font-weight: 600; font-size: 25px; color: var(--encre); direction: ltr; } .mur .nomme span { display: none; }
.seule { justify-content: center; } .seule i { inline-size: 460px; block-size: 89px; } .seule b { font-size: 32px; }
"""
MONTER = """async ([titre, seul]) => {
  const h = document.querySelector('.haut'); const i = Object.assign(document.createElement('div'), { className: 'image' });
  const p = Object.assign(document.createElement('p'), { textContent: titre }); const d = document.createElement('div'); d.append(document.createElement('i'), Object.assign(document.createElement('b'), { textContent: '195-eyes.com' })); i.append(p, d); h.append(i);
  if (!titre) { p.remove(); i.classList.add('seule'); }
  let t = seul ? 58 : 56; const place = () => i.clientHeight - d.offsetHeight - 34; do { p.style.fontSize = `${t}px`; t -= 2; } while ((p.offsetHeight > place() || p.scrollWidth > i.clientWidth) && t > 26);
  await document.fonts.ready; return t;
}"""


def main() -> int:
    a = argparse.ArgumentParser()
    a.add_argument("site")
    a.add_argument("sortie", type=pathlib.Path)
    a.add_argument("--langues", default="fr,en,es,pt,ar,de")
    a.add_argument("--codes", default="")
    a.add_argument("--part", default="1/1")
    a.add_argument("--generale", action="store_true", help="seulement l'image du site, sans phrase, pour quand les autres manquent")
    o = a.parse_args()
    rang, parts = map(int, o.part.split("/"))
    serveur = subprocess.Popen(["node", str(ICI.parent / "site/essais/servir.mjs"), o.site, "0"], stdout=subprocess.PIPE, text=True)
    base = serveur.stdout.readline().strip()

    def lire(u: str) -> str:
        with urllib.request.urlopen(base + u) as r:
            return r.read().decode()

    def titre(u: str) -> str:
        return html.unescape(re.search(r"<title>(.*?)</title>", lire(u))[1]).removeprefix("195 Eyes : ")

    def page_ouverte(route) -> None:  # le mur se compose au chargement : le style doit déjà être là
        r, seul = route.fetch(), not route.request.url.endswith(mur)
        style = STYLE.replace("VAR", "760" if seul else "700").replace("PAD", "70" if seul else "40").replace("HAU", "296" if seul else "352")
        route.fulfill(response=r, body=re.sub(r'data-etat="\w+"(?: data-part="[\d.]+")?', 'data-etat="ouvert" data-part="0.35"', re.sub(r' data-etat="moi"', ' data-etat="ouvert"', r.text())).replace("</head>", f"<style>{style}</style></head>"))

    faits, mur = 0, ""
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(channel="msedge" if os.name == "nt" else None)
            c = b.new_context(viewport={"width": 1200, "height": 630}, color_scheme="dark", reduced_motion="reduce", bypass_csp=True)
            g = c.new_page()
            g.route(lambda u: u.startswith(base) and "." not in u.rsplit("/", 1)[1], page_ouverte)

            def photographier(u: str, texte: str, f: pathlib.Path, seul: bool) -> None:
                g.goto(base + u, wait_until="commit")
                g.wait_for_selector(".pied", state="attached")
                g.evaluate(MONTER, [texte, seul])
                g.wait_for_selector(".mur.peint", state="attached", timeout=8000)
                g.wait_for_timeout(260)
                f.parent.mkdir(parents=True, exist_ok=True)
                g.screenshot(path=str(f), **({"type": "png"} if f.suffix == ".png" else {"type": "jpeg", "quality": 80}))

            n = 0
            for l in o.langues.split(","):
                t = lire(f"/{l}/")
                onglets = re.findall(r'<a[^>]* href="([^"#]+)"', re.search(r'class="onglets".*?</nav>', t, re.S)[0])[:6]
                mur = onglets[1]
                slogan = html.unescape(re.sub("<[^>]+>", "", re.search(r'class="slogan"[^>]*>(.*?)</p>', t, re.S)[1])).strip()
                if o.generale:
                    photographier(mur, "", o.sortie / "partage.png", False)
                    faits = 1
                    break
                for k, u in zip(ONGLETS, onglets, strict=True):
                    n += 1
                    if o.codes or n % parts != rang - 1:
                        continue
                    photographier(onglets[1], slogan if k == "aujourdhui" else titre(u), o.sortie / l / f"{k}.jpg", False)
                    faits += 1
                liste = onglets[4]
                for u in dict.fromkeys(re.findall(rf'href="({liste}/[\w-]+)"', lire(liste))):
                    n += 1
                    if n % parts != rang - 1:
                        continue
                    fiche = lire(u)
                    code = re.search(r'data-mur="seul".*?data-pays="(\w\w)"', fiche, re.S)[1]
                    if o.codes and code not in o.codes.split(","):
                        continue
                    photographier(u, titre(f"/{l}/{u.rsplit('/', 1)[1]}"), o.sortie / l / f"{code}.jpg", True)
                    faits += 1
            b.close()
    finally:
        serveur.terminate()
    print(f"{faits} images")
    return 0


if __name__ == "__main__":
    sys.exit(main())
