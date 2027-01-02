"""Ouvre les vraies pages dans un vrai navigateur, sans fenêtre, et vérifie ce qu'un visiteur ferait.

    python site/essais/navigateur.py <partie> <adresse du serveur local> '{"heure": "2026-12-31T09:30:00Z", "site": "<dossier>"}' [dossier de photos]

Les parties ne dépendent pas l'une de l'autre et se lancent ensemble (tests/site-navigateur.test.mjs). NAVIGATEUR : msedge, chrome,
chromium, firefox ou webkit. Une ligne par contrôle ; code 1 si un seul rate.
"""
import re
import json
import os
import pathlib
import subprocess
import sys

from playwright.sync_api import sync_playwright

PARTIE, BASE = sys.argv[1:3]
CAS = json.loads(sys.argv[3])
PHOTOS = pathlib.Path(sys.argv[4]) if len(sys.argv) > 4 else None
NOM = os.environ.get("NAVIGATEUR") or "msedge"
CHROMIUM = NOM in ("msedge", "chrome", "chromium")
ratés = []


def dire(vrai, quoi, detail=""):
    print(("oui  " if vrai else "NON  ") + quoi + (f" : {detail}" if detail and not vrai else ""), flush=True)
    if not vrai:
        ratés.append(quoi)


# Le presse-papiers de l'appareil n'est jamais touché : ce que la page y met se lit ici, dans tous les navigateurs.
ESPION = """
window.__fautes = []; window.__copie = '';
addEventListener('securitypolicyviolation', (e) => __fautes.push(`${e.violatedDirective} ${e.blockedURI} ${e.sample}`));
try { new PerformanceObserver((l) => { for (const x of l.getEntries()) if (!x.hadRecentInput) window.__decalage = (window.__decalage || 0) + x.value; }).observe({ type: 'layout-shift', buffered: true }); } catch {}
Object.defineProperty(Navigator.prototype, 'clipboard', { configurable: true, get: () => ({ writeText: async (s) => { window.__copie = s; } }) });
"""


def ouvrir(nav, l=390, h=844, langue="fr-FR", fuseau="Europe/Paris", js=True, sw="block", horloge=True):
    """« horloge » : la page croit être à l'heure de la journée inventée. À la vraie heure, elle vieillirait, et l'essai changerait de réponse un jour."""
    c = nav.new_context(viewport={"width": l, "height": h}, locale=langue, timezone_id=fuseau, java_script_enabled=js, service_workers=sw, accept_downloads=True)
    if js:
        c.add_init_script(ESPION)
    g = c.new_page()
    if horloge:
        g.clock.set_fixed_time(CAS["heure"])
    g.fautes, g.demandes = [], []
    g.on("console", lambda m: g.fautes.append(m.text) if m.type == "error" else None)
    g.on("pageerror", lambda e: g.fautes.append(str(e)))
    g.on("requestfinished", lambda r: g.demandes.append(r.url))
    return c, g


def propre(g, nom):
    f = g.fautes + g.evaluate("window.__fautes")
    dire(not f, f"{nom} : aucune erreur, aucune violation de la politique de contenu", " | ".join(f)[:400])


