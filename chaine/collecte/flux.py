"""Lire les flux RSS des journaux, là où GDELT voit peu. Jamais la page d'un article.

    python chaine/collecte/flux.py chercher <dossier> [pays ...]    # cherche les flux et relève les permissions
    python chaine/collecte/flux.py lire <sortie.jsonl.gz>           # lit les flux de referentiel/flux.json

Chercher : robots.txt, puis la page d'accueil, la réserve TDMRep, les conditions du site, et le flux. Ce qui parle
de robots, de flux ou de reprise dans les conditions est gardé dans <dossier>, hors du dépôt, pour être lu en entier.
Un « peut-être » vaut « non » : des conditions vues mais pas lues, et le journal n'est pas inscrit.
"""
import concurrent.futures
import dataclasses
import datetime
import email.utils
import gzip
import html
import html.parser
import json
import pathlib
import re
import sys
import urllib.parse
import xml.etree.ElementTree as ET
from xml.parsers import expat

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import reseau  # noqa: E402
import robots  # noqa: E402
import titres  # noqa: E402
from registre import Media, Registre  # noqa: E402
from traduction import langue as langues  # noqa: E402

FICHIER = pathlib.Path(__file__).resolve().parents[2] / "referentiel/flux.json"
SANTE = FICHIER.with_name("flux-sante.json")  # posé par la machine, jamais dans le dépôt
PAGE, FLUX = 4 * 1024 * 1024, 6 * 1024 * 1024
AGE = datetime.timedelta(hours=48)
AVANCE = datetime.timedelta(minutes=10)  # une horloge un peu en avance ; au-delà, l'heure est fausse
ENSEMBLE = 24
PROFOND, ELEMENTS, ARTICLES = 50, 200_000, 500  # au-delà, ce n'est pas le flux d'un journal
PAGES = 8  # pages de conditions lues par site ; au-delà, on ne sait pas tout, donc on n'inscrit pas
TEXTE = 80_000  # signes gardés d'une page de conditions
LIENS = 6000  # au-delà, ce n'est pas la page d'accueil d'un journal
TYPES = ("application/rss+xml", "application/atom+xml", "application/rdf+xml")
# Les intitulés exacts des pages de conditions. Un lien qui dit autre chose n'est jamais ouvert : ce pourrait être un article.
CONDITIONS = frozenset(titres._cle(x) for x in """
terms|terms of use|terms of service|terms and conditions|terms & conditions|terms conditions|terms and conditions of use|conditions of use|terms of use and privacy policy|terms use|website terms|website terms of use|website terms and conditions
|site terms|user agreement|legal|legal notice|legal notices|legal information|legal terms|legal disclaimer|copyright|copyright policy|copyright notice|copyright information|disclaimer|disclaimers|t&c|t&cs|tos|terms privacy|terms and privacy|use policy|terms condition
|rss|rss feeds|rss feed|rss terms|syndication|republish|republishing guidelines|reprints and permissions
|conditions d'utilisation|conditions générales|conditions générales d'utilisation|conditions générales d'utilisation et de vente|cgu|cgu cgv|cgv cgu|mentions légales|mention légale|informations légales|mentions légales et cgu|flux rss
|aviso legal|términos y condiciones|términos y condiciones de uso|términos de uso|términos de servicio|términos|términos legales|condiciones de uso|condiciones generales|condiciones|nota legal|aviso legal y condiciones de uso|política de uso
|termos de uso|termos e condições|termos e condições de uso|termos|termos de serviço|condições de uso|condições gerais|condições de utilização|termos de utilização
|agb|impressum|nutzungsbedingungen|rechtliche hinweise|rechtliches|note legali|termini e condizioni|termini di utilizzo|termini d'uso|condizioni d'uso|condizioni generali|condizioni di utilizzo
|algemene voorwaarden|gebruiksvoorwaarden|voorwaarden|colofon|vilkår|brugervilkår|brugerbetingelser|handelsbetingelser|brukervilkår|vilkår for bruk|villkor|användarvillkor|allmänna villkor|käyttöehdot|skilmálar|notendaskilmálar|treytir
|regulamin|regulamin serwisu|podmínky užití|podmínky užívání|obchodní podmínky|podmienky používania|pogoji uporabe|splošni pogoji|uvjeti korištenja|uvjeti korišćenja|opći uvjeti|uslovi korišćenja|uslovi korištenja|uslovi|pravila korišćenja|impresum|pravne informacije
|услови коришћења|услови за користење|импресум|termeni și condiții|termeni şi condiţii|termeni de utilizare|condiții de utilizare|felhasználási feltételek|impresszum|jogi nyilatkozat|jogi információk|ászf|kushtet e përdorimit|termat dhe kushtet|kushtet
|naudojimo sąlygos|naudojimosi taisyklės|taisyklės|lietošanas noteikumi|noteikumi|kasutustingimused|kasutajatingimused
|правила использования|правила использования материалов|условия использования|условия использования материалов|использование материалов|пользовательское соглашение|правовая информация|авторские права|правила сайта|правила користування|умови використання|умови користування|правила використання матеріалів|угода користувача|общи условия|условия за ползване
|пайдалану ережелері|материалдарды пайдалану ережелері|сайтты пайдалануу эрежелери|үйлчилгээний нөхцөл|kullanım koşulları|kullanım şartları|künye|istifadə qaydaları|istifadə şərtləri|foydalanish shartlari|foydalanish qoidalari
|όροι χρήσης|όροι και προϋποθέσεις|წესები და პირობები|მოხმარების პირობები|საავტორო უფლებები|օգտագործման պայմաններ
|شروط الاستخدام|الشروط والأحكام|الشروط والاحكام|شروط الخدمة|شروط وأحكام|اتفاقية الاستخدام|سياسة الاستخدام|حقوق النشر|إخلاء المسؤولية|اخلاء مسؤولية|شرایط استفاده|قوانین و مقررات|قوانین|شرایط و قوانین|תנאי שימוש|תקנון
|syarat dan ketentuan|syarat & ketentuan|ketentuan layanan|ketentuan penggunaan|pedoman media siber|disclaimer pedoman media siber|terma dan syarat|terma penggunaan|vigezo na masharti|điều khoản sử dụng|điều khoản|ข้อกำหนดและเงื่อนไข|เงื่อนไขการใช้งาน|ข้อตกลงการใช้งาน|លក្ខខណ្ឌ​ប្រើប្រាស់
|الأحكام والشروط|شروط البيع والاستخدام|avís legal|terms and condition|condition d'utilisation|condiciones del servicio|términos de uso y privacidad|términos y políticas|저작권규약|splošnimi pogoji|օգտագործման կարգ|հրապարակման կանոններ|правила|amategeko agenga imikoreshereze
|版权声明|版權聲明|法律声明|法律聲明|使用条款|使用條款|服务条款|服務條款|免责声明|免責聲明|利用規約|著作権|著作権について|이용약관|저작권|저작권 정책|नियम और शर्तें|शर्तें|শর্তাবলী|ব্যবহারের শর্তাবলি|নিয়ম ও শর্তাবলী
""".replace("\n", "").split("|") if x.strip())
SUJETS = re.compile(
    r"prohibit|forbidd|not permitted|not allowed|may not|must not|copying|interdit|prohib|proib|vietat|verboten|nicht gestattet|untersag|zabron|zakaz|zabran|забран|запрещ|заборон|ممنوع|يمنع|يحظر|禁止|不得|严禁|嚴禁|금지|ห้าม|dilarang|yasak|cấm|אסור|निषिद्ध|নিষিদ্ধ|απαγορε|tilos|interzis|draudžia|aizlieg|keelatud|kielletty|förbjud|forbudt"
    r"|复制|複製|копирован|kopier|nachdruck|\bIA\b|\bAI\b|\bKI\b|data.?min|text and data|fouille|scrap|crawl|spider|robot|\bbots?\b|automat|\brss\b|syndicat|aggregat|agr[ée]gat|artificial intel|intelligence artif|inteligencia artif|inteligência artif"
    r"|künstliche intel|machine learning|headline|\btitres\b|titular|manchete|framing|deep.?link|hyperlink|minería|mineração|робот|автоматич|искусственн|агрегат|خلاصات|آلي|الذكاء|روبوت|机器人|爬虫|抓取|人工智能|クローラ|로봇|크롤"
    # L'usage permis, la copie et l'accord préalable, dans les langues de la presse que nous lisons.
    r"|personal,? (and |or )?(non|use)|non.?commercial|private use|republish|reproduc|(prior|written|express) (written )?(consent|permission|authori[sz]|approval)|without (our )?permission"
    r"|usage (strictement )?(personnel|privé)|non commercial|autoris[ée]|accord (préalable|écrit)|uso (personal|privado|pessoal|personale)|no comercial|não comercial|autori[zs]|permiso|consentimiento por escrito|riprodu"
    r"|genehmig|zustimmung|privaten gebrauch|vervielfält|toestemming|persoonlijk gebruik|verveelvoud|overgenomen|tillatelse|tilladelse|tillstånd|samtykke|personlig bru|leyfi|samþykki|endurbirt|kirjalli|henkilökohtai"
    r"|zgod[ayę]|użytek|przedruk|souhlas|súhlas|dovoljenj|dozvol|odobrenj|suglasnost|saglasnost|prenos|preuzim|дозвол|сагласност|согласност|преузим|презем|разреш|съгласи|согласи|перепеч|гиперссыл|цитир|передрук"
    r"|acordul (scris|prealabil)|permisiun|preluare|engedély|hozzájárul|idéz|\blej[eëu]|sutikim|leidim|atļauj|piekrišan|pārpublic|nõusolek|\bloata?\b|άδεια|συγκατάθεση|αναδημοσ|\bizin|\bizni|alıntı|icazə|ruxsat|рұқсат|сілтеме|уруксат|шилтеме"
    r"|إذن|موافقة|تصريح|إعادة نشر|إعادة النشر|اقتباس|اجازه|مجوز|ذکر منبع|بازنشر|רשות|שימוש אישי|tanpa izin|mengutip|kebenaran bertulis|xin phép|bằng văn bản|ghi rõ nguồn|อนุญาต|คัดลอก|授权|授權|许可|許可|转载|轉載|許諾|無断|転載|무단|전재|अनुमति|অনুমতি|ნებართვ|თანხმობ|թույլտվ|հղում", re.I)

