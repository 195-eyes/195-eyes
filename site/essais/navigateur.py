"""Ouvre les vraies pages dans un vrai navigateur, sans fenêtre, et vérifie ce qu'un visiteur ferait.

    python site/essais/navigateur.py <adresse du serveur local> '{"heure": "2026-12-31T09:30:00Z"}' [dossier de photos]

Se lance par tests/site-navigateur.test.mjs, avec le Python de l'atelier (Playwright). Une ligne par contrôle ; code 1 si un seul rate.
"""
import json
import pathlib
import sys

from playwright.sync_api import sync_playwright

BASE = sys.argv[1]
CAS = json.loads(sys.argv[2])
PHOTOS = pathlib.Path(sys.argv[3]) if len(sys.argv) > 3 else None
ratés = []


def dire(vrai, quoi, detail=""):
    print(("oui  " if vrai else "NON  ") + quoi + (f" : {detail}" if detail and not vrai else ""))
    if not vrai:
        ratés.append(quoi)


ESPION = """
window.__fautes = [];
addEventListener('securitypolicyviolation', (e) => __fautes.push(`${e.violatedDirective} ${e.blockedURI} ${e.sample}`));
new PerformanceObserver((l) => { for (const x of l.getEntries()) if (!x.hadRecentInput) window.__decalage = (window.__decalage || 0) + x.value; }).observe({ type: 'layout-shift', buffered: true });
"""


def ouvrir(nav, l=390, h=844, langue="fr-FR", fuseau="Europe/Paris", js=True, sw="block"):
    c = nav.new_context(viewport={"width": l, "height": h}, locale=langue, timezone_id=fuseau, java_script_enabled=js, service_workers=sw, permissions=["clipboard-read", "clipboard-write"], accept_downloads=True)
    if js:
        c.add_init_script(ESPION)
    g = c.new_page()
    g.fautes, g.demandes = [], []
    g.on("console", lambda m: g.fautes.append(m.text) if m.type == "error" else None)
    g.on("pageerror", lambda e: g.fautes.append(str(e)))
    g.on("requestfinished", lambda r: g.demandes.append((r.url, r.sizes()["responseBodySize"])))
    return c, g


def propre(g, nom):
    f = g.fautes + g.evaluate("window.__fautes")
    dire(not f, f"{nom} : aucune erreur, aucune violation de la politique de contenu", " | ".join(f)[:400])