def chaque_page(nav, l):
    """Chaque genre de page, en français et en arabe."""
    pages = {"accueil": "/fr/", "aujourdhui": "/fr/france", "sujets": "/fr/sujets", "sujet": "/fr/sujets/inflation", "comparer": "/fr/comparer", "inapercu": "/fr/passe-inapercu/france", "inapercus": "/fr/passe-inapercu", "pays": "/fr/pays",
             "fiche": "/fr/pays/france", "donnees": "/fr/donnees", "methode": "/fr/methode", "choix": "/fr/mes-choix", "attente": "/fr/coree-du-nord", "vide": "/fr/tuvalu", "ar-aujourdhui": "/ar/egypt", "ar-comparer": "/ar/compare", "ar-donnees": "/ar/data", "robot": "/robot"}
    for nom, u in pages.items():
        c, g = ouvrir(nav, l, 844 if l < 800 else 900)
        r = g.goto(BASE + u, wait_until="networkidle")
        m = g.evaluate("""({ l: document.documentElement.scrollWidth, c: document.documentElement.clientWidth, h1: document.querySelectorAll('h1').length, dir: document.documentElement.dir, d: window.__decalage || 0,
          petits: [...document.querySelectorAll('main *, header *, footer *')].filter((e) => e.childNodes.length && [...e.childNodes].some((n) => n.nodeType === 3 && n.data.trim()) && parseFloat(getComputedStyle(e).fontSize) < 16 && e.checkVisibility() && !e.closest('svg')).length })""")
        dire(r.status == 200 and m["h1"] == 1, f"{nom} {l} : la page répond, avec un seul grand titre", str((r.status, m)))
        dire(m["l"] <= m["c"], f"{nom} {l} : pas de défilement de côté", str(m))
        dire(m["d"] <= 0.02, f"{nom} {l} : rien ne bouge au chargement", str(m["d"]))
        dire(m["petits"] == 0, f"{nom} {l} : aucun texte sous 16 pixels", str(m["petits"]))
        dire(all(x.startswith(BASE) for x in g.demandes), f"{nom} {l} : rien ne vient d'ailleurs", str(g.demandes))
        # Le bas du fond et les yeux des marges viennent après coup, sur grand écran : ils se comptent à part.
        apres = [x for x in g.demandes if re.search(r"/x/(main-\d|nuit|nuit-tel" + ("|gouache" if "donnees" in nom or nom == "fiche" else "") + r")\.", x)]; d = len(g.demandes) - len(apres)
        dire(d <= (10 if "aujourdhui" in nom or nom == "accueil" else 8) and len(apres) <= (9 if l >= 1200 else 2), f"{nom} {l} : assez peu de requêtes", f"{d} et {len(apres)} : {g.demandes}")
        propre(g, f"{nom} {l}")
        if PHOTOS:
            g.screenshot(path=str(PHOTOS / f"{nom}-{l}-{NOM}.png"), full_page=True)
        c.close()


def parcours(nav):
    """Le même chemin dans les six langues et sept largeurs, en touchant ce qu'un visiteur touche : changer de langue, « Plus » sous un titre, puis les six onglets."""
    for langue, sens in (("fr", "ltr"), ("en", "ltr"), ("es", "ltr"), ("pt", "ltr"), ("ar", "rtl"), ("de", "ltr")):
        for l in (320, 360, 412, 768, 1280, 1920, 2560):
            c, g = ouvrir(nav, l, 844 if l < 800 else 900, langue={"ar": "ar-EG", "pt": "pt-BR"}.get(langue, f"{langue}-{langue.upper()}")); ici = f"{langue} {l}"; maux = []

            def juste(quoi):
                m = g.evaluate("({ h: document.querySelectorAll('h1').length, l: document.documentElement.lang, d: document.documentElement.dir, c: document.documentElement.clientWidth, s: document.documentElement.scrollWidth })")
                if m["h"] != 1 or m["l"] != langue or m["d"] != sens or m["s"] > m["c"]:
                    maux.append(f"{quoi} {m}")
                maux.extend(f"{quoi} : {x}" for x in g.evaluate("window.__fautes"))  # la liste repart de zéro à chaque page

            def toucher(quoi):
                """Ce qui n'est pas à l'écran est derrière « Menu », sur un téléphone."""
                if not g.locator(quoi + ":visible").count():
                    g.locator('[popovertarget="menu"]:visible').first.click()
                g.locator(quoi + ":visible").first.click()
            g.goto(BASE + ("/en/france" if langue == "fr" else "/fr/france"), wait_until="load")
            toucher("details.langues > summary"); toucher(f'details.langues a[data-langue="{langue}"]')
            g.wait_for_url(f"**/{langue}/**"); g.wait_for_load_state("load"); juste("la page du pays")
            titre = g.locator("article.titre").first; lien = titre.locator("h3 a")
            dire(lien.get_attribute("href").startswith("https://") and "noopener" in lien.get_attribute("rel") and titre.locator("time").is_visible() and titre.locator("[data-m]").is_visible(), f"{ici} : un titre mène à son article, avec son média et son heure")
            titre.locator("details.plus summary").click(); dire(titre.locator("[data-signaler]").is_visible(), f"{ici} : « Plus » s'ouvre")
            for onglet in ("sujets", "comparer", "inapercu", "pays", "donnees", "aujourdhui"):
                avant, lien = g.url, f'[data-onglet="{onglet}"]:not(.logo)'; voulu = g.get_attribute(lien, "href"); toucher(lien); g.wait_for_url(lambda u: u != avant); g.wait_for_load_state("load"); juste(onglet)
                if not g.url.split("#")[0].endswith(voulu):
                    maux.append(f"{onglet} mène à {g.url}, et non à {voulu}")
                elif g.locator(lien).first.get_attribute("aria-current") != "page":
                    maux.append(f"{onglet} ne se dit pas ouvert sur {g.url}")
            dire(not maux, f"{ici} : sept pages, dans la bonne langue et le bon sens, sans rien qui dépasse", " | ".join(maux)[:600]); propre(g, ici); c.close()