# Un lien court du bas de page qui parle de conditions sans dire l'intitulé exact : « Our terms of use », « Bases y Condiciones », « Reuse & Permission ».
# Nous ne l'ouvrons pas, car ce pourrait être un article ; et nous n'inscrivons pas ce journal avant qu'une personne ait regardé.
PEUT_ETRE = re.compile(
    r"\b(terms?( of|\s*(&|and|,)|$)|conditions? (of|d['’eu]|g[ée]n)|t ?& ?cs?\b|user agreement|re-?use|permissions?|reprints?|republish|syndicat|disclaimer|legal notice|copyright polic|condiciones|t[ée]rminos|aviso legal|condiç|termos d|condizion|termini d|mentions l[ée]gales"
    r"|nutzungsbed|nutzungsrecht|voorwaarden|vilk[åa]r|villkor|käyttöehdot|skilmál|regulamin|podm[ií][ne]|pogoji|uvjeti|uslovi|termeni|condiții|felhasználási|kushtet|s[ąa]lygos|noteikumi|tingimused|syarat|ketentuan|peraturan|terma\b|masharti|koşullar|şartlar|qaydalar|shartlari|qoidalari"
    r"|правила (использ|користув|використ|за|сайт|на)|услови[яе] (использ|за|кори)|умови (викор|корис)|использовани[ея] материал|соглашени|пайдалан|όροι|điều khoản)"
    r"|شروط|الشروط|شرایط|قوانین|תנאי|תקנון|ข้อกำหนด|เงื่อนไข|ข้อตกลง|条款|條款|声明|聲明|規約|이용약관|저작권|शर्तें|শর্তাবল|პირობები|պայմաններ", re.I)