with sync_playwright() as p:
    nav = p.chromium.launch(channel="msedge", headless=True)

    # Chaque genre de page, en français et en arabe, au téléphone et à l'ordinateur.
    pages = {"accueil": "/fr/", "aujourdhui": "/fr/france", "sujets": "/fr/sujets", "sujet": "/fr/sujets/inflation", "comparer": "/fr/comparer", "inapercu": "/fr/passe-inapercu/france", "inapercus": "/fr/passe-inapercu", "pays": "/fr/pays",
             "fiche": "/fr/pays/france", "donnees": "/fr/donnees", "methode": "/fr/methode", "choix": "/fr/mes-choix", "attente": "/fr/coree-du-nord", "vide": "/fr/tuvalu", "ar-aujourdhui": "/ar/egypt", "ar-comparer": "/ar/compare", "ar-donnees": "/ar/data", "robot": "/robot"}
    for nom, u in pages.items():
        for l in (320, 1440):
            c, g = ouvrir(nav, l, 844 if l < 800 else 900)
            r = g.goto(BASE + u, wait_until="networkidle")
            m = g.evaluate("""({ l: document.documentElement.scrollWidth, c: document.documentElement.clientWidth, h1: document.querySelectorAll('h1').length, dir: document.documentElement.dir, d: window.__decalage || 0,
              petits: [...document.querySelectorAll('main *, header *, footer *')].filter((e) => e.childNodes.length && [...e.childNodes].some((n) => n.nodeType === 3 && n.data.trim()) && parseFloat(getComputedStyle(e).fontSize) < 16 && e.checkVisibility() && !e.closest('svg')).length })""")
            dire(r.status == 200 and m["h1"] == 1, f"{nom} {l} : la page répond, avec un seul grand titre", str((r.status, m)))
            dire(m["l"] <= m["c"], f"{nom} {l} : pas de défilement de côté", str(m))
            dire(m["d"] <= 0.02, f"{nom} {l} : rien ne bouge au chargement", str(m["d"]))
            dire(m["petits"] == 0, f"{nom} {l} : aucun texte sous 16 pixels", str(m["petits"]))
            dire(all(x.startswith(BASE) for x, _ in g.demandes), f"{nom} {l} : rien ne vient d'ailleurs", str(g.demandes))
            dire(len(g.demandes) <= (10 if "aujourdhui" in nom or nom == "accueil" else 8), f"{nom} {l} : assez peu de requêtes", str([x for x, _ in g.demandes]))
            propre(g, f"{nom} {l}")
            if PHOTOS:
                g.screenshot(path=str(PHOTOS / f"{nom}-{l}.png"), full_page=True)
            c.close()

    # La racine : la langue et le pays de l'appareil, avant le premier affichage.
    for langue, fuseau, attendu in (("fr-FR", "Europe/Paris", "/fr/france"), ("fr-FR", "Africa/Dakar", "/fr/senegal"), ("ja-JP", "Asia/Tokyo", "/en/japan"), ("de-CH", "Europe/Zurich", "/de/"), ("en-US", "Asia/Calcutta", "/en/india")):
        c, g = ouvrir(nav, langue=langue, fuseau=fuseau)
        g.goto(BASE + "/", wait_until="load"); g.wait_for_url(lambda u: u != BASE + "/")
        dire(g.url.startswith(BASE + attendu), f"racine {langue} {fuseau} mène à {attendu}", g.url)
        c.close()

    # Dès le premier affichage, avant la base : l'heure de l'appareil, et comment le pays a été trouvé.
    c, g = ouvrir(nav); g.route("**/x/base-*.js", lambda r: r.abort()); g.goto(BASE + "/", wait_until="load"); g.wait_for_url("**/fr/france"); g.wait_for_load_state()
    dire("10:00" in g.text_content(".maj") and "UTC" not in g.text_content(".maj") and g.is_visible("[data-devine]"), "avant la base : l'heure est celle de l'appareil, et la page dit d'où vient le pays", g.text_content(".maj")); c.close()

    # Un visiteur : il choisit un pays, le retrouve partout, le garde.
    c, g = ouvrir(nav, 1440, 900)
    g.goto(BASE + "/fr/comparer", wait_until="networkidle")
    g.click("[data-choisir]"); g.fill("dialog input", "bres"); g.click("dialog [data-pays-choisi]")
    dire(g.text_content("[data-mon-pays]") == "Brésil", "choisir un pays : la tête le montre", g.text_content("[data-mon-pays]"))
    g.reload(wait_until="commit"); g.wait_for_selector("main"); dire(g.text_content("[data-mon-pays]") == "Brésil", "le pays choisi est écrit dès que la page arrive"); g.wait_for_load_state("networkidle")
    g.goto(BASE + "/fr/pays/japon", wait_until="networkidle"); dire("la presse japonaise" in g.text_content("[data-vers-vous]") or "sa presse" in g.text_content("[data-vers-vous]"), "la fiche d'un pays mène à ce que sa presse dit du vôtre", g.text_content("[data-vers-vous]"))
    g.click('[data-onglet="aujourdhui"]:not(.logo)'); g.wait_for_url("**/fr/bresil"); dire(True, "l'onglet « Aujourd'hui » mène au pays choisi")
    g.goto(BASE + "/fr/", wait_until="load"); g.wait_for_url("**/fr/bresil"); dire(True, "l'accueil de la langue mène au pays choisi")
    # Suivre, puis retrouver ses suivis.
    g.click('[data-suivre="pays:BR"]'); g.goto(BASE + "/fr/sujets/inflation", wait_until="networkidle"); g.click('[data-suivre="sujet:Q35865"]'); g.wait_for_function("document.querySelector('[data-suivre]').dataset.suivi === 'true'")
    g.goto(BASE + "/fr/france", wait_until="networkidle"); s = g.text_content("[data-suivis]")
    dire(g.is_visible("[data-suivis]") and "Brésil" in s and "Inflation" in s, "les suivis passent en premier", s)
    g.goto(BASE + "/fr/mes-choix", wait_until="networkidle"); g.wait_for_selector("[data-code] svg")
    g.click("[data-copier-choix]"); lien = g.evaluate("navigator.clipboard.readText()")
    dire(lien.endswith("/fr/mes-choix#p=BR&s=Q35865"), "copier mes choix : un lien, les choix après #", lien)
    propre(g, "mes choix")
    c2, g2 = ouvrir(nav); g2.goto(lien, wait_until="networkidle"); g2.wait_for_function("document.querySelector('[data-choix]').textContent.includes('Inflation')")
    dire("#" not in g2.url and "Brésil" in g2.text_content("[data-choix]"), "le lien ouvert ailleurs rend les choix"); c2.close()
    c2, g2 = ouvrir(nav); g2.goto(BASE + "/fr/mes-choix#p=<img src=x>.ZZ.FR&s=Q1;alert(1).Q99999999999999", wait_until="networkidle"); g2.wait_for_selector("[data-choix] [role=status]")
    x = g2.evaluate("localStorage.getItem('195.suivis')"); dire(json.loads(x)["p"] == ["FR"] and json.loads(x)["s"] == [], "un lien piégé ne laisse passer que ce qui existe", x); propre(g2, "lien piégé"); c2.close()
    g.click("[data-tout-effacer]"); g.wait_for_selector("[role=status]"); dire(g.evaluate("Object.keys(localStorage).length") == 0, "tout effacer efface tout")
    c.close()

    # La recherche, dans deux écritures : la même réponse, deux requêtes au plus.
    reponses = []
    for mot, u in (("inflation", "/fr/sujets"), ("تضخم", "/fr/sujets")):
        c, g = ouvrir(nav); g.goto(BASE + u, wait_until="networkidle"); avant = len(g.demandes)
        g.fill("#q", mot); g.wait_for_selector("[data-sujet-choisi]"); g.click("[data-sujet-choisi]"); g.wait_for_selector("[data-reponse] .gros"); g.wait_for_timeout(200)
        reponses.append(g.text_content("[data-reponse] .gros")); dire(sum("/d/" in x for x, _ in g.demandes[avant:]) <= 2, f"recherche « {mot} » : deux requêtes au plus", str(g.demandes[avant:])); propre(g, "recherche"); c.close()
    dire(reponses[0] == reponses[1] and "pays" in reponses[0], "deux écritures, une seule réponse", str(reponses))
    c, g = ouvrir(nav); g.goto(BASE + "/fr/sujets", wait_until="networkidle"); g.fill("#q", "zzyzx"); g.wait_for_selector("[data-propositions] li"); dire(not g.query_selector("[data-sujet-choisi]"), "un mot inconnu a une réponse honnête"); c.close()

    # La preuve, la citation, l'image du jour.
    c, g = ouvrir(nav, 1440, 900); g.goto(BASE + "/fr/france", wait_until="networkidle")
    g.click(".parlent details summary"); g.click(".parlent details[open] [data-preuve]"); g.wait_for_selector(".preuve li"); dire(len(g.query_selector_all(".preuve li")) > 0, "la preuve s'ouvre d'un clic")
    g.click("[data-copier]"); x = g.evaluate("navigator.clipboard.readText()"); dire("https://" in x and len(x) > 40, "copier la citation", x)
    with g.expect_download() as d:
        g.click('[data-image="carre"]')
    f = pathlib.Path(d.value.path()); dire(f.read_bytes()[:4] == b"\x89PNG", "l'image du jour se dessine sur l'appareil")
    if PHOTOS:
        (PHOTOS / "image-du-jour.png").write_bytes(f.read_bytes())
    dire(g.evaluate("document.querySelectorAll('.titre script, .titre img, .preuve script, .preuve img').length") == 0, "un titre hostile reste du texte"); propre(g, "preuve et image"); c.close()

    # Un œil touché ouvre les titres de son pays, même sans JavaScript.
    for js in (True, False):
        c, g = ouvrir(nav, 1440, 900, js=js); g.goto(BASE + "/fr/france", wait_until="load"); a = g.locator(".mur a").first; code = a.get_attribute("href")[1:]; a.click(); g.wait_for_timeout(200)
        dire(g.locator(f"#{code}").is_visible(), f"toucher un œil ouvre ses titres {'avec' if js else 'sans'} JavaScript"); c.close()

    # Sans JavaScript : tout se lit, rien ne promet ce qui ne marche pas.
    c, g = ouvrir(nav, js=False); g.goto(BASE + "/fr/france"); dire(g.locator("h1").is_visible() and g.locator(".titre h3").first.is_visible() and not g.locator(".si-js").first.is_visible(), "sans JavaScript, la page se lit"); g.goto(BASE + "/"); dire(g.locator("main a").count() == 6, "sans JavaScript, la racine montre les six langues"); c.close()

    # Le silence : un titre dont l'heure vient se cache tout seul, même hors ligne, et se montre après.
    for minutes, vu in ((0, True), (60 * 24 * 3, False), (60 * 24 * 5, True)):
        c, g = ouvrir(nav); g.clock.install(time=CAS["heure"]); g.clock.fast_forward(minutes * 60_000); g.goto(BASE + "/fr/bresil", wait_until="load"); g.wait_for_timeout(200)
        x = g.locator("[data-silence]").first; dire(x.is_visible() == vu, f"silence, {minutes // 1440} jours après : le titre est {'montré' if vu else 'caché'}")
        if not vu:
            dire(g.locator("[data-tu]").first.is_visible() and "élection" in g.locator("[data-tu]").first.text_content(), "silence : la page le dit")
        c.close()

    # Hors ligne : la dernière page « Aujourd'hui », et rien d'autre.
    c, g = ouvrir(nav, sw="allow"); g.goto(BASE + "/fr/france", wait_until="load"); g.wait_for_function("caches.has('derniere-page').then(async (x) => x && !!(await (await caches.open('derniere-page')).match('/hors-ligne/date')))", timeout=15_000)
    c.set_offline(True); g.goto(BASE + "/fr/comparer", wait_until="load"); dire("France" in g.text_content("h1") and g.locator("[data-hors-ligne]").first.is_visible(), "hors ligne : la dernière page gardée, et la page le dit", g.text_content("h1")); c.close()

    # Une adresse perdue, dans la bonne langue ; les protections, sur la réponse elle-même.
    c, g = ouvrir(nav); r = g.goto(BASE + "/ar/nulle/part"); dire(r.status == 404 and g.evaluate("document.documentElement.lang") == "ar", "une adresse perdue répond 404 dans sa langue")
    h = g.goto(BASE + "/fr/france").headers; dire("unsafe-inline" not in h["content-security-policy"] and "default-src 'none'" in h["content-security-policy"], "la politique de contenu est stricte"); c.close()
    nav.close()

print(f"{len(ratés)} raté(s)")
sys.exit(1 if ratés else 0)