def attendre(g, quoi, secondes=10):
    """Comme wait_for_function, sans la chaîne exécutée dans la page : notre politique de contenu la refuse, et Firefox lui obéit."""
    for _ in range(secondes * 20):
        if g.evaluate(quoi):
            return
        g.wait_for_timeout(50)
    raise AssertionError(f"jamais arrivé : {quoi}")


def visiteur(nav):
    # La racine : la langue et le pays de l'appareil, avant le premier affichage.
    for langue, fuseau, attendu in (("fr-FR", "Europe/Paris", "/fr/france"), ("fr-FR", "Africa/Dakar", "/fr/senegal"), ("ja-JP", "Asia/Tokyo", "/en/japan"), ("de-CH", "Europe/Zurich", "/de/"), ("en-US", "Asia/Kolkata" if NOM == "firefox" else "Asia/Calcutta", "/en/india")):
        c, g = ouvrir(nav, langue=langue, fuseau=fuseau)
        g.goto(BASE + "/", wait_until="commit"); g.wait_for_url(lambda u: u != BASE + "/")
        dire(g.url.startswith(BASE + attendu), f"racine {langue} {fuseau} mène à {attendu}", g.url)
        c.close()

    # Dès le premier affichage, avant la base : l'heure de l'appareil, et comment le pays a été trouvé.
    c, g = ouvrir(nav); g.route("**/x/base-*.js", lambda r: r.abort()); g.goto(BASE + "/", wait_until="commit"); g.wait_for_url("**/fr/france"); g.wait_for_load_state()
    dire("10:00" in g.text_content(".maj") and "UTC" not in g.text_content(".maj") and g.is_visible("[data-devine]"), "avant la base : l'heure est celle de l'appareil, et la page dit d'où vient le pays", g.text_content(".maj")); c.close()

    # Un visiteur : il choisit un pays, le retrouve partout, le garde.
    c, g = ouvrir(nav, 1440, 900)
    g.goto(BASE + "/fr/comparer", wait_until="networkidle")
    g.click("[data-choisir]"); g.fill("dialog input", "bres"); g.click("dialog [data-pays-choisi]")
    dire(g.text_content("[data-mon-pays]") == "Brésil", "choisir un pays : la tête le montre", g.text_content("[data-mon-pays]"))
    g.reload(wait_until="commit"); g.wait_for_selector("main"); dire(g.text_content("[data-mon-pays]") == "Brésil", "le pays choisi est écrit dès que la page arrive"); g.wait_for_load_state("networkidle")
    g.goto(BASE + "/fr/pays/japon", wait_until="networkidle"); dire("la presse japonaise" in g.text_content("[data-vers-vous]") or "sa presse" in g.text_content("[data-vers-vous]"), "la fiche d'un pays mène à ce que sa presse dit du vôtre", g.text_content("[data-vers-vous]"))
    g.goto(BASE + "/fr/pays/tuvalu", wait_until="networkidle"); dire("sa presse" not in g.text_content("main"), "un pays sans journal lu ne promet pas « ce que sa presse dit »")
    g.click('[data-onglet="aujourdhui"]:not(.logo)'); g.wait_for_url("**/fr/bresil"); dire(True, "l'onglet « Aujourd'hui » mène au pays choisi")
    g.goto(BASE + "/fr/", wait_until="commit"); g.wait_for_url("**/fr/bresil"); g.wait_for_load_state("networkidle"); dire(True, "l'accueil de la langue mène au pays choisi")
    # Suivre, puis retrouver ses suivis.
    g.click('[data-suivre="pays:BR"]'); g.goto(BASE + "/fr/sujets/inflation", wait_until="networkidle"); g.click('[data-suivre="sujet:Q35865"]'); attendre(g, "document.querySelector('[data-suivre]').dataset.suivi === 'true'")
    g.goto(BASE + "/fr/france", wait_until="networkidle"); s = g.text_content("[data-suivis]")
    dire(g.is_visible("[data-suivis]") and "Brésil" in s and "Inflation" in s, "les suivis passent en premier", s)
    g.goto(BASE + "/fr/mes-choix", wait_until="networkidle"); g.wait_for_selector("[data-code] svg")
    g.click("[data-copier-choix]"); lien = g.evaluate("window.__copie")
    dire(lien.endswith("/fr/mes-choix#p=BR&s=Q35865"), "copier mes choix : un lien, les choix après #", lien)
    propre(g, "mes choix")
    c2, g2 = ouvrir(nav); g2.goto(lien, wait_until="networkidle"); attendre(g2, "document.querySelector('[data-choix]').textContent.includes('Inflation')")
    dire("#" not in g2.url and "Brésil" in g2.text_content("[data-choix]"), "le lien ouvert ailleurs rend les choix"); c2.close()
    c2, g2 = ouvrir(nav); g2.goto(BASE + "/fr/mes-choix#p=<img src=x>.ZZ.FR&s=Q1;alert(1).Q99999999999999", wait_until="networkidle"); g2.wait_for_selector("[data-choix] [role=status]")
    x = g2.evaluate("localStorage.getItem('195.suivis')"); dire(json.loads(x)["p"] == ["FR"] and json.loads(x)["s"] == [], "un lien piégé ne laisse passer que ce qui existe", x); propre(g2, "lien piégé"); c2.close()
    g.click("[data-tout-effacer]"); g.wait_for_selector("[role=status]"); dire(g.evaluate("Object.keys(localStorage).length") == 0, "tout effacer efface tout")
    # Lire un autre pays ne change pas le mien.
    c2, g2 = ouvrir(nav); g2.goto(BASE + "/fr/", wait_until="networkidle"); g2.evaluate("localStorage.setItem('195.pays', 'FR')"); g2.goto(BASE + "/fr/japon", wait_until="networkidle"); g2.goto(BASE + "/fr/comparer", wait_until="networkidle")
    dire(g2.text_content("[data-mon-pays]").strip() == "France" and g2.get_attribute('[data-onglet="aujourdhui"]', "href") == "/fr/france", "lire le Japon ne change pas « votre pays »", g2.text_content("[data-mon-pays]")); c2.close()
    # Arrêter les animations : le choix tient d'une page à l'autre.
    g.goto(BASE + "/fr/france", wait_until="networkidle"); g.click("[data-arret]"); g.goto(BASE + "/fr/sujets", wait_until="networkidle")
    dire(g.evaluate("document.documentElement.classList.contains('arret')") and "elancer" in g.text_content("[data-arret]"), "« Arrêter les animations » tient d'une page à l'autre")
    vu = g.is_visible("[data-arret]"); g.emulate_media(reduced_motion="reduce"); dire(vu and not g.is_visible("[data-arret]"), "un appareil qui demande le calme ne montre pas un bouton inutile")
    c.close()