# La page des flux n'est pas celle des conditions : on la lit si on peut, elle ne remplace rien.
PAGES_DE_FLUX = frozenset(titres._cle(x) for x in ("rss", "rss feeds", "rss feed", "flux rss"))
# Les conditions des outils du site, pas du journal : « protégé par … », « propulsé par … ».
OUTILS = re.compile(r"(^|\.)(google|gstatic|facebook|instagram|twitter|x|youtube|tiktok|telegram|whatsapp|linkedin|cloudflare|wordpress|automattic|disqus|hcaptcha|onesignal|apple|microsoft|adobe|creativecommons)\.(com|org|net|me)$")
# Une adresse datée est celle d'un article, quoi que dise son nom : « /2026/12/30/disclaimer ».
DATEE, ACCUEIL = robots.DATEE, robots.ACCUEIL
ADRESSE_DE_FLUX = re.compile(r"(rss|feeds?|atom|backend|syndication|index|all-?news)([-_]?(\d{1,3}|xml|rss|atom|feeds?|all|news|latest|main|full|home|new))?|[\w-]{1,24}\.(xml|rss|rdf|atom)|(rss|feeds?)[\w-]{0,8}\.(php|aspx?|html?)", re.I)
# Ces noms d'encodage sont des outils de programmeur, pas des écritures.
FAUX_ENCODAGES = re.compile(r"idna|punycode|undefined|escape|utf[-_]?7|mbcs|oem|palmos", re.I)
# Les heures locales écrites en lettres. « IST », « BST » ou « AST » ont plusieurs sens : la date ne vaut rien.
FUSEAUX = {n: d for d, ns in {"+0000": "WET", "+0100": "CET WEST WAT", "+0200": "CEST EET SAST CAT", "+0300": "MSK EEST EAT TRT", "+0330": "IRST", "+0400": "GST GET AZT", "+0500": "PKT UZT", "+0545": "NPT",
           "+0630": "MMT", "+0700": "ICT WIB", "+0800": "HKT SGT PHT MYT WITA AWST", "+0900": "JST KST WIT", "+1000": "AEST", "+1100": "AEDT", "+1200": "NZST", "+1300": "NZDT",
           "-0300": "BRT ART UYT", "-0400": "VET BOT", "-0500": "COT PET"}.items() for n in ns.split()}
# « CST » est l'heure de Chicago ou celle de Pékin, « AST » celle de Porto Rico ou de Riyad, « PST » celle de Los Angeles ou de Manille : seul le pays du journal le dit.
AMERIQUE = {"AST": "-0400", "ADT": "-0300", "EST": "-0500", "EDT": "-0400", "CST": "-0600", "CDT": "-0500", "MST": "-0700", "MDT": "-0600", "PST": "-0800", "PDT": "-0700"}
AMERICAINS = frozenset("US CA MX BM GL PM AG AI AW BB BL BQ BS CU CW DM DO GD GP HT JM KN KY LC MF MQ MS PR SX TC TT VC VG VI BZ CR GT HN NI PA SV".split())


