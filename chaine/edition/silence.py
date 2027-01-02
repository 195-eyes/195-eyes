"""Le silence électoral en France : aucun titre sur le vote avant la fermeture du dernier bureau, dans aucune langue.

La loi interdit d'annoncer un résultat avant dimanche 20 heures, et de publier un sondage dès samedi zéro heure (docs/juridique.md, 9).
Le site se tait un peu plus : du vendredi midi, car le samedi commence plus tôt dans le Pacifique, au dimanche 20 h 05, heure de Paris.
Les votes locaux comptent comme les votes nationaux.
Dans le doute, on se tait : une langue que ce fichier ne connaît pas se tait pour tout ce qui parle de la France.

- Un titre « vise » le vote s'il nomme la France, ou vient d'un média français, et porte un mot du vote ou un pourcentage ; ou s'il nomme un candidat.
- Il porte alors ses heures de silence, et la page le cache seule, même gardée hors ligne.
- Une édition se tait dès que le silence peut commencer avant la suivante : elle ne montre ni ne compte aucun de ces articles.
- Si, un dimanche sans vote annoncé, ces titres montent d'un coup, le silence s'applique jusqu'à la même heure.
"""
import datetime
import functools
import json
import pathlib
import re
import statistics

RACINE = pathlib.Path(__file__).resolve().parents[2]
FICHIER = RACINE / "referentiel/elections-france.json"
FRANCE = frozenset("FR GP MQ GF RE YT NC PF PM WF BL MF".split())
MARGE = datetime.timedelta(hours=9)  # la mise à jour suivante peut tarder : on se tait trois mises à jour avant
AVANCE, APRES = datetime.timedelta(hours=12), datetime.timedelta(minutes=5)  # en plus des heures de la loi
UTC, HEURE = datetime.UTC, "%Y-%m-%dT%H:%MZ"
MONTEE, PLANCHER = 3.0, 150