def recherche(nav):
    # Dans deux écritures : la même réponse, deux requêtes au plus.
    reponses = []
    for mot in ("inflation", "تضخم"):
        c, g = ouvrir(nav); g.goto(BASE + "/fr/sujets", wait_until="networkidle"); avant = len(g.demandes)
        g.fill("#q", mot); g.wait_for_selector("[data-sujet-choisi]"); g.click("[data-sujet-choisi]"); g.wait_for_selector("[data-reponse] .gros"); g.wait_for_timeout(200)
        reponses.append(g.text_content("[data-reponse] .gros")); dire(sum("/d/" in x for x in g.demandes[avant:]) <= 2, f"recherche « {mot} » : deux requêtes au plus", str(g.demandes[avant:])); propre(g, "recherche"); c.close()
    dire(reponses[0] == reponses[1] and "pays" in reponses[0], "deux écritures, une seule réponse", str(reponses))
    c, g = ouvrir(nav); g.goto(BASE + "/fr/sujets", wait_until="networkidle"); g.fill("#q", "zzyzx"); g.wait_for_selector("[data-propositions] li"); dire(not g.query_selector("[data-sujet-choisi]"), "un mot inconnu a une réponse honnête"); g.fill("#q", "bresil"); g.wait_for_selector("[data-propositions] a"); dire(g.get_attribute("[data-propositions] a", "href") == "/fr/bresil", "un pays tapé dans la recherche mène à sa page"); g.press("#q", "Enter"); g.wait_for_url("**/fr/bresil"); dire(True, "la touche Entrée ouvre le pays, s'il est seul"); g.goto(BASE + "/fr/sujets", wait_until="networkidle"); g.fill("#q", "coree"); g.wait_for_selector("[data-propositions] a"); g.press("#q", "Enter"); g.wait_for_timeout(600); dire(g.url.split("#")[0].endswith("/fr/sujets") and len(g.query_selector_all("[data-propositions] a")) != 1, "deux pays du même nom : Entrée ne choisit pas"); c.close()

    # La preuve, la citation, l'image du jour.
    c, g = ouvrir(nav, 1440, 900); g.goto(BASE + "/fr/france", wait_until="networkidle")
    g.click(".parlent details summary"); g.click(".parlent details[open] [data-preuve]"); g.wait_for_selector(".preuve li"); dire(len(g.query_selector_all(".preuve li")) > 0, "la preuve s'ouvre d'un clic")
    dire(not g.locator("[data-copier]").first.is_visible(), "copier et signaler attendent sous « Plus »"); g.locator(".titre .plus summary").first.click(); g.locator("[data-copier]").first.click(); x = g.evaluate("window.__copie"); dire("https://" in x and len(x) > 40, "copier la citation", x)
    for forme in ("carre", "haut"):
        with g.expect_download() as d:
            g.click(f'[data-image="{forme}"]')
        f = pathlib.Path(d.value.path()); dire(f.read_bytes()[:4] == b"\x89PNG", f"l'image du jour ({forme}) se dessine sur l'appareil")
        if PHOTOS:
            (PHOTOS / f"image-du-jour-{forme}-{NOM}.png").write_bytes(f.read_bytes())
    dire(g.evaluate("document.querySelectorAll('.titre script, .titre img, .preuve script, .preuve img').length") == 0, "un titre hostile reste du texte"); propre(g, "preuve et image"); c.close()

    # « Remplacer » : une boîte de boutons ; le titre choisi prend la place, l'autre devient disponible.
    c, g = ouvrir(nav); g.goto(BASE + "/fr/comparer", wait_until="networkidle"); li = g.locator(".sept li").first; avant = li.get_attribute("data-ligne")
    g.locator("[data-remplacer]").first.click(); b = g.locator("dialog [data-par]").first; par = b.text_content(); b.focus(); g.keyboard.press("Enter")
    dire(li.get_attribute("data-ligne") == par != avant and g.locator("dialog[open]").count() == 0 and g.evaluate("document.activeElement.matches('[data-remplacer]')") and g.locator(f'.autres li[data-ligne="{avant}"]').count() == 1, "remplacer un titre, au clavier", f"{avant} {par}"); propre(g, "remplacer"); c.close()

    # Un œil touché ouvre les titres de son pays, même sans JavaScript ; un œil fermé, demandé par un lien, dit pourquoi.
    for js in (True, False):
        c, g = ouvrir(nav, 1440, 900, js=js); g.goto(BASE + "/fr/france", wait_until="load"); a = g.locator(".mur a").first; code = a.get_attribute("href")[1:]; a.click(); g.wait_for_timeout(200)
        dire(g.locator(f"#{code}").is_visible(), f"toucher un œil ouvre ses titres {'avec' if js else 'sans'} JavaScript"); c.close()
    c, g = ouvrir(nav); g.goto(BASE + "/fr/france", wait_until="networkidle"); ferme = g.locator('.mur li[data-etat="ferme"]').first.get_attribute("data-pays"); g.goto(BASE + f"/fr/france?x#{ferme}", wait_until="networkidle")
    x = g.locator("[data-vise]"); dire(x.count() == 1 and x.is_visible() and len(x.text_content()) > 10, "un lien vers un pays qui ne dit rien le dit"); c.close()

    # Sans JavaScript : tout se lit, rien ne promet ce qui ne marche pas.
    c, g = ouvrir(nav, js=False); g.goto(BASE + "/fr/france"); dire(g.locator("h1").is_visible() and g.locator(".titre h3").first.is_visible() and not g.locator(".si-js").first.is_visible(), "sans JavaScript, la page se lit"); g.goto(BASE + "/"); dire(g.locator("main a").count() == 6, "sans JavaScript, la racine montre les six langues"); c.close()