class _Page(html.parser.HTMLParser):
    """Ce que la page d'accueil déclare : ses flux, sa réserve de fouille, le lien vers ses conditions."""

    def __init__(self):
        super().__init__()
        self.flux: list[str] = []
        self.liens: list[tuple[str, str]] = []
        self.reserve = False
        self.textes: list[str] = []
        self._muet, self._lien, self._dit = 0, None, ""

    def handle_starttag(self, tag, attrs):
        a = {k: v or "" for k, v in attrs}
        if tag in ("script", "style", "noscript", "template"):
            self._muet += 1
        elif tag == "link" and "alternate" in a.get("rel", "").lower().split() and a.get("type", "").lower().strip() in TYPES and a.get("href"):
            self.flux.append(a["href"].strip())
        elif tag == "meta" and _reserve({a.get("name", "").lower().replace("robots", "x-robots-tag"): a.get("content", "")}):
            self.reserve = True
        elif tag == "a" and a.get("href"):
            if len(self.liens) >= LIENS:
                raise reseau.Refus("trop de liens")
            self.liens.append((a["href"].strip(), ""))
            self._lien, self._dit = len(self.liens) - 1, a.get("aria-label") or a.get("title", "")
        elif self._lien is not None:
            self._dit = self._dit or a.get("alt") or a.get("aria-label") or a.get("title", "")

    def handle_startendtag(self, tag, attrs):
        if tag not in ("script", "style", "noscript", "template"):
            self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript", "template"):
            self._muet = max(0, self._muet - 1)
        elif tag == "a" and self._lien is not None:
            url, t = self.liens[self._lien]
            self.liens[self._lien] = (url, " ".join((t if any(map(str.isalpha, t)) else self._dit or t).split())[:200])  # un lien sans texte, ou réduit à un signe : ce qu'il dit à ceux qui ne voient pas
            self._lien = None

    def handle_data(self, data):
        if self._muet:
            return
        if self._lien is not None:
            url, t = self.liens[self._lien]
            self.liens[self._lien] = (url, (t + " " + data)[:200])
        if data.strip():
            self.textes.append(data.strip())


def _reserve(tetes: dict) -> bool:
    """La réserve de fouille du W3C, ou « noai » : ce site ne veut pas être lu par une machine comme la nôtre."""
    return any(x.strip() != "0" for x in tetes.get("tdm-reservation", "0").split(",")) or bool(re.search(r"\bnoai\b", tetes.get("x-robots-tag", ""), re.I))


def _decoder(contenu: bytes, encodage: str) -> str:
    """Le texte, quoi que le site annonce. Beaucoup disent « ISO-8859-1 » et écrivent en Windows-1252, comme les navigateurs le savent."""
    n = "cp1252" if re.fullmatch(r"(iso[-_]?8859[-_]1|latin[-_]?1|(us-)?ascii)", encodage, re.I) else "utf-8" if FAUX_ENCODAGES.search(encodage) else encodage
    try:
        t = contenu.decode(n, "replace")
    except (LookupError, ValueError):
        t = contenu.decode("utf-8", "replace")
    return t.encode("utf-8", "replace").decode("utf-8")


def _annonce(tetes: dict) -> str:
    m = re.search(r"charset=[\"']?([\w-]+)", tetes.get("content-type", ""), re.I)
    return m[1] if m else ""


def comprendre_page(contenu: bytes, tetes: dict) -> _Page:
    p, m = _Page(), re.search(rb"charset=[\"']?([\w-]+)", contenu[:2048], re.I)
    p.feed(_decoder(contenu, _annonce(tetes) or (m[1].decode() if m else "utf-8")))
    p.reserve = p.reserve or _reserve(tetes)
    return p


def _date(texte: str | None, pays: str = "") -> datetime.datetime | None:
    """L'heure de l'article, en temps universel. Sans fuseau, ou avec un fuseau douteux : rien, car nous montrons cette heure."""
    t = " ".join((texte or "").split())[:80]
    if m := re.search(r"\b(\d{1,2})(:\d\d(?::\d\d)?)\s*([ap])\.?m\b\.?", t, re.I):
        t = f"{t[:m.start()]}{int(m[1]) % 12 + 12 * (m[3] in 'pP'):02d}{m[2]}{t[m.end():]}"
    t = re.sub(r"\b(?:GMT|UTC|UT)\s*([+-])(\d{1,2})(?::?(\d\d))?$", lambda m: f"{m[1]}{m[2]:0>2}{m[3] or '00'}", t)
    t = re.sub(r"(:\d\d) ?([+-])(\d{1,2})$", lambda m: f"{m[1]} {m[2]}{m[3]:0>2}00", t)  # PHP écrit « -03 » pour São Paulo
    t = re.sub(r"(?<=\d) ?([+-]\d\d):?(\d\d)$", r" \1\2", t) if "," in t else t
    t = re.sub(r"\b[a-zA-Z]{3,4}$", lambda m: FUSEAUX.get(n := m[0].upper()) or (n if n not in AMERIQUE else AMERIQUE[n] if pays in AMERICAINS else "?"), t)
    if re.search(r":\d\d ?[+-]\d{1,2}(?![\d:])", t):
        return None  # « -03 » suivi d'autre chose : des heures pour le journal, des minutes pour le lecteur de dates
    for lire_date in (datetime.datetime.fromisoformat, email.utils.parsedate_to_datetime):
        try:
            d = lire_date(t)
            return d.astimezone(datetime.UTC) if d.tzinfo else None
        except (ValueError, TypeError, IndexError, OverflowError):
            continue
    return None