# Des débuts de mots : voter, élection, scrutin, bureau de vote, tour, sondage, candidat, président, résultat, victoire.
MOTS = {
    "fr": "vot élect elect scrutin urne tour sondage estimation candidat présiden presiden résultat resultat participation abstention victoire vainqueur dépouill isoloir",
    "en": "vot elect ballot poll runoff run-off round candidate presiden result turnout winner wins victory tally",
    "es": "vot elecc elect balot urna vuelta sondeo encuesta candidat presiden resultado participación gana victoria comicio escrutinio",
    "pt": "vot eleiç eleic eleit urna turno volta sondage pesquisa candidat presiden resultado abstenç vence vitória",
    "it": "vot elezion elett ballottag urn turno sondagg candidat presiden risultat affluenza vince vittoria exit",
    "ca": "vot elecc urn volta sondeig enquest candidat presiden resultat guany victòria", "gl": "vot elecc urna volta enquisa candidat presiden resultado gaña vitoria",
    "ro": "vot alege urn tur sondaj candidat președin presedin prezid rezultat prezenț câștig victori", "eu": "bozk hautes itzuli inkest hautaga presiden emaitz irab garai",
    "de": "wahl wähl stich stimm urne runde umfrage hochrechnung kandidat präsid ergebnis sieg gewinn beteiligung", "nl": "stem verkiez kies ronde peiling kandida presiden uitslag opkomst wint winst zege",
    "af": "stem verkies ronde peiling kandida presiden uitslag wen", "da": "valg stem vælg runde måling kandida præsiden resulta vind sejr", "no": "valg stem velg runde måling kandida presiden resulta vinn seier",
    "nb": "valg stem velg runde måling kandida presiden resulta vinn seier", "nn": "val røyst stem runde måling kandida presiden resulta vinn siger", "sv": "val röst välj omgång mätning kandida presiden resulta vinn seger",
    "is": "kosn kjör atkv umferð könnun frambj forset úrslit sig", "fi": "vaal ään kierro mielipide galluppi ehdokk ehdoka president tulos tulok voit", "et": "valim häält hääle voor küsitl kandidaa presiden tulemus võit",
    "lv": "vēlēš balso kārt aptauj kandidāt preziden rezultāt uzvar", "lt": "rink bals tur apklaus kandidat preziden rezultat laim pergal", "pl": "wybor wybier głos gło tur sondaż kandyda prezyden wynik frekwenc wygr zwyci",
    "cs": "volb voleb volí hlas kol průzkum kandidá preziden výsled účast vyhr vítěz", "sk": "voľb voleb volí hlas kol prieskum kandidá preziden výsled účasť vyhr víťaz",
    "hu": "választ szavaz forduló felmérés jelölt elnök eredmény részvétel győz nyer", "sl": "vol glas krog anket kandida predsedni rezultat udeležb zmag", "hr": "izbor glas krug anket kandida predsjedni rezultat odaziv pobj pobij",
    "bs": "izbor glas krug anket kandida predsjedni rezultat pobj pobij", "sr": "izbor glas krug anket kandida predsedni rezultat pobed избор глас круг анкет кандида председни резултат победи", "mk": "избор глас круг анкет кандида претседат резултат победи",
    "bg": "избор глас вот тур балотаж анкет допитван кандида президен резултат победи", "ru": "выбор голос тур опрос кандида президен результат явк побед избра", "uk": "вибор голос тур опитуван кандида президен результат явк перем обра", "be": "выбар галас тур апытан кандыда прэзідэн вынік перам",
    "el": "εκλογ ψήφ ψηφ γύρο γυρο δημοσκ κάλπ καλπ υποψήφ πρόεδρ προεδρ αποτέλεσμ νίκ νικ", "tr": "seçim oy sandık tur anket aday cumhurbaşkan sonuç kazan zafer", "az": "seçki səs tur sorğu namizəd prezident nəticə qalib",
    "kk": "сайлау дауыс тур кандидат үміткер президент нәтиже жең", "ky": "шайлоо добуш тур талапкер президент жыйынт жең", "uz": "saylov ovoz tur nomzod prezident natija g‘alaba g'alaba сайлов овоз номзод президент натижа", "tg": "интихоб овоз даври номзад президент натиҷа",
    "ka": "არჩევ ხმ ტურ კანდიდატ პრეზიდენტ შედეგ გამარჯვ", "hy": "ընտր քվե ձայն փուլ թեկնած նախագահ արդյունք հաղթ", "sq": "zgjedh vot raund sondazh kandidat presiden rezultat fito",
    "ar": "انتخاب الانتخاب تصويت التصويت اقتراع الاقتراع صناديق جولة الجولة استطلاع مرشح المرشح رئيس الرئيس رئاس الرئاس نتائج النتائج فوز يفوز ناخب الناخب", "fa": "انتخاب رای رأی دور نظرسنجی نامزد رئیس ریاست نتایج پیروز", "ur": "انتخاب ووٹ الیکشن مرحل امیدوار صدر صدارت نتائج جیت کامیاب", "ps": "ټاکن انتخاب رای ولسمشر کاندید پایل", "he": "בחיר הבחיר הצבע בקלפ קלפ סיבוב סקר מועמד המועמד נשיא הנשיא תוצא ניצח ניצחון",
    "hi": "चुनाव मतदान वोट मत दौर चरण सर्वे उम्मीदवार राष्ट्रपति नतीज परिणाम जीत", "mr": "निवडणू मतदान मत फेरी उमेदवार राष्ट्र निकाल विजय जिंक", "ne": "निर्वाचन चुनाव मतदान मत चरण उम्मेदवार राष्ट्रपति नतिजा परिणाम विजय जित", "bn": "নির্বাচন ভোট দফা জরিপ প্রার্থী প্রেসিডেন্ট রাষ্ট্রপতি ফল জয়", "gu": "ચૂંટણી મત વોટ તબક્ક ઉમેદવાર રાષ્ટ્રપતિ પરિણામ જીત", "pa": "ਚੋਣ ਵੋਟ ਗੇੜ ਉਮੀਦਵਾਰ ਰਾਸ਼ਟਰਪਤੀ ਨਤੀਜ ਜਿੱਤ",
    "ta": "தேர்தல் வாக்கு வாக்க சுற்று வேட்பாள ஜனாதிபதி அதிபர் முடிவு வெற்றி", "te": "ఎన్నిక ఓట పోలింగ్ రౌండ్ అభ్యర్థి అధ్యక్ష ఫలిత విజయ గెలు", "ml": "തിരഞ്ഞെടുപ്പ് തെരഞ്ഞെടുപ്പ് വോട്ട് റൗണ്ട് സ്ഥാനാർ പ്രസിഡ ഫല വിജയ ജയ", "kn": "ಚುನಾವಣ ಮತ ಸುತ್ತ ಅಭ್ಯರ್ಥಿ ಅಧ್ಯಕ್ಷ ಫಲಿತಾಂಶ ಗೆಲು ಜಯ", "si": "ඡන්ද මැතිවරණ වටය අපේක්ෂක ජනාධිපති ප්‍රතිඵල ජය",
    "vi": "bầu bỏ phiếu phiếu vòng thăm ứng tổng thống kết quả thắng", "id": "pemilu pilpres pemilih memilih suara putaran survei kandidat calon capres presiden hasil menang", "ms": "pilihan undi pengundi pusingan calon presiden keputusan menang", "tl": "halalan eleksyon boto botante kandidato pangulo presidente resulta panalo", "sw": "uchaguzi kura duru mgombea wagombea rais matokeo ushindi mshindi", "am": "ምርጫ ድምፅ ድምጽ ዙር እጩ ዕጩ ፕሬዝዳንት ፕሬዚዳንት ውጤት አሸነ",
    "mn": "сонгууль санал шат нэр дэвш ерөнхийлөгч дүн ял", "ko": "대선 선거 투표 결선 득표 개표 출구조사 여론조사 후보 대통령 당선 승리",
    "zh": "选 選 投票 票 民调 民調 候选 候選 总统 總統 结果 結果 胜 勝", "ja": "選 投票 票 世論調査 候補 大統領 結果 勝", "th": "เลือกตั้ง ลงคะแนน คะแนน โพล ผู้สมัคร ประธานาธิบดี ผล ชนะ", "km": "បោះឆ្នោត ឆ្នោត បេក្ខជន ប្រធានាធិបតី លទ្ធផល ឈ្នះ", "lo": "ເລືອກຕັ້ງ ລົງຄະແນນ ຜູ້ສະໝັກ ປະທານາທິບໍດີ ຜົນ ຊະນະ", "my": "ရွေးကောက်ပွဲ မဲ ကိုယ်စားလှယ် သမ္မတ ရလဒ် အနိုင်",
}
COLLEES = frozenset("zh ja th km lo my ko ml ta te kn si".split())  # pas d'espace entre les mots, ou des mots qui se collent
POURCENT = re.compile(r"\d\s?[%％٪]|[%٪]\s?\d")