def silence(nav):
    """Un titre dont l'heure vient se cache tout seul, partout où il est écrit, et se montre après."""
    for u in ("/fr/comparer", "/fr/passe-inapercu", CAS["absent"]) if CHROMIUM else ():  # sur une machine lente, la page s'affiche avant la fin : ce qui se cache ne doit rien déplacer
        c, g = ouvrir(nav, 1440, 900); c.new_cdp_session(g).send("Emulation.setCPUThrottlingRate", {"rate": 8}); g.goto(BASE + u, wait_until="networkidle"); d = g.evaluate("window.__decalage || 0")
        dire(d <= 0.02, f"machine lente, {u} : rien ne bouge au chargement", str(d)); c.close()
    for jours, vu in ((0, True), (3, False), (5, True)):
        for u, texte in (("/fr/bresil", CAS["tard"]), ("/fr/comparer", CAS["tete"]), ("/fr/passe-inapercu", CAS["tete"]), (CAS["absent"], CAS["tete"])):
            c, g = ouvrir(nav, horloge=False); g.clock.install(time=CAS["heure"]); g.clock.fast_forward(jours * 864e5); g.goto(BASE + u, wait_until="load"); g.wait_for_timeout(200)
            dire((texte in g.evaluate("document.body.innerText")) == vu, f"silence, {jours} jours après, {u} : le titre est {'montré' if vu else 'caché'}")
            dits = [x.text_content() for x in g.locator("[data-tu], [data-prevu]").all() if x.is_visible()]
            if jours == 3 and g.locator("[data-silence]").count():
                dire(len(dits) == 1 and "élection" in dits[0] and "4 janvier 2027" in dits[0], f"silence, {u} : la page le dit, une seule fois")
            if jours == 5:
                dire(not dits, f"silence fini, {u} : la page ne l'annonce plus")
            c.close()
    # La réponse de la recherche et la preuve arrivent après le chargement : elles se taisent aussi.
    # Sept jours sans nouvelle édition : plus un seul titre de presse ne se voit, où qu'il soit écrit, même dans la preuve d'un chiffre.
    tous = [s for x in json.loads(pathlib.Path(CAS["edition"]).read_text(encoding="utf-8"))["titres"] for s in (x["o"], x["t"].get("fr")) if s]
    for u in ("/fr/bresil", "/fr/comparer", "/fr/passe-inapercu", CAS["absent"]):
        c, g = ouvrir(nav, horloge=False); g.clock.install(time=CAS["heure"]); g.clock.fast_forward(7 * 864e5); g.goto(BASE + u, wait_until="load")
        g.evaluate("document.querySelectorAll('details').forEach((d) => { d.open = true; })")
        if u == "/fr/bresil":
            g.evaluate("document.querySelector('[data-preuve]').click()"); g.wait_for_selector(".preuve", state="attached")
        texte = g.evaluate("document.body.innerText"); vus = [s for s in tous if s in texte]
        dire(not vus and len(texte) > 200, f"sept jours après, {u} : aucun titre ({len(vus)} encore là)"); c.close()
    c, g = ouvrir(nav, horloge=False); g.clock.install(time=CAS["heure"]); g.clock.fast_forward(3 * 864e5); g.goto(BASE + "/fr/bresil", wait_until="load")
    bloc = g.locator(f'.parlent [data-de]:has([data-silence])').first; g.evaluate("(c) => { document.getElementById(c).closest('details').open = true; }", bloc.get_attribute("id")); bloc.locator("[data-preuve]").click(); g.wait_for_selector(".preuve li", state="attached")
    dire(CAS["tard"] not in g.evaluate("document.body.innerText"), "silence : la preuve se tait aussi")
    dire(g.evaluate("[...document.querySelectorAll('.preuve [data-silence]')].every((e) => e.hidden)") and g.locator(".preuve [data-silence]").count() > 0, "silence : dans la preuve, la ligne est là, et cachée"); c.close()
    # Un navigateur réglé pour refuser toute réserve : la page vit, et se tait quand même.
    for jours in (0, 3):
        c, g = ouvrir(nav, horloge=False); g.add_init_script("for (const s of ['localStorage', 'sessionStorage']) Object.defineProperty(window, s, { configurable: true, get() { throw new DOMException('refusé', 'SecurityError'); } });")
        g.clock.install(time=CAS["heure"]); g.clock.fast_forward(jours * 864e5); g.goto(BASE + "/fr/bresil", wait_until="load"); g.wait_for_timeout(200); x = g.evaluate("document.body.innerText")
        dire((CAS["tard"] in x) == (jours == 0) and g.evaluate("'pret' in document.documentElement.dataset || 'pret' in document.body.dataset") and not [f for f in g.fautes if "refus" in f or "denied" in f], f"réserve refusée, {jours} jours après : la page vit, le titre est {'montré' if jours == 0 else 'caché'}", str(g.fautes)[:300])
        dire("Titres à lire" in x and "Cinq titres à lire" not in x, f"{jours} jours après : un titre peut se taire, leur nombre ne se dit pas"); c.close()
    # Une page restée ouverte : le titre se cache à l'heure dite, sans rien toucher ; et la page dit qu'elle a vieilli.
    c, g = ouvrir(nav, horloge=False); g.clock.install(time=CAS["heure"]); g.goto(BASE + "/fr/bresil", wait_until="load"); g.wait_for_timeout(200)
    dire(CAS["tard"] in g.evaluate("document.body.innerText") and not g.is_visible("[data-retard]"), "une page fraîche ne parle pas de retard")
    g.clock.fast_forward(5 * 36e5); g.wait_for_timeout(100); dire(g.is_visible("[data-retard]"), "une page restée ouverte dit qu'elle a pris du retard")
    g.clock.fast_forward(3 * 864e5); g.wait_for_timeout(100); dire(CAS["tard"] not in g.evaluate("document.body.innerText"), "une page restée ouverte cache le titre à l'heure dite"); c.close()