def _analyser(contenu: str) -> ET.Element:
    """L'arbre d'un XML venu d'un inconnu. Aucune déclaration (entité, attribut par défaut…), quel que soit l'alphabet ou la place où elle se cache ; ni trop profond, ni trop long."""
    p, b = expat.ParserCreate(namespace_separator="}"), ET.TreeBuilder()
    niveau = total = 0

    def piege(*_):
        raise reseau.Refus("flux piégé")

    def nom(n: str) -> str:
        return "{" + n if "}" in n else n

    def ouvre(n: str, attributs: dict) -> None:
        nonlocal niveau, total
        niveau, total = niveau + 1, total + 1
        if niveau > PROFOND or total > ELEMENTS:
            piege()
        b.start(nom(n), {nom(k): v for k, v in attributs.items()})

    def ferme(n: str) -> None:
        nonlocal niveau
        niveau -= 1
        b.end(nom(n))

    def doctype(_nom, _systeme, _public, declare: int) -> None:
        if declare:
            piege()

    def saute(_nom, _parametre) -> None:
        raise _Casse  # « &minus; » dans un flux qui nomme une grammaire : le lecteur l'effacerait sans rien dire, et « -3 % » deviendrait « 3 % »

    p.StartDoctypeDeclHandler, p.EntityDeclHandler, p.AttlistDeclHandler, p.SkippedEntityHandler = doctype, piege, piege, saute
    p.StartElementHandler, p.EndElementHandler, p.CharacterDataHandler = ouvre, ferme, b.data
    p.buffer_text = True
    try:
        p.Parse(contenu, True)
        return b.close()
    except (expat.ExpatError, AssertionError, ValueError, LookupError) as e:
        raise _Casse from e


class _Casse(Exception):
    """Un XML mal écrit, mais pas forcément piégé."""


def _morceaux(texte: str) -> list[str]:
    """Le texte coupé autour de ses morceaux protégés : ils sont aux places impaires. Une seule lecture, même si le fichier est piégé."""
    r, place = [], 0
    while (debut := texte.find("<![CDATA[", place)) >= 0:
        if (fin := texte.find("]]>", debut)) < 0:
            raise reseau.Refus("flux illisible")
        r += [texte[place:debut], texte[debut:fin + 3]]
        place = fin + 3
    return [*r, texte[place:]]


def _arbre(contenu: bytes, tetes: dict) -> ET.Element:
    """Le flux en arbre. Beaucoup de journaux écrivent un XML un peu faux : une seule réparation, puis on renonce."""
    dit = re.search(rb"^\s*<\?xml[^>]{0,200}encoding=[\"']([\w-]+)", contenu[:300])
    if contenu[:2] in (b"\xff\xfe", b"\xfe\xff"):
        texte = _decoder(contenu, "utf-16")
    else:
        texte = _decoder(contenu.removeprefix(b"\xef\xbb\xbf"), dit[1].decode() if dit else _annonce(tetes) or "utf-8")
    texte = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]", "", texte).lstrip("\ufeff \t\r\n")
    texte = re.sub(r"^<\?xml[^>]*\?>", "", texte)
    try:
        return _analyser(texte)
    except _Casse:
        # « &nbsp; », « & » tout seul : corrigés, sauf dans les morceaux déjà protégés, où ils sont justes.
        morceaux = _morceaux(texte)
        morceaux[::2] = [re.sub(r"&(?!(?:amp|lt|gt|quot|apos|#\d+|#x[0-9a-fA-F]+);)(\w+;)?", lambda m: html.escape(html.unescape(m[0])) if m[1] else "&amp;", x) for x in morceaux[::2]]
    try:
        return _analyser("".join(morceaux))
    except _Casse as e:
        raise reseau.Refus("flux illisible") from e


def _nom(e: ET.Element) -> str:
    return e.tag.rsplit("}", 1)[-1].lower() if isinstance(e.tag, str) else ""


def comprendre_flux(contenu: bytes, tetes: dict | None = None) -> tuple[str, list[dict]]:
    """La langue annoncée et les articles : titre, adresse, résumé, date. RSS, RDF ou Atom."""
    racine = _arbre(contenu, tetes or {})
    if _nom(racine) not in ("rss", "rdf", "feed"):
        raise reseau.Refus("ce n'est pas un flux")
    langue, articles = racine.get("{http://www.w3.org/XML/1998/namespace}lang", ""), []
    # Un article est posé dans la racine (Atom, RDF) ou dans son canal (RSS), jamais dans un autre article.
    suite = [*racine, *(f for e in racine if _nom(e) == "channel" for f in e)]
    for e in suite:
        if _nom(e) == "language" and not langue:
            langue = (e.text or "").strip()[:20]
        if _nom(e) not in ("item", "entry") or len(articles) >= ARTICLES:
            continue
        x: dict[str, str] = {}
        for f in e:
            n = _nom(f)
            cle = {"title": "titre", "link": "u", "description": "resume", "summary": "resume", "pubdate": "t", "published": "t", "date": "t", "updated": "maj"}.get(n)
            if not cle or cle in x or "yahoo.com/mrss" in f.tag:
                continue
            t = "".join(f.itertext()).strip()
            if n == "link":
                t = t or (f.get("href", "") if f.get("rel", "alternate") == "alternate" else "")
            if t:
                x[cle] = t
        articles.append(x)
    return titres.langue(langue.replace("_", "-").split("-")[0]), articles