@functools.lru_cache(None)
def _motif(langue: str) -> re.Pattern | None:
    if langue not in MOTS:
        return None
    mots = "|".join(map(re.escape, sorted(MOTS[langue].split(), key=len, reverse=True)))
    return re.compile(mots if langue in COLLEES else rf"(?<!\w)(?:{mots})", re.IGNORECASE)


@functools.lru_cache(1)
def _fichier() -> dict:
    r = json.loads(FICHIER.read_text(encoding="utf-8"))
    # Les votes que le Journal officiel vient d'annoncer, relu chaque semaine (listes.py). Ce fichier n'est pas dans le dépôt.
    if (listes := FICHIER.with_name("listes.json")).exists():
        r["votes"] += json.loads(listes.read_text(encoding="utf-8"))["votes"]
    return r


@functools.lru_cache(1)
def _candidats() -> re.Pattern | None:
    noms = sorted({n for c in _fichier().get("candidats", []) for n in c["noms"]}, key=len, reverse=True)
    return re.compile("|".join(rf"(?<!\w){re.escape(n)}(?!\w)" if n.isascii() else re.escape(n) for n in noms), re.IGNORECASE) if noms else None


def vise(texte: str, langue: str, pays: set[str]) -> bool:
    """Ce texte parle-t-il d'un vote en France ? « pays » : les pays qu'il nomme, et celui de son média."""
    if (c := _candidats()) and c.search(texte):
        return True
    if not pays & FRANCE:
        return False
    motif = _motif(langue)
    return motif is None or bool(motif.search(texte) or POURCENT.search(texte) or _motif("en").search(texte))


def paris(jour: datetime.date, heure: int) -> datetime.datetime:
    """Cette heure de Paris, en temps universel. L'heure d'été va du dernier dimanche de mars au dernier dimanche d'octobre."""
    def dernier(mois: int) -> datetime.date:
        d = datetime.date(jour.year, mois, 31)
        return d - datetime.timedelta(days=(d.weekday() + 1) % 7)
    ete = dernier(3) < jour < dernier(10) or (jour == dernier(3) and heure >= 3) or (jour == dernier(10) and heure < 3)
    return datetime.datetime(jour.year, jour.month, jour.day, heure, tzinfo=UTC) - datetime.timedelta(hours=2 if ete else 1)


@functools.lru_cache(1)
def heures() -> list[tuple[datetime.datetime, datetime.datetime]]:
    """Du vendredi midi au dimanche 20 h 05, pour chaque vote. Tant qu'une date n'est pas fixée, toutes celles que la loi permet comptent."""
    r = set()
    for v in _fichier()["votes"]:
        for a, b in [p for x in ([v] if v.get("silence") else v.get("possibles", ())) for p in x["silence"]]:
            a, b = (datetime.datetime.strptime(h, HEURE).replace(tzinfo=UTC) for h in (a, b))
            r.add((a - AVANCE, b + APRES))
    return sorted(r)


def paires(titre_h: str) -> list[list[str]]:
    """Les silences qu'un titre peut croiser pendant ses huit jours."""
    h = datetime.datetime.strptime(titre_h, HEURE).replace(tzinfo=UTC)
    return [[a.strftime(HEURE), b.strftime(HEURE)] for a, b in heures() if b > h - datetime.timedelta(days=1) and a < h + datetime.timedelta(days=9)]


def en_cours(heure: str, visent: int = 0, avant: list[int] = ()) -> list[str] | None:
    """Le silence qui touche une édition de cette heure, ou rien. « visent » : combien d'articles étrangers visent le vote ;
    « avant » : le même compte, les jours d'avant."""
    h = datetime.datetime.strptime(heure, HEURE).replace(tzinfo=UTC)
    for a, b in heures():
        if a - MARGE <= h < b:
            return [a.strftime(HEURE), b.strftime(HEURE)]
    # La sécurité : un vote que notre calendrier ignore. Le dimanche se compte à l'heure de Paris.
    fin = paris(h.date(), 20) + APRES
    if h.date().weekday() == 6 and h < fin and visent >= PLANCHER and len(avant) >= 7 and visent >= MONTEE * statistics.median(avant):
        return [paris(h.date(), 0).strftime(HEURE), fin.strftime(HEURE)]
    return None