def hors_ligne(nav):
    """La dernière page « Aujourd'hui », et rien d'autre. Le site s'arrête pour de vrai : l'appareil, lui, se croit toujours en ligne."""
    servir = subprocess.Popen(["node", str(pathlib.Path(__file__).with_name("servir.mjs")), CAS["site"], "0"], stdout=subprocess.PIPE, text=True); ici = servir.stdout.readline().strip()
    try:
        c, g = ouvrir(nav, sw="allow", horloge=False); g.goto(ici + "/fr/france", wait_until="load"); attendre(g, "caches.has('derniere-page').then(async (x) => x && !!(await (await caches.open('derniere-page')).match('/hors-ligne/date')) && !!navigator.serviceWorker.controller)", 15)
        g.wait_for_timeout(500)  # le moteur de Safari, sans dossier à lui, perd une réserve écrite à l'instant même où l'on quitte la page
        dire(not g.is_visible("p[data-copie]"), "en ligne, la page n'est pas une copie")
        servir.kill(); servir.wait()
        g.goto(ici + "/fr/comparer", wait_until="load"); g.wait_for_load_state()
        dire(g.url == ici + "/fr/france" and "France" in g.text_content("h1"), "le site ne répond plus : la page gardée, à sa propre adresse", g.url)
        dire(g.is_visible("p[data-copie]") and not g.is_visible("p[data-hors-ligne]") and not g.is_visible("p[data-retard]"), "la page dit qu'elle est une copie, une seule fois")
        g.goto(ici + "/de/", wait_until="load"); dire("France" in g.text_content("h1"), "l'accueil d'une autre langue y mène aussi", g.url)
        if CHROMIUM:
            c.set_offline(True); g.goto(ici + "/fr/france", wait_until="load"); dire(g.is_visible("p[data-hors-ligne]") and not g.is_visible("p[data-copie]"), "sans réseau : l'autre phrase, et elle seule")
        g.evaluate("caches.open('derniere-page').then((c) => c.put('/hors-ligne/date', new Response(String(Date.now() - 9 * 864e5))))")
        r = g.goto(ici + "/fr/france", wait_until="load"); dire(r.status == 503 and "France" not in g.text_content("body") and not g.evaluate("caches.has('derniere-page')"), "après huit jours, la copie est effacée, et la page le dit", g.text_content("body")[:200])
        c.close()
    finally:
        servir.kill()