def articles_du_flux(contenu: bytes, m: Media, adresse_flux: str, maintenant: datetime.datetime, tetes: dict | None = None) -> list[dict]:
    """La même forme qu'un article de GDELT. Sans date sûre, sans langue sûre, trop vieux ou venu du futur : écarté."""
    annonce, bruts = comprendre_flux(contenu, tetes)
    hote = urllib.parse.urlsplit(adresse_flux).hostname
    r, dates = {}, [_date(x.get("t") or x.get("maj"), m.pays) for x in bruts]
    if any(d > maintenant + AVANCE for d in dates if d):
        raise reseau.Refus("horloge en avance")  # un seul article « du futur » suffit : les autres portent peut-être la même erreur, sans qu'on la voie
    for x, quand in zip(bruts, dates, strict=True):
        titre = titres.propre(x.get("titre"), 300)
        if not quand or not maintenant - AGE <= quand <= maintenant + AVANCE or len(titre) < 8 or "\ufffd" in x["titre"]:
            continue
        # Beaucoup de sites laissent « en-US » par défaut : chaque titre dit lui-même dans quelle langue il est.
        if not (langue := langues.du_titre(titre, annonce, m.langues)):
            continue
        u = _lier(adresse_flux, x.get("u", ""))
        if u.startswith("http://") and urllib.parse.urlsplit(u).hostname == hote:
            u = "https" + u[4:]  # le flux lui-même vient d'être lu en https à cette adresse
        if not x.get("u") or not u or _chemin(u) == "/" or not (u := titres.adresse(u, m.domaine)):
            continue
        r.setdefault(u, {"u": u, "site": m.domaine, "media": m.nom, "l": langue, "titre": titre, "resume": "" if "\ufffd" in x.get("resume", "") else titres.propre(x.get("resume"), 400),
                         "t": min(quand, maintenant).strftime("%Y-%m-%dT%H:%MZ")})
    return list(r.values())


def _lier(base: str, lien: str) -> str:
    """L'adresse entière d'un lien. Un lien mal écrit (« http://[… ») ne vaut rien, et n'arrête rien."""
    try:
        u = urllib.parse.urljoin(base, lien)
        return u if urllib.parse.urlsplit(u).hostname else ""
    except ValueError:
        return ""


def _chemin(url: str) -> str:
    p = urllib.parse.urlsplit(url)
    return (p.path or "/") + (f"?{p.query}" if p.query else "")


def permis(url: str, vus: dict) -> str:
    """Rien si le site permet de lire cette adresse ; sinon, la raison."""
    hote = urllib.parse.urlsplit(url).hostname or ""
    if hote not in vus:
        vus[hote] = robots.regles(hote)
    r = vus[hote]
    if not r.lu:
        return "robots.txt fermé ou muet"
    if not r.permet(_chemin(url)):
        return "robots.txt"
    if not r.usage:
        return "signal d'usage"
    return "réserve TDMRep" if robots.reserve_du_site(hote, _chemin(url)) else ""


def _renvoi(depart: str, arrivee: str, sorte: str, domaine: str) -> str:
    """Un site renvoie souvent une adresse inconnue vers un article au nom proche. Rien si la suite est bien la page demandée ; sinon, la raison."""
    a, b = (re.sub(r"/index\.\w+$", "", urllib.parse.unquote(_chemin(u))).rstrip("/").casefold() for u in (depart, arrivee))
    if sorte != "conditions" and not titres.adresse(arrivee, domaine):
        return "un autre site"
    if a == b:
        return ""
    chemin, _, question = b.partition("?")
    fin = chemin.rsplit("/", 1)[-1]
    if DATEE.search(chemin):
        return "un article"
    if sorte == "accueil" and ACCUEIL.fullmatch(chemin) or sorte == "conditions" and _conditions(arrivee, ""):
        return ""
    if sorte == "flux" and (ADRESSE_DE_FLUX.fullmatch(fin) or re.search(r"\b(feed|format|type|page)=(rss|atom|feed|backend|rdf)", question)):
        return ""
    return "une autre page"


def _lire(url: str, maximum: int, vus: dict, sorte: str, domaine: str, essais: int = 2) -> tuple[bytes, dict]:
    """Lire chez un journal : chaque renvoi repasse par ses permissions, et doit mener à la page demandée."""
    contenu, tetes = reseau.lire(url, maximum, delai=20, essais=essais, refuse=lambda u: _renvoi(url, u, sorte, domaine) or permis(u, vus))
    return reseau.ouvrir(contenu, tetes, maximum), tetes


def _conditions(url: str, texte: str) -> bool:
    """Ce lien mène-t-il aux conditions du site ? Son texte le dit exactement ; ou bien la fin de son adresse, si le texte ne dit pas une nouvelle."""
    chemin = urllib.parse.unquote(urllib.parse.urlsplit(url).path).rstrip("/")
    if DATEE.search(chemin):
        return False
    if titres._cle(texte) in CONDITIONS:
        return True
    fin = re.sub(r"\.(html?|php|aspx?|jsp)$", "", chemin.rsplit("/", 1)[-1])
    return titres._cle(fin) in CONDITIONS and chemin.count("/") <= 3 and len(texte.split()) <= 6


def _peut_etre(url: str, texte: str) -> bool:
    """Un lien du bas de page qui parle peut-être de conditions : « Conditions d'utilisation de l'agence Exemple », « Our terms of use »."""
    mots = texte.split()
    debuts = {titres._cle(" ".join(mots[:n])) for n in range(2, len(mots))}
    return len(mots) <= 10 and not DATEE.search(url) and urllib.parse.urlsplit(url).path.strip("/").count("/") <= 1 and bool(debuts & CONDITIONS or len(mots) <= 6 and PEUT_ETRE.search(texte))


def _douteux(page: _Page, base: str, domaine: str) -> str:
    """Le premier lien de conditions que nous ne savons pas lire : il ne mène nulle part, ou bien nous ne sommes pas sûrs que ce soit cela."""
    pied = len(page.liens) * 3 // 4
    for n, (u, t) in enumerate(page.liens):
        a = urllib.parse.urldefrag(_lier(base, u))[0]
        interne = not a.startswith("http") or bool(titres.adresse(a, domaine))
        perdu = not a.startswith("http") or ACCUEIL.fullmatch(urllib.parse.urlsplit(a).path.rstrip("/")) and not _conditions(a, "") or a.rstrip("/") == urllib.parse.urldefrag(base)[0].rstrip("/")
        cle = titres._cle(t)
        if interne and cle not in PAGES_DE_FLUX and (perdu and (cle in CONDITIONS or len(t.split()) <= 6 and PEUT_ETRE.search(t)) or not perdu and n >= pied and not _conditions(a, t) and _peut_etre(a, t)):
            return f"{' '.join(t.split())} → {u[:120]}"
    return ""


def _pages_de_conditions(page: _Page, base: str, domaine: str) -> dict[str, bool]:
    """Les pages de conditions vues sur l'accueil. Vrai : il faut l'avoir lue pour lire ce journal."""
    r: dict[str, bool] = {}
    for u, t in page.liens:
        a = urllib.parse.urldefrag(_lier(base, u))[0]
        a = "https" + a[4:] if a.startswith("http://") else a
        ici = bool(titres.adresse(a, domaine))
        if not a.startswith("https://") or _chemin(a) == "/" or OUTILS.search(urllib.parse.urlsplit(a).hostname or "") or not _conditions(a, t if ici else t or "?"):
            continue
        r[a] = r.get(a, False) or titres._cle(t) not in PAGES_DE_FLUX and titres._cle(urllib.parse.urlsplit(a).path.rstrip("/").rsplit("/", 1)[-1]) not in PAGES_DE_FLUX
    return r


def _phrases(texte: str) -> list[str]:
    """Les phrases des conditions qui parlent de robots, de flux ou de reprise : un guide de lecture, jamais la preuve qu'il n'y a rien d'autre."""
    r = []
    for p in re.split(r"(?<=[.!?。؟;])\s+", texte):
        fin = -1
        for m in SUJETS.finditer(p):  # une phrase sans fin (un menu, une licence) : on garde ce qui entoure chaque mot
            if m.start() >= fin:
                r.append(p[max(0, m.start() - 300) : (fin := m.end() + 400)].strip())
    return r


def _flux_xml(contenu: bytes) -> bool:
    return bool(re.search(rb"<(rss|feed|rdf:RDF)\b", contenu[:2000]))


def chercher(m: Media, connus: list[str], maintenant: datetime.datetime, vues: frozenset[str] = frozenset()) -> dict:
    """Tout ce qu'il faut savoir avant de lire un journal chaque jour. « vues » : les journaux dont une personne a déjà regardé le lien douteux."""
    r: dict = {"domaine": m.domaine, "pays": m.pays, "nom": m.nom, "verdict": "", "flux": None, "conditions": {}, "phrases": [], "pied": ""}
    vus: dict = {}
    accueil = f"https://{m.domaine}/"
    try:
        if raison := permis(accueil, vus):
            return r | {"verdict": raison}
        try:
            contenu, tetes = _lire(accueil, PAGE, vus, "accueil", m.domaine)
        except reseau.Refus:
            accueil = f"https://www.{m.domaine}/"
            if raison := permis(accueil, vus):
                return r | {"verdict": raison}
            contenu, tetes = _lire(accueil, PAGE, vus, "accueil", m.domaine)
        accueil = tetes.get(":adresse", accueil)
        page = comprendre_page(contenu, tetes)
        if page.reserve:
            return r | {"verdict": "réserve dans la page"}
        r["pied"] = " ".join(" ".join(page.textes).split())[-1500:]
        if m.domaine not in vues and (doute := _douteux(page, accueil, m.domaine)):
            return r | {"verdict": f"conditions à regarder : {doute}"}
        lues = 0
        for n, (a, requise) in enumerate(_pages_de_conditions(page, accueil, m.domaine).items()):
            try:
                if raison := permis(a, vus) or ("trop de pages" if n >= PAGES else ""):
                    raise reseau.Refus(raison)
                contenu, tetes = _lire(a, PAGE, vus, "conditions", m.domaine, 1)
                p = comprendre_page(contenu, tetes)
                texte = " ".join(" ".join(p.textes).split())
                if _flux_xml(contenu) or re.search(r"pdf|image|octet", tetes.get("content-type", "")) or len(texte) < 40:
                    raise reseau.Refus("page vide ou illisible")
            except reseau.Refus as e:
                if requise:
                    return r | {"verdict": f"conditions non lues : {a} ({e})"}
                continue
            if p.reserve:
                return r | {"verdict": "réserve dans les conditions"}
            lues += requise and "impressum" not in a.casefold()  # une page « RSS » ou « Impressum » ne dit pas que le site n'a pas d'autres conditions
            r["conditions"][a] = texte[:TEXTE] + (" […] TEXTE COUPÉ" if len(texte) > TEXTE else "")
            r["phrases"] += _phrases(texte)
        if m.domaine not in vues and not lues and (doute := PEUT_ETRE.search(r["pied"])):
            return r | {"verdict": f"conditions à regarder : « {doute[0]} » au pied de la page, sans page à lire"}
        essais = [_lier(accueil, u) for u in page.flux if not re.search(r"comment|/oembed|author|/tag/", u, re.I)][:3] + connus + [urllib.parse.urljoin(f"https://{urllib.parse.urlsplit(accueil).hostname}/", c) for c in ("/feed/", "/rss.xml")]
        for u in dict.fromkeys(e for e in essais if e and titres.adresse(e, m.domaine)):
            if permis(u, vus):
                continue
            try:
                contenu, tetes = _lire(u, FLUX, vus, "flux", m.domaine, 1)
                if _reserve(tetes):
                    return r | {"flux": None, "verdict": "réserve du flux"}
                n = len(articles_du_flux(contenu, m, u, maintenant, tetes))
            except reseau.Refus:
                continue
            if n > (r["flux"] or {"articles": 0})["articles"]:
                r["flux"] = {"u": u, "articles": n, "langue": comprendre_flux(contenu, tetes)[0]}
            if n >= 10:
                break
    except reseau.Refus as e:
        return r | {"verdict": f"site : {e}"}
    except Exception as e:  # noqa: BLE001 — une page imprévue n'arrête pas la recherche
        return r | {"flux": None, "verdict": f"imprévu : {type(e).__name__}"}
    return r | {"verdict": "à lire" if r["flux"] else "aucun flux vivant"}