def protections(nav):
    # Une adresse perdue, dans la bonne langue ; les protections, sur la réponse elle-même.
    c, g = ouvrir(nav); r = g.goto(BASE + "/ar/nulle/part"); dire(r.status == 404 and g.evaluate("document.documentElement.lang") == "ar", "une adresse perdue répond 404 dans sa langue")
    h = g.goto(BASE + "/fr/france").headers; dire("unsafe-inline" not in h["content-security-policy"] and "default-src 'none'" in h["content-security-policy"], "la politique de contenu est stricte")
    # Ce qu'un texte hostile essaierait, s'il passait toutes les portes : le navigateur refuse.
    r = g.evaluate("""async () => { const r = {}; const d = document.createElement('div');
      try { d.innerHTML = '<b>x</b>'; r.html = d.innerHTML; } catch (e) { r.html = e.name; }
      const s = document.createElement('script'); try { s.textContent = 'window.__passe = 1'; document.body.append(s); } catch {}
      const b = document.createElement('button'); try { b.setAttribute('onclick', 'window.__passe = 2'); document.body.append(b); b.click(); } catch {}
      r.passe = window.__passe ?? null; r.ailleurs = await fetch('https://example.com/').then(() => 'lu', (e) => e.name); return r; }""")
    dire(r["passe"] is None and r["ailleurs"] == "TypeError", "un script glissé ne part pas, et rien ne sort vers un autre site", str(r))
    dire(r["html"] == "TypeError" or not CHROMIUM, "une chaîne posée comme du HTML est refusée", str(r)); c.close()
    # Dans le cadre d'une autre page : rien ne s'affiche.
    c, g = ouvrir(nav); g.goto(BASE + "/etat.json"); g.evaluate("(u) => { const f = document.createElement('iframe'); f.src = u; document.body.append(f); }", BASE + "/fr/france"); g.wait_for_timeout(1500)
    dire(all("presse" not in (f.evaluate("document.body?.innerText ?? ''") if f.url.startswith("http") else "") for f in g.frames[1:]), "la page refuse de s'ouvrir dans une autre"); c.close()


PARTIES = {"telephone": lambda n: chaque_page(n, 320), "ordinateur": lambda n: chaque_page(n, 1440), "visiteur": visiteur, "parcours": parcours, "recherche": recherche, "silence": silence, "hors-ligne": hors_ligne, "protections": protections}
with sync_playwright() as p:
    moteur = p.chromium if CHROMIUM else getattr(p, NOM)
    nav = moteur.launch(headless=True, **({"channel": NOM} if NOM in ("msedge", "chrome") else {}))
    PARTIES[PARTIE](nav)
    nav.close()

print(f"{len(ratés)} raté(s)")
sys.exit(1 if ratés else 0)