def lire_un(x: dict, G: Registre, maintenant: datetime.datetime) -> tuple[str, list[dict]]:
    m = G.trouver(x["domaine"])
    if not m or not m.reconnu:
        return "plus au registre", []
    try:
        vus: dict = {}
        if raison := permis(x["flux"], vus):
            return raison, []
        contenu, tetes = _lire(x["flux"], FLUX, vus, "flux", m.domaine)
        if _reserve(tetes):
            return "réserve", []
        articles = articles_du_flux(contenu, dataclasses.replace(m, langues=G.langues(m)), x["flux"], maintenant, tetes)
        return "", [a | {"resume": ""} for a in articles] if x.get("titre_seul") else articles
    except reseau.Refus as e:
        return str(e), []
    except Exception as e:  # noqa: BLE001 — un flux qu'on n'avait pas prévu ne doit pas arrêter les autres
        return f"imprévu : {type(e).__name__}", []


def a_lire() -> list[dict]:
    """Les flux du registre, à la nouvelle adresse que le médecin des flux leur a trouvée (collecte/medecin.py)."""
    sante = json.loads(SANTE.read_text(encoding="utf-8")) if SANTE.exists() else {}
    return [x | {k: v for k, v in sante.get(x["domaine"], {}).items() if k == "flux"} for x in json.loads(FICHIER.read_text(encoding="utf-8"))["flux"]]


def principal() -> int:
    maintenant = datetime.datetime.now(datetime.UTC)
    G = Registre()
    with concurrent.futures.ThreadPoolExecutor(ENSEMBLE) as ex:
        if sys.argv[1] == "chercher":
            dossier, pays = pathlib.Path(sys.argv[2]), set(sys.argv[3:])
            dossier.mkdir(parents=True, exist_ok=True)
            sortie = dossier / "recherche.jsonl"
            faits = {json.loads(l)["domaine"] for l in sortie.open(encoding="utf-8")} if sortie.exists() else set()
            connus = json.loads((dossier / "flux-connus.json").read_text(encoding="utf-8")) if (dossier / "flux-connus.json").exists() else {}
            vues = frozenset(json.loads((dossier / "vues.json").read_text(encoding="utf-8"))) if (dossier / "vues.json").exists() else frozenset()
            aller = [m for m in G.medias.values() if m.reconnu and (not pays or m.pays in pays) and m.domaine not in faits and G.trouver(m.domaine)]
            with sortie.open("a", encoding="utf-8", errors="replace", newline="\n") as f:
                for r in concurrent.futures.as_completed([ex.submit(chercher, dataclasses.replace(m, langues=G.langues(m)), connus.get(m.domaine, []), maintenant, vues) for m in aller]):
                    f.write(json.dumps(r.result(), ensure_ascii=False) + "\n")
                    f.flush()
            print(f"{len(aller)} médias visités")
            return 0
        liste = a_lire()
        rendus = list(ex.map(lambda x: lire_un(x, G, maintenant), liste))
    cible = pathlib.Path(sys.argv[2])
    cible.parent.mkdir(parents=True, exist_ok=True)
    articles = [a for _, xs in rendus for a in xs]
    with gzip.open(cible.with_name(cible.name + ".partiel"), "wt", encoding="utf-8", newline="\n") as f:
        f.writelines(json.dumps(a, ensure_ascii=False, separators=(",", ":")) + "\n" for a in articles)
    cible.with_name(cible.name + ".partiel").replace(cible)
    muets = sum(bool(raison) for raison, _ in rendus)
    print(f"Flux : {len(liste) - muets} lus, {muets} fermés ou muets, {len(articles)} articles")
    return 0


if __name__ == "__main__":
    sys.exit(principal())
