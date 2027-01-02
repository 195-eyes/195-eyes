"""Le premier juge : il applique les dossiers des pays et leurs règles.

Il cherche dans le titre et le résumé les noms de chaque pays (referentiel/noms), ses noms sûrs, ses
métonymes et ses pièges (referentiel/pieges), et rend pour chaque pays un poids et ses indices.
Il ne décide jamais seul : un titre n'est montré que si le second juge est d'accord.
"""
import collections
import dataclasses
import functools
import json
import pathlib
import re
import sys
import unicodedata

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from titres import LANGUES  # noqa: E402

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from decoupe import Decoupe  # noqa: E402

REFERENTIEL = pathlib.Path(__file__).resolve().parents[2] / "referentiel"

# Écritures sans espace entre les mots : on y cherche des suites de caractères.
COLLEES = re.compile("[\u0e00-\u0eff\u1000-\u109f\u1780-\u17ff\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff]")
# Une lettre et les signes qui s'y accrochent : sans eux, « भारत » serait coupé en morceaux.
SIGNES = "\u0300-\u036f\u0483-\u0487\u0591-\u05bd\u05bf\u05c1\u05c2\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06dc\u07a6-\u07b0\u0900-\u0963\u0971-\u09e3\u09f0-\u0a65\u0a70-\u0ae5\u0af0-\u0b65\u0b70-\u0be5\u0bf0-\u0c65\u0c70-\u0ce5\u0cf0-\u0d65\u0d70-\u0de5\u0df0-\u0dff\u0f35-\u0fbc\u200d"
MOT = re.compile(rf"[^\W_](?:[^\W_]|[{SIGNES}])*", re.UNICODE)

# Ce que pèse un indice trouvé dans le titre.
POIDS = {"nom": 1.0, "sur": 0.9, "variante": 0.7, "habitant": 0.8, "adjectif": 0.8, "capitale": 0.8, "metonyme": 0.8,
         "region": 0.7, "ville": 0.7, "institution": 0.9, "dirigeant": 0.7}
# Une région seule (« Kerala ») suffit donc à poser la question, avec un doute : sur une vraie journée, 3 % de questions en plus, et 66 titres justes sur les 69 gardés.
# Quand le même mot sert à deux pays, il va à celui dont il est le nom : « Porto Rico » est aussi une région
# des États-Unis, « Luxembourg » une province belge.
RANG = {"nom": 0, "sur": 0, "capitale": 1, "metonyme": 1, "habitant": 1, "adjectif": 1, "institution": 2, "region": 3, "ville": 3, "dirigeant": 3, "variante": 4}
# Là où tous les mots d'un nom se déclinent, et pas seulement le dernier.
GENITIF = {"no", "da", "sv", "et"}
DECLINES = ("slave", "balte", "finnoise", "germanique", "islandaise", "grecque", "roumaine", "albanaise", "arm", "geor")
DANS_LE_RESUME = 0.4
SEUIL = 0.7
# Seuls, ces noms-là désignent souvent autre chose : une ville du même nom, une personne, un mot courant.
FRAGILES = {"ville", "region", "variante", "dirigeant"}
# Le mot nu désigne deux pays : il ne compte pleinement que si le reste du texte dit lequel.
PARTAGES = {
    ("CD", "CG"): "congo kongo конго конга κονγκο الكونغو كونغو کنگو کانگو קונגו कांगो काँगो কঙ্গো ਕਾਂਗੋ કોંગો காங்கோ కాంగో ಕಾಂಗೋ കോംഗോ කොංගෝ คองโก ຄອງໂກ កុងហ្គោ コンゴ 刚果 剛果 콩고 კონგო կոնգո ኮንጎ".split(),
    ("KP", "KR"): "korea corée corea coreia korea корея кореи κορέα كوريا کره کوریا קוריאה कोरिया কোরিয়া கொரியா కొరియా เกาหลี コリア kore koreja kórea koreya coreea corea korėja".split(),
}

# Terminaisons que ces langues ajoutent à un nom propre. Les autres langues n'en ont pas.
FINALES = {
    "slave": "і єю єм a u e i y o ě ů em om ě ę ą ie ii ij iej ou ów om ami ach ech mi ích ým ém ého ému а у е и ы о ой ом ем ю я ии ию ией ів ові ою ею ах ами ям".split(),
    "balte": "uje umi a o e i u ą ę į ų ai oje e je iui ui ā ē ī ū as is us am ai ās ēs os es om iem ām io iaus aus iai ių iu iam iuje iams".split(),
    "finnoise": "en ea eä essa essä esta estä een ella ellä elta eltä elle ena enä eksi n a ä n ssa ssä sta stä an än en in on un lla llä lta ltä lle ksi na nä s st le lt l ga ks ni ta".split(),
    "hongroise": "t ban ben ba be ból ből ra re ról ről nak nek val vel ért ig on en ön ot et öt i hoz hez höz tól től nál nél".split(),
    "turque": "ə də də dən tə tən yə nı ni ga ge ka ke ning dagi dağı те та де да тен тан ден дан нын нин нун нүн дын дин дун дүн тын тин тун түн ны ни ну нү ды ди ду дү ты ти ту тү га ге го ка ке ко дагы деги тагы теги дағы тағы дык дик ı i u ü a e da de ta te dan den tan ten ın in un ün nın nin nun nün ya ye yı yi yu yü lı li lu lü daki deki taki teki la le yla yle dır dir".split(),
    "coreenne": "은 는 이 가 을 를 의 에 에서 와 과 로 으로 도 만 부터 까지 측 산 인 군 계 발 행 서 간 과의 와의 에도 에게 정부 당국 대통령 총리 법원 국회".split(), "germanique": "s es n en er e isk iska iskt ske".split(), "islandaise": "s es i u a ar um inu inum isk iska iskt".split(), "grecque": "ς ν σ υ α ας ου ο η ης".split(),
    "albanaise": "ë e ës en ve a i ja në s së t të n ën in is it".split(), "roumaine": "l lui ul ului ei i a e le lor".split(),
    "bengale": "র ের এর কে তে ে য় য়ে য়ের দের ও ই ৰ ত লৈ ক ৰে".split(),
    "tamoule": "யில் வில் இல் ில் யின் வின் ின் க்கு வுக்கு யுக்கு ுக்கு யை வை ை ால் ுடன் வுடன் யுடன் ிலிருந்து விலிருந்து யிலிருந்து ும் வும் யும் ிலும் ிடம் விடம் து ு".split(),
    "telougou": "లో కు కి తో ను పై ని లోని నుంచి నుండి లోనూ పైన లు ే".split(),
    "malayalam": "ലെ യിൽ ിൽ യുടെ ന്റെ യെ ക്ക് ിലെ ിന് ിന്റെ ിനെ ും യും യിലെ യ്ക്ക് വിൽ വിന്റെ വിനെ വിലെ ിലും ിലേക്ക് യിലേക്ക് ുമായി യുമായി െ".split(),
    "kannada": "ದಲ್ಲಿ ಕ್ಕೆ ಯ ದ ನಲ್ಲಿ ನ ಗೆ ಿಗೆ ಿನ ಿನಲ್ಲಿ ಯಲ್ಲಿ ಯಿಂದ ದಿಂದ ನಿಂದ ವನ್ನು ವು ವ ಅನ್ನು ೆ".split(),
    "gujaratie": "માં ના ની નો ને થી ે નું નાં માંથી".split(),
    "marathe": "ात ाचा ाची ाचे ाच्या ाला ाने ातील मध्ये चा ची चे च्या ला ने त तील वर कडून सह शी हून ेच्या ेचा ेची ेचे ेने ेला ेत ेतील ेकडून ेवर ेशी ेसह ेमध्ये ी े".split(),
    "nepalaise": "ले को का की मा लाई बाट सँग सहित द्वारा विरुद्ध बीच माथि सम्म ली".split(),
    "cinghalaise": "ේ ට ෙන් ෙහි යේ යට යෙන් ව වේ වට වෙන් ය ද ෙ ෙත් ටත්".split(),
    "geor": "ს ში ზე დან თან ის ით მა ად".split(), "arm": "յի յում յից յին ի ում ից ը ն ին ով".split(), "basque": "k n a ko tik ra ren an".split(),
}
FAMILLES = {
    "slave": "pl cs sk sl hr sr bs mk bg uk ru be", "balte": "lt lv", "finnoise": "fi et", "hongroise": "hu", "turque": "tr az tk uz kk ky tt ug",
    "germanique": "de nl da sv no lb fy af", "islandaise": "is fo", "grecque": "el", "coreenne": "ko", "albanaise": "sq", "roumaine": "ro", "bengale": "bn as", "tamoule": "ta", "telougou": "te", "malayalam": "ml", "kannada": "kn", "gujaratie": "gu", "marathe": "mr", "nepalaise": "ne", "cinghalaise": "si", "geor": "ka", "arm": "hy", "basque": "eu",
}
# Les voyelles qui tombent quand une terminaison s'ajoute : « Nigeria » donne « Nigerii ».
# Dans les écritures indiennes, c'est le signe final : « ஈரான் » donne « ஈரானில் », « अमेरिका » donne « अमेरिकेत ».
VOYELLES = ("", "a", "e", "o", "i", "y", "а", "я", "о", "е", "ь", "ия", "ια", "α", "ja", "ia", "்", "്", "్", "್", "්", "ा", "ය", "ව")
# « Sudanas » donne « Sudano », « Китай » donne « Китая » : ici, c'est toute la terminaison qui tombe.
VOYELLES_DE = {**dict.fromkeys(("ru", "uk", "bg"), ("й",)), "lt": ("as", "is", "ys", "us"), "lv": ("s", "is", "as"), "el": ("ος", "ας", "ης")}
# Petits mots collés devant le nom.
DEVANT = {"ar": ("وبال", "ولل", "وال", "بال", "كال", "فال", "لل", "ال", "و", "ب", "ل", "ك", "ف"), "he": ("וה", "וב", "ול", "ומ", "שב", "שה", "ה", "ו", "ב", "ל", "מ", "ש", "כ"),
          "am": ("ስለ", "እንደ", "ወደ", "በ", "የ", "ለ", "ከ"), "fa": (), "ur": ()}
# Langues où un nom propre prend toujours une majuscule : « mali » en minuscules n'y est pas le Mali.
MAJUSCULES = set("en es pt de it fr tr nl vi sq da ro pl et id hr bg sv fi cs hu sk sl lt lv no el ru uk sr be mk bs ca gl eu cy ga mt is lb sw ha yo ig so af ms tl az uz hy eo fo kl sm to fj mi qu gn kk ky tt tg mn ba cv".split())


LETTRES = str.maketrans({"ٱ": "ا", "ى": "ي", "ة": "ه", "ی": "ي", "ک": "ك", "ൻ": "ന", "ർ": "ര", "ൽ": "ല", "ൾ": "ള", "ൺ": "ണ"})
HANGUL = re.compile("[\uac00-\ud7a3]")
IDEOGRAMMES = re.compile("[\u3400-\u4dbf\u4e00-\u9fff]+")
KATAKANA = re.compile("[\u30a1-\u30fa\u30fc]+")
JOUR = re.compile("[0-9〇一二三四五六七八九十今昨本明毎每近連连終终同翌当當即节節生平假休旧舊]")
# Le japonais ne se découpe pas aussi bien : « 会期中国会 » (en session, le Parlement), « 備蓄米政府 » (le riz de réserve, le gouvernement),
# « 孤独政府 » (la solitude, le gouvernement). Le signe d'avant dit qu'un autre mot est en cours.
APRES_CHINE = set("会内際民産道債境連宝立有家交公政旗")
MOT_EN_COURS = {"米": set("蓄新古玄白精産銘柄粳餅外主酒飯加赤洗入黒麦"), "独": set("孤単"), "仏": set("念大神成喉石"), "英": set("石育和俊紫"), "豪": set("文富強酒剣"), "比": set("対前日年月週"),
                "伊": set("紀"), "露": set("暴吐披雨"), "加": set("参追増付"), "印": set("刻押封調")}
# « 美军 », « 俄乌 », « 米軍 » se confondent aussi avec un prénom (« 王美军 ») ou un nom de lieu (« 久米 »).
NOMS_DEVANT = {"zh": set("王李张張刘劉陈陳杨楊赵趙黄黃周吴吳徐孙孫胡朱高林何郭马馬罗羅梁宋郑鄭谢謝唐冯馮于董程曹袁邓鄧许許傅沈曾彭吕呂苏蘇卢盧蒋蔣蔡贾賈丁魏薛叶葉余潘杜戴夏钟鍾汪田任姜范石姚谭譚廖邹鄒熊金陆陸郝孔崔康毛邱秦江史顾顧侯邵孟龙龍万萬段雷钱錢汤湯尹易常武乔喬贺賀赖賴龚龔文建"),
               "ja": set("久粂新玄白精古単独")}
# « Usa l'auto aziendale » : il se sert de la voiture de l'entreprise. « Usa, il presidente » : les États-Unis.
VERBES = {"it": re.compile(r"\W*Usa (?:l['’]|(?:il|la|lo|i|gli|le|un|una|uno|questo|questa|questi|queste|anche|sempre|troppo|troppa|solo)\b)")}
# « Usa documenti falsi » (il se sert de faux papiers) ou « Usa pronti a trattare » (les États-Unis) : la grammaire ne tranche pas, le doute reste.
DOUTEUX = {("it", "US"): re.compile(r"\W*Usa [a-zà-ù]")}
SIGLE_COLLE = re.compile("(?<![0-9\u3400-\u9fff])([美北日英佛獨露韓]|中(?!소))(?=[\uac00-\ud7a3])")
DATE = re.compile("[0-9〇一二三四五六七八九十][日月年時]$")
INDE = {"bn", "as", "ta", "te", "ml", "kn", "gu", "mr", "ne", "si"}
# Sans espace ni majuscule, un nom court se trouve aussi au milieu d'un autre mot : il ne suffit jamais à être sûr.
SANS_MOTS = {"th", "lo", "km", "my"}
# « Pays Ukraine », « Ukraine pays » : la presse n'écrit que « Ukraine ».
PAYS_ECRIT = ("ประเทศ", "ປະເທດ", "ប្រទេស", "နိုင်ငံ")
# Les sigles qui désignent un pays dans la presse. Ils ne comptent qu'écrits en capitales.
SIGLES = {
    "US": {"en": "US U.S USA", "id": "AS", "ko": "美 미", "fr": "USA", "de": "USA US", "es": "EEUU EE.UU EUA USA", "pt": "EUA USA", "it": "USA Usa", "nl": "VS USA", "ru": "США", "uk": "США", "bg": "САЩ", "tr": "ABD",
           "el": "ΗΠΑ", "pl": "USA", "cs": "USA", "sk": "USA", "sl": "ZDA", "hr": "SAD", "sr": "SAD САД", "bs": "SAD", "mk": "САД", "ro": "SUA", "hu": "USA", "sv": "USA", "no": "USA", "da": "USA",
           "fi": "USA", "et": "USA", "lv": "ASV", "lt": "JAV", "sq": "SHBA", "vi": "Mỹ", "az": "ABŞ", "be": "ЗША", "ca": "EUA", "is": "USA", "kk": "АҚШ", "ky": "АКШ", "mn": "АНУ"},
    "GB": {"ko": "英", "en": "UK U.K", "it": "UK", "nl": "VK"}, "AE": {"en": "UAE U.A.E", "fr": "EAU", "de": "VAE", "es": "EAU", "pt": "EAU", "it": "EAU", "ru": "ОАЭ", "uk": "ОАЕ", "tr": "BAE", "nl": "VAE", "pl": "ZEA", "ro": "EAU", "id": "UEA", "vi": "UAE", "ko": "UAE", "ja": "UAE"},
    "CD": {"en": "DRC DR.Congo", "fr": "RDC", "es": "RDC", "pt": "RDC", "it": "RDC", "nl": "DRC", "ru": "ДРК", "uk": "ДРК"}, "CN": {"ko": "中", "ru": "КНР", "uk": "КНР", "en": "PRC"}, "KP": {"ko": "北 北측", "ru": "КНДР", "uk": "КНДР", "en": "DPRK", "fr": "RPDC"},
    "RU": {"ru": "РФ", "uk": "РФ", "ko": "러"}, "NZ": {"en": "NZ"}, "BA": {"bs": "BiH", "hr": "BiH", "sr": "BiH БиХ", "sl": "BiH", "de": "BiH"}, "CZ": {"cs": "ČR"}, "ZA": {"de": "RSA", "ru": "ЮАР", "bg": "ЮАР", "uk": "ПАР", "pl": "RPA", "cs": "JAR", "sk": "JAR", "sl": "JAR", "hr": "JAR", "lt": "PAR", "lv": "DĀR", "et": "LAV"}, "CF": {"fr": "RCA", "ru": "ЦАР"}, "VG": {"en": "BVI"}, "VI": {"en": "USVI U.S.V.I"}, "PG": {"en": "PNG"}, "VC": {"en": "SVG"}, "FM": {"en": "FSM"}, "MP": {"en": "CNMI"},
    "DE": {"de": "BRD", "ko": "獨", "ru": "ФРГ", "uk": "ФРН"}, "JP": {"ko": "日"}, "KR": {"ko": "韓"}, "FR": {"ko": "佛"}, "AU": {"vi": "Úc"}, "BE": {"vi": "Bỉ"}, "GU": {"ko": "괌"}, "VN": {"vi": "VN"}, "IT": {"vi": "nước.Ý"}, "RO": {}, "SA": {"en": "KSA"},
}


def formule(t: str) -> str:
    """Le texte plié, mots séparés d'une espace : « Saint-Marc » et « saint marc » se valent."""
    p = plier(t)
    return p.replace(" ", "") if COLLEES.search(p) else " ".join(MOT.findall(p))


HU_ENGIN = re.compile(r"\w+-\w")  # « Orosz MiG-31-es », « Kínai Tesla-rivális » : pas une personne
TON_FINAL = re.compile("(o|u)(a|e|y)([\u0300\u0301\u0303\u0309\u0323])(?![a-z\u0300-\u036f])")


def _accents(t: str) -> str:
    """« Khánh Hoà » et « Khánh Hòa » : deux façons vietnamiennes d'écrire le même mot. On garde la seconde."""
    t = TON_FINAL.sub(r"\1\3\2", unicodedata.normalize("NFD", t.casefold()))
    return " ".join(MOT.findall(unicodedata.normalize("NFC", t)))


def plier(t: str) -> str:
    """Minuscules, sans accent latin ou grec, apostrophes, lettres arabes et finales malayalam ramenées à une seule forme."""
    t = t.replace("’", "'").replace("ʼ", "'").replace("ı", "i").replace("İ", "i")
    t = unicodedata.normalize("NFD", t.casefold())
    t = "".join(c for c in t if not ("\u0300" <= c <= "\u036f" or "\u064b" <= c <= "\u0655" or c == "\u0640" or "\u0591" <= c <= "\u05c7"))
    return unicodedata.normalize("NFC", t.translate(LETTRES))


# De la plus courte à la plus longue : le premier radical trouvé est le plus long.
FAMILLE = {l: f for f, ls in FAMILLES.items() for l in ls.split()}
FINALES_PAR_LANGUE = {l: tuple(sorted({plier(x) for x in FINALES[f]}, key=len)) for f, ls in FAMILLES.items() for l in ls.split()}

# Dans un nom de plusieurs mots, l'adjectif se décline aussi : « Южная Корея » donne « Южной Кореи ».
# D'abord ce qui tombe, puis ce qui le remplace.
ACCORDS = {
    "slave": ("ь ый ий ой ая яя ое ее ые ие ы и і я ыя ія ý í á é ie",
              "ый ий ой ей ая яя ое ее ые ие ого его ому ему ым им ую юю ых их ыми ими и і ї ої ій ій ої єю ої ов ев ів їв ам ям ах ях ями ай аў ога ог ью то та те ят ът ој "
              "ej ego emu iho imu eho ych ich ymi imi ih ima oj og oga omu ům em ov iju ijo iji ije ju jo ji je im och ah jem ze"),
    "balte": ("a os ės is ys oji asis ā as ās e ie ai", "uose ajos ų ių ose oje oms ėse ėms omis iomis osios ojoje ąją ajai ojo ajame ajā ajai ajam ajās ajos ajiem o u īm īs iem u am"),
    "finnoise": ("i a et", "assa asta alla is ist il ilt iga sse isse issa issä ista istä iin ille illä illa ilta iksi in ia iden ien issä ides id"),
    "germanique": ("e a", "s se i ar a u um"),
    "islandaise": ("e a", "s se i ar a u um"),
    "grecque": ("ες οι ος ο η α", "ων ες ους ου ο οι"),
    "roumaine": ("le ea a ă e ul", "lor ii ei i ului ul"),
    "geor": ("ი ა", ""), "arm": ("", ""),
    "albanaise": ("et a ja i", "eve ve ës isë inë"),
}
# Un seul exemple par langue suffit à le voir : « republika » donne « republice », « Irlanti » donne « Irlannin ».
COURTES = {plier(x) for x in "ы и і е у ой ою y i e ě u ę ą ou om o os ą ai ā as u".split()}
MUTATIONS = {"slave": {"k": "c", "g": "z", "h": "z", "ch": "s", "к": "ц", "г": "з", "х": "с"}, "finnoise": {"nt": "nn", "lt": "ll", "rt": "rr", "nk": "ng", "kk": "k", "pp": "p", "tt": "t", "iik": "iig"}}
# Le petit mot du milieu s'accorde aussi : « Mali i Zi » donne « Malit të Zi ».
ARTICLES = {"sq": {"e", "i", "te", "se"}}


def _tombe_et_vient(langue: str) -> tuple[tuple[str, ...], tuple[str, ...]]:
    tombe, vient = ACCORDS.get(FAMILLE[langue], ("", ""))
    return (tuple({"", *VOYELLES, *(plier(x) for x in (*VOYELLES_DE.get(langue, ()), *tombe.split()))}),
            tuple({"", *FINALES_PAR_LANGUE[langue], *(plier(x) for x in vient.split())}))


@functools.lru_cache(maxsize=200_000)
def _decline(langue: str, ecrit: str, mot: str) -> bool:
    """« Кореи » est-il « Корея », avec une autre terminaison ? Le même début ne suffit pas : « коридор » non."""
    if len(mot) < 4:
        return {ecrit, mot} <= ARTICLES.get(langue, set())
    tombe, vient = TERMINAISONS[langue]
    racines = {mot[: len(mot) - len(x)] for x in tombe if mot.endswith(x) and len(mot) - len(x) >= 3}
    for a, b in MUTATIONS.get(FAMILLE[langue], {}).items():
        racines |= {x[: len(x) - len(a)] + b for x in racines if x.endswith(a) and len(x) > 3}
    return any(ecrit.endswith(x) and ecrit[: len(ecrit) - len(x)] in racines for x in vient)


TERMINAISONS = {l: _tombe_et_vient(l) for l in FINALES_PAR_LANGUE}


@dataclasses.dataclass(slots=True)
class Indice:
    pays: str
    sorte: str
    forme: str
    debut: int
    fin: int
    resume: bool
    ecrit: str = ""  # le mot tel que le titre l'écrit, plié : « Франции » pour « Франция »


@dataclasses.dataclass(slots=True)
class Avis:
    pays: str
    poids: float
    indices: list[Indice]
    doutes: list[str]
    # Un seul mot, et il a d'autres porteurs : une ville, une région, une personne, ou un mot de la liste relue.
    fragile: bool = False

    @property
    def oui(self) -> bool:
        """Le pays peut être montré, si le second juge est d'accord."""
        return self.poids >= SEUIL

    @property
    def sur(self) -> bool:
        """Aucun piège connu ne ressemble à ce titre. Sinon, le second juge doit être plus certain."""
        return self.oui and not self.doutes and not self.fragile


class Texte:
    """Un titre et son résumé, prêts pour y chercher des mots entiers, déclinés ou non."""

    def __init__(self, titre: str, resume: str, langue: str = ""):
        self.langue = langue
        self.titre, self.brut_titre = f" {' '.join(MOT.findall(plier(titre)))} ", plier(titre).replace(" ", "")
        self.tout = self.titre + f"| {' '.join(MOT.findall(plier(resume)))} "
        self.brut = self.brut_titre + "|" + plier(resume).replace(" ", "")

    def titre_contient(self, mot: str) -> bool:
        return self._contient(mot, self.titre, self.brut_titre)

    def contient(self, mot: str) -> bool:
        return self._contient(mot, self.tout, self.brut)

    def ecrit(self, mot: str) -> bool:
        """Le mot tel quel, sans chercher ses formes déclinées."""
        return mot in self.brut if COLLEES.search(mot) else f" {mot} " in self.tout

    def _contient(self, mot: str, texte: str, brut: str) -> bool:
        if COLLEES.search(mot):
            return mot in brut
        if f" {mot} " in texte:
            return True
        # « Türkmenlerinden » est « Türkmen », « والتركمان » est « التركمان » : un piège se décline comme le reste.
        cherches = mot.split(" ")
        if len(cherches[0]) < 5 or self.langue not in TERMINAISONS and self.langue not in DEVANT:
            return False
        n = len(cherches)
        jetons = texte.split()
        return any(j[:2] == cherches[0][:2] or self.langue in DEVANT for j in jetons) and any(
            all(self.meme(e, c) for e, c in zip(jetons[i:i + n], cherches, strict=True)) for i in range(len(jetons) - n + 1))

    def meme(self, ecrit: str, mot: str) -> bool:
        if ecrit == mot:
            return True
        if self.langue in DEVANT:
            return len(ecrit) > len(mot) and any(ecrit == d + mot for d in DEVANT[self.langue])
        # « Pakistan » n'est pas « Pakistani » décliné : une terminaison n'enlève pas une lettre au mot.
        return self.langue in TERMINAISONS and 5 <= len(mot) <= len(ecrit) and _decline(self.langue, ecrit, mot)


def _dans(petit: str, grand: str) -> bool:
    """« accord de paris » contient « paris », mais « namibia » ne contient pas « na »."""
    return petit in grand if COLLEES.search(grand) else f" {petit} " in f" {grand} "


def noms_neufs(racine: pathlib.Path) -> dict[str, dict]:
    """Absent ou abîmé : les dossiers du dépôt suffisent."""
    try:
        return {c: {str(k): dict(v) for k, v in x.items()} for c, x in json.loads((racine / "noms-neufs.json").read_text(encoding="utf-8"))["noms"].items()}
    except (OSError, ValueError, LookupError, TypeError, AttributeError):
        return {}


class Juge:
    def __init__(self, racine: pathlib.Path = REFERENTIEL, homonymes: bool = True, neufs: dict[str, dict] | None = None):
        self.pays = [p["code"] for p in json.loads((racine / "pays.json").read_text(encoding="utf-8"))["pays"]]
        # mots[langue][forme pliée] = {(pays, sorte)} ; colles : la même chose pour les écritures sans espace.
        self.mots: dict[str, dict[str, set]] = collections.defaultdict(lambda: collections.defaultdict(set))
        self.colles: dict[str, dict[str, set]] = collections.defaultdict(lambda: collections.defaultdict(set))
        self.minuscules: set[tuple[str, str]] = set()
        self.accents: dict[str, set[str]] = {}  # en vietnamien, « Nhất » (premier) n'est pas « Nhật » (Japon)
        self.sigles: dict[str, dict[str, set]] = collections.defaultdict(lambda: collections.defaultdict(set))
        self.pieges: dict[str, list[dict]] = {}
        # « Man » est une ville de Côte d'Ivoire et « South » une région du Cameroun : dans la presse, presque jamais.
        f = racine / "mots-ordinaires.json"
        self.ordinaires = {(l, m) for l, ms in json.loads(f.read_text(encoding="utf-8")).items() for m in ms} if f.exists() else set()
        # Relue à la main : des mots courants, des prénoms, des homonymes (voir coherence.py). « mot@XX » ne vise que ce pays.
        f = racine / "mots-trompeurs.json"
        relus = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
        self.jamais, self.fragiles, self.vagues = ({(l, formule(m) + a + p) for l, ms in relus.get(k, {}).items() for x in ms for m, a, p in [x.partition("@")]} for k in ("jamais", "fragiles", "vagues"))
        self.avaleurs = {l: {formule(m) for m in ms} for l, ms in relus.get("avaleurs", {}).items()}
        # Fabriqués avec Wikidata : « golfe d'Oman », « Michael Jordan », « État du Niger » (voir homonymes.py).
        for l, ms in (json.loads(f.read_text(encoding="utf-8")) if homonymes and (f := racine / "homonymes.json").exists() else {}).items():
            self.avaleurs.setdefault(l, set()).update(ms.split("|"))
        self.abreges = {l: {formule(m) for m in ms} for l, ms in relus.get("abreges", {}).items()}
        self.souples = {l: {formule(m) for m in ms} for l, ms in relus.get("abreges_souples", {}).items()}
        self.sigles_colles = {l: self.abreges.get(l, set()) | self.souples.get(l, set()) for l in {*self.abreges, *self.souples}}
        # « 中美 », « 한미 » : un mot, deux pays, et les deux comptent.
        self.paires = {(l, formule(m)): tuple(p.split()) for l, ms in relus.get("paires", {}).items() for m, p in ms.items()}
        # Au début d'un titre, la majuscule ne dit rien : « Газа хватит » (il y aura assez de gaz).
        self.communs = {(l, formule(m)) for l, ms in relus.get("communs", {}).items() for m in ms}
        f = racine / "mots-minuscules.json"
        self.courants = {(l, m) for l, ms in json.loads(f.read_text(encoding="utf-8")).items() for m in ms.split()} if f.exists() else set()
        # Les formes déclinées déjà vues, dans la presse, à côté d'un autre indice du même pays (voir coherence.py).
        f = racine / "formes-vues.json"
        self.vues = {(l, m) for l, ms in json.loads(f.read_text(encoding="utf-8")).items() for m in ms.split("|")} if f.exists() else None
        if self.vues is not None:
            self.vues |= {(l, formule(m)) for l, ms in relus.get("formes_sures", {}).items() for m in ms}
        self.institutions = {c: {formule(x) for x in formes} for c, formes in relus.get("institutions_d_un_mot", {}).items()}
        f = racine / "adjectifs.json"
        adjectifs = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
        noms = {c: json.loads(f.read_text(encoding="utf-8")) for c in self.pays if (f := racine / "noms" / f"{c}.json").exists()}
        # Les dossiers que la machine a rafraîchis elle-même, chaque semaine et sous examen (chaine/dossiers.py).
        if neufs is None:
            neufs = noms_neufs(racine)
        for c, x in neufs.items():
            if c in noms:
                noms[c] |= json.loads(json.dumps(x))
        # Wikidata donne le nom officiel, CLDR le nom court que la presse écrit.
        f = racine / "noms-cldr.json"
        for c, langues in (json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}).items():
            for l, formes in langues.items():
                noms.setdefault(c, {}).setdefault("nom", {}).setdefault(l, []).extend(formes)
        # Relue à la main : les noms que la presse emploie et que ces listes n'ont pas (« Britain », « Bosnie », « 米軍 »).
        for c, langues in (json.loads(f.read_text(encoding="utf-8")) if (f := racine / "noms-presse.json").exists() else {}).items():
            for l, formes in langues.items():
                noms.setdefault(c, {}).setdefault("nom", {}).setdefault(l, []).extend(formes)
        for c in self.pays:
            if d := noms.get(c):
                d["institution"] = {l: [x for x in formes if self._dit_le_pays(x, l, d, adjectifs.get(c, {}), SIGLES.get(c, {}).get(l, "").split()) or formule(x) in self.institutions.get(c, ())] for l, formes in d.get("institution", {}).items()}
                for sorte in ("nom", "variante", "habitant", "capitale", "region", "ville", "institution", "dirigeant"):
                    for l, formes in d.get(sorte, {}).items():
                        for f in formes:
                            self._ajouter(c, sorte, l, f)
            d = json.loads((racine / "pieges" / f"{c}.json").read_text(encoding="utf-8"))
            for l, formes in adjectifs.get(c, {}).items():
                for f in formes:
                    self._ajouter(c, "adjectif", l, f)
            for x in d["surs"]:
                for l in x["langues"]:
                    self._ajouter(c, "sur", l, x["mot"])
            for x in d["metonymes"]:
                for l in x["langues"]:
                    self._ajouter(c, "metonyme", l, x["mot"])
            self.pieges[c] = [self._piege(x) for x in d["pieges"]]
            for l, formes in SIGLES.get(c, {}).items():
                for f in formes.split():
                    self.sigles[l][" ".join(MOT.findall(f))].add((c, "nom"))
        for (l, m), ensemble in self.paires.items():
            self.sigles_colles.setdefault(l, set()).add(m)
            (self.colles if COLLEES.search(m) else self.mots)[l][m] = {(c, "nom") for c in ensemble}
        # Le statut de Jérusalem est disputé : le mot seul ne désigne ni Israël ni la Palestine.
        jerusalem = {f for formes in noms.get("IL", {}).get("capitale", {}).values() for f in formes}
        isoles = {l: {m for f in t if " " in f for m in f.split(" ")} for l, t in self.mots.items()}
        for ensemble, formes in {**PARTAGES, ("IL", "PS"): sorted(jerusalem)}.items():
            for f in formes:
                for l in [*self.mots, *self.colles, "*"]:
                    table, k = (self.colles[l], formule(f)) if COLLEES.search(f) else (self.mots[l], formule(f))
                    if k in table or l == "*" or k in isoles.get(l, ()):
                        table[k] = {(c, "nom") for c in ensemble}
        self.long_max = 6
        for table in (*self.mots.values(), *self.colles.values(), *self.sigles.values()):
            for f, qui in table.items():
                mieux = min(RANG[s] for _, s in qui)
                table[f] = {(p, s) for p, s in qui if RANG[s] == mieux or any(q == p and RANG[t] == mieux for q, t in qui)}
        for l, ms in self.avaleurs.items():
            for m in ms:
                (self.colles if COLLEES.search(m) else self.mots)[l].setdefault(m, set())
        # Pour aller vite : les radicaux sans leur voyelle finale, et le début des noms de plusieurs mots.
        # Un adjectif ou un habitant n'en a pas : ses formes sont déjà toutes dans la liste.
        self.radicaux: dict[str, dict[str, str]] = {}
        for l in FINALES_PAR_LANGUE:
            t: dict[str, tuple[int, str]] = {}
            for f, qui in self.mots.get(l, {}).items():
                if qui and all(s in ("habitant", "adjectif") for _, s in qui):
                    continue
                for n, v in enumerate((*VOYELLES, *(plier(x) for x in VOYELLES_DE.get(l, ())))):
                    if f.endswith(v) and len(f) > len(v):
                        k = f[: len(f) - len(v)]
                        t[k] = min(t.get(k, (99, "")), (n, f))
                        # « Polska » donne « Polsce », « Turkki » donne « Turkin ».
                        for a, b in MUTATIONS.get(FAMILLE[l], {}).items() if v and " " not in f else ():
                            if k.endswith(a) and len(k) >= 4:
                                k2 = k[: len(k) - len(a)] + b
                                for k3 in (k2 + v,) if FAMILLE[l] == "finnoise" else (k2, k2 + v):  # « Islanti » : « Islannin », « Islannissa »
                                    t[k3] = min(t.get(k3, (99, "")), (n + 50, f))
            self.radicaux[l] = {k: f for k, (_, f) in t.items()}
        self.composes = {l: self._composes(l) for f in DECLINES for l in FAMILLES[f].split()}
        self.debuts = {l: {f.split(" ")[0][:3] for f in t if " " in f} for l, t in self.mots.items()}
        self.long_colle = {l: min(60, max(map(len, t), default=2)) for l, t in self.colles.items()}
        self.decoupe = Decoupe({f for l in ("zh", "*") for f, qui in self.colles[l].items() if len(f) <= 8 and any(s not in FRAGILES for _, s in qui)})

    def _composes(self, langue: str) -> dict[str, list[tuple[tuple[str, ...], str]]]:
        """« Южный Судан » devient « Южного Судана » : tous les mots d'un nom se déclinent, pas seulement le dernier.
        Rangés par leurs trois premières lettres, les mots du nom, puis le nom entier."""
        r: dict[str, list] = collections.defaultdict(list)
        for f in self.mots[langue]:
            m = f.split(" ")
            if 2 <= len(m) <= self.long_max and len(m[0]) >= 3:
                r[f[:3]].append((tuple(m), f))
        return r

    def _ajouter(self, pays: str, sorte: str, langue: str, forme: str) -> None:
        langue = LANGUES.get(langue, langue)
        f = formule(forme)
        if self._relu(self.jamais, langue, f, pays):
            return
        if COLLEES.search(f):
            for g in {f, *(f.removeprefix(p).removesuffix(p) for p in PAYS_ECRIT)}:
                if len(g) >= 2:
                    self.colles[langue][g].add((pays, sorte))
            return
        if len(f) < (2 if HANGUL.search(f) else 3) or f.isdigit():
            return
        # Un sigle court ne compte que s'il est dans la liste relue à la main (« IT », « NO » sont aussi des mots).
        if len(f) <= 4 and forme.isupper() and forme.upper() != forme.lower():
            return
        if sorte == "variante" and len(f) < 5 and not forme.isupper():
            return
        if sorte in ("ville", "region", "variante", "dirigeant", "institution") and (langue, f) in self.ordinaires:
            return
        if langue == "vi":
            self.accents.setdefault(f, set()).add(_accents(forme))
        self.mots[langue][f].add((pays, sorte))
        if forme[:1].islower() or (sorte in ("habitant", "adjectif") and langue not in ("en", "nl")):
            self.minuscules.add((langue, f))

    @staticmethod
    def _dit_le_pays(institution: str, langue: str, d: dict, adjectifs: dict, sigles: list[str]) -> bool:
        """« Cour suprême de Corée » dit son pays, « Milli Məclis » non : d'autres pays ont la leur. Un mot seul
        (« Bundestag ») ne passe que s'il est dans la liste relue : « Bundesversammlung » est suisse et allemande."""
        f = formule(institution)
        connus = {formule(x) for t in (*(d.get(k, {}) for k in ("nom", "variante", "habitant", "capitale")), adjectifs) for x in t.get(langue, ())}
        if COLLEES.search(f):
            return any(len(x) >= 2 and x.removeprefix("ประเทศ") in f for x in connus)
        if any(re.search(rf"\b{re.escape(x)}", institution) for x in sigles):  # « USAs høyesterett »
            return True
        # Les cas changent la fin du nom : « Ukrainy » vient de « Ukraina ».
        return any(f" {x[: max(4, len(x) - 3)]}" in f" {f}" for x in connus if len(x) >= 4)

    @staticmethod
    def _relu(liste: set[tuple[str, str]], langue: str, forme: str, pays: str) -> bool:
        return any((l, f) in liste for l in (langue, "*") for f in (forme, f"{forme}@{pays}", f"@{pays}"))

    @staticmethod
    def _piege(x: dict) -> dict:
        liste = lambda k: [f for m in x.get(k, []) if (f := formule(m))]  # noqa: E731
        return {"mot": formule(x["mot"]), "langues": {LANGUES.get(l, l) for l in x["langues"]}, "sens": x["sens"], "ecarte": liste("ecarte_si"), "garde": liste("garde_si"),
                "toujours": bool(x.get("toujours"))}

    def _trouver(self, langue: str, forme: str) -> tuple[str, set] | None:
        """La forme telle quelle, sinon sans son petit mot de devant, sinon sans sa terminaison."""
        for l in (langue, "*"):
            if forme in self.mots.get(l, ()):
                return forme, self.mots[l][forme]
        for d in DEVANT.get(langue, ()):
            reste = forme[len(d):]
            if forme.startswith(d) and len(reste) >= 3:
                for essai in (reste, "ال" + reste if langue == "ar" else reste):
                    if essai in self.mots[langue]:
                        return essai, self.mots[langue][essai]
        return self._sans_finale(langue, forme)

    @functools.lru_cache(maxsize=200_000)  # noqa: B019
    def _sans_finale(self, langue: str, forme: str) -> tuple[str, set] | None:
        """« Nigerii » vient de Nigeria, pas de Niger : le radical le plus long gagne."""
        radicaux = self.radicaux.get(langue)
        if not radicaux:
            return None
        for fin in FINALES_PAR_LANGUE[langue]:
            if forme.endswith(fin) and len(forme) - len(fin) >= (2 if langue == "ko" else 3 if langue in INDE else 4):
                f = radicaux.get(forme[: len(forme) - len(fin)])
                if f:
                    return f, self.mots[langue][f]
        # « Куба » donne « Кубы », « Рига » donne « Риги » : trois lettres ne suffisent que devant ces terminaisons-là.
        if FAMILLE[langue] in ("slave", "balte") and len(forme) in (4, 5) and forme[3:] in COURTES:
            f = radicaux.get(forme[:3])
            if f and f[3:] in ("a", "а"):
                return f, self.mots[langue][f]
        return None

    def indices(self, texte: str, langue: str, resume: bool = False) -> list[Indice]:
        r: list[Indice] = []
        if langue == "ko":  # « 美정부 » : le sigle des États-Unis, collé au mot « gouvernement »
            texte = SIGLE_COLLE.sub(r"\1 ", texte)
        plie = plier(texte)
        if COLLEES.search(plie):
            i, tables = 0, (self.colles.get(langue, {}), self.colles.get("*", {}))
            long_max = max(self.long_colle.get(langue, 2), self.long_colle.get("*", 2))
            while i < len(plie):
                for n in range(min(long_max, len(plie) - i), 1, -1):
                    bout = plie[i:i + n]
                    pays = tables[0].get(bout) if bout in tables[0] else tables[1].get(bout)
                    # En katakana, un nom ne commence ni ne finit au milieu d'un mot : « マリ » n'est pas dans « マリン ».
                    # Pas plus que « 米ロ » (États-Unis et Russie) n'est dans « 米ロサンゼルス ».
                    if pays and ((i and KATAKANA.match(bout) and KATAKANA.match(plie, i - 1)) or (KATAKANA.match(bout[-1]) and KATAKANA.match(plie, i + n))):
                        continue
                    if pays and langue == "zh" and n <= 4 and self.decoupe.a_cheval(plie, i, i + n, (langue, bout) in self.paires):
                        continue
                    if pays and langue == "ja" and i and IDEOGRAMMES.match(plie, i - 1) and (bout == "中国" and plie[i + 2:i + 3] in APRES_CHINE or plie[i - 1] in MOT_EN_COURS.get(bout[0], ())):
                        continue
                    if n == 2 and pays and bout in self.sigles_colles.get(langue, ()) and not self._sigle_seul(plie, i, langue, r):
                        continue
                    # « 25日米国 » : le 25, puis les États-Unis. « 今日中 » : aujourd'hui.
                    # « 周日韩美 » : dimanche, la Corée du Sud et les États-Unis. Mais « 上周日本 » : la semaine dernière, le Japon.
                    if pays and bout[0] == "日" and i and (JOUR.match(plie, i - 1) or langue == "zh" and plie[i - 1] in "周週次" and (langue, bout) in self.paires):
                        continue
                    if pays is not None:
                        r += [Indice(p, s, bout, i, i + n, resume, bout) for p, s in pays]
                        i += n - 1
                        break
                i += 1
        jetons = [(m.group(), m.start(), m.end()) for m in MOT.finditer(texte)]
        plies = [plier(j[0]) for j in jetons]
        # Un titre coréen qui cite « AI » n'est pas un titre crié : la plupart de ses lettres n'ont pas de capitale.
        crier = texte.isupper() and 2 * sum(c.isupper() for c in texte) > sum(c.isalpha() for c in texte)
        i = 0
        while i < len(jetons):
            pas = 1
            tete = plies[i][:3]
            longs = tete in self.debuts.get(langue, ()) or tete in self.debuts.get("*", ()) or langue in DEVANT
            for n in range(min(self.long_max if longs else 3, len(jetons) - i), 0, -1):
                trouve = self._trouver(langue, " ".join(plies[i:i + n])) if longs or n == 1 else None
                if not trouve and longs and n > 1:
                    trouve = self._compose(langue, plies[i:i + n])
                if not trouve and n <= 3 and not crier:
                    brut = " ".join(j[0] for j in jetons[i:i + n])
                    if langue in GENITIF and brut[-1:] == "s":  # « USAs president »
                        brut = brut[:-1]
                    trouve = (plier(brut), self.sigles[langue][brut]) if brut in self.sigles.get(langue, ()) else None
                if not trouve:
                    continue
                # « Rząd Irlandii Północnej » : « gouvernement d'Irlande » s'arrête au milieu d'un nom plus long.
                if n > 1 and any(self._compose(langue, plies[i + n - 1:i + n - 1 + k]) for k in range(2, self.long_max + 1)):
                    continue
                # « the U.S. Virgin Islands » : « the U.S. » s'arrête lui aussi au milieu d'un nom plus long.
                if n > 1 and any(" ".join(plies[i + d:i + d + k]) in self.mots[langue] for d in range(1, n) for k in range(n - d + 1, self.long_max + 1) if i + d + k <= len(plies)):
                    continue
                forme, pays = trouve
                if langue == "vi" and forme in self.accents and not (brut := _accents(" ".join(j[0] for j in jetons[i:i + n]))).isascii() and brut not in self.accents[forme]:
                    continue
                # « Le golfe d'Oman », « l'encéphalite japonaise » : un homonyme de plusieurs mots s'écrit aussi sans majuscule.
                if langue in MAJUSCULES and not crier and jetons[i][0][:1].islower() and (langue, forme) not in self.minuscules and (pays or n == 1):
                    continue
                ecrit = " ".join(plies[i:i + n])
                # En hongrois, « török » (turc) n'a pas de majuscule : « Török Anna » est une personne.
                if langue == "hu" and n == 1 and not crier and jetons[i][0][:1].isupper() and (i or (len(jetons) > 1 and jetons[1][0][:1].isupper() and jetons[1][0][1:].islower() and not HU_ENGIN.match(texte, jetons[1][1]))):
                    pays = {(p, s) for p, s in pays if s not in ("habitant", "adjectif")}
                r += [Indice(p, s, forme, jetons[i][1], jetons[i + n - 1][2], resume, ecrit) for p, s in pays if not self._relu(self.jamais, langue, ecrit, p)]
                pas = n
                break
            i += pas
        return r

    def _sigle_seul(self, plie: str, i: int, langue: str, vus: list[Indice]) -> bool:
        """« 中印尼 » : la Chine et l'Indonésie, pas « 中印 » et un reste. En japonais, un sigle ne suit pas un autre idéogramme."""
        for n in range(2, 9):
            suite = plie[i + 1:i + 1 + n]
            if len(suite) == n and suite not in self.sigles_colles.get(langue, ()) and (self.colles.get(langue, {}).get(suite) or self.colles.get("*", {}).get(suite)) and not (langue == "zh" and self.decoupe.a_cheval(plie, i + 1, i + 1 + n)):
                return False
        avant = plie[i - 1] if i else ""
        if any(x.fin == i for x in vus):
            return True
        if langue == "zh" or plie[i:i + 2] in self.souples.get(langue, ()):
            return avant not in NOMS_DEVANT.get(langue, ())
        return not IDEOGRAMMES.match(avant) or bool(DATE.search(plie[:i]))

    def _compose(self, langue: str, plies: list[str]) -> tuple[str, set] | None:
        """Un nom de plusieurs mots, chacun avec sa terminaison à lui."""
        for mots, f in self.composes.get(langue, {}).get(plies[0][:3], ()) if len(plies) > 1 else ():
            if len(mots) == len(plies) and all(v == w or _decline(langue, v, w) for v, w in zip(plies, mots, strict=True)):
                return f, self.mots[langue][f]
        return None

    def juger(self, titre: str, resume: str, langue: str) -> list[Avis]:
        langue = LANGUES.get(langue, langue)
        ind = self.indices(titre, langue) + self.indices(resume, langue, True)
        if not ind:
            return []
        texte = Texte(titre, resume, langue)
        # Un même mot donné à plusieurs pays (« Congo ») ne désigne personne tout seul.
        partage = collections.defaultdict(set)
        for x in ind:
            partage[(x.resume, x.debut, x.fin)].add(x.pays)
        par: dict[str, list[Indice]] = collections.defaultdict(list)
        for x in ind:
            par[x.pays].append(x)
        avis = []
        for pays, xs in par.items():
            doutes, ecartes = self._pieges_vus(pays, texte, langue, xs)
            formes: dict[str, float] = {}
            for x in xs:
                if x.forme in ecartes:
                    continue
                seul = len(partage[(x.resume, x.debut, x.fin)]) == 1 or (langue, x.forme) in self.paires
                p = POIDS[x.sorte] * (DANS_LE_RESUME if x.resume else 1.0) * (1.0 if seul else 0.35)
                if self._majuscule_forcee(x, langue, titre):
                    p *= 0.5
                if len(x.forme) == 2 and x.sorte in FRAGILES and IDEOGRAMMES.fullmatch(x.forme):
                    p *= 0.5  # deux signes : « 中央 » est une région d'Uruguay, et surtout le mot « central »
                formes[x.forme] = max(formes.get(x.forme, 0.0), p)
            for f in self._confirmes(pays, texte, langue):
                formes[f] = max(formes.get(f, 0.0), POIDS["metonyme"])
            poids = sorted(formes.values(), reverse=True)
            total = sum(p * 0.6**n for n, p in enumerate(poids))
            if total > 0:
                # Un doute tombe si un autre indice, sans rapport avec le mot piégé, désigne le même pays.
                autres = [f for f in formes if f not in {d for d, _ in doutes}]
                reste = [] if any(formes[f] >= 0.3 for f in autres) else sorted({s for _, s in doutes})
                fragile = len(formes) < 2 and (all(self._fragile(x, langue) for x in xs) or bool((v := DOUTEUX.get((langue, pays))) and v.match(titre)))
                avis.append(Avis(pays, round(total, 3), xs, reste, fragile))
        return sorted(avis, key=lambda a: -a.poids)

    def _majuscule_forcee(self, x: Indice, langue: str, titre: str) -> bool:
        """« Кубы и шары » (cubes), « Činy, ne slova » (des actes) : en tête de titre, un mot courant prend lui aussi une majuscule,
        et ne suffit alors pas. Au milieu d'une phrase, la majuscule prouve le nom propre. Voir minuscules.py."""
        if langue not in MAJUSCULES or x.resume or " " in x.ecrit:
            return False
        if sum(c.isupper() for c in titre[x.debut:x.fin]) > 1 and not titre.isupper():
            return False  # « USAs president »
        if x.debut > len(titre) - len(titre.lstrip(" \"'«»„“”‘’([-–—•")) and not titre.isupper():
            return False
        return (langue, x.ecrit) in self.communs or (langue, titre[x.debut:x.fin].casefold()) in self.courants or bool((v := VERBES.get(langue)) and v.match(titre))

    def _fragile(self, x: Indice, langue: str) -> bool:
        # Un nom de plusieurs mots, reconnu mot à mot, ne se confond avec rien ; un mot seul, si.
        derive = x.ecrit and x.ecrit != x.forme and " " not in x.forme and self.vues is not None and langue in FINALES_PAR_LANGUE and (langue, x.ecrit) not in self.vues
        return (x.sorte in FRAGILES or derive or self._relu(self.fragiles, langue, x.forme, x.pays) or self._relu(self.fragiles, langue, x.ecrit, x.pays)
                or (langue in SANS_MOTS and len(x.forme) <= 4))

    def _confirmes(self, pays: str, texte: "Texte", langue: str) -> set[str]:
        """Les mots à plusieurs sens du titre (« Congo ») que le reste du texte rattache à ce pays (« Kinshasa »)."""
        return {g["mot"] for g in self.pieges.get(pays, ()) if ("*" in g["langues"] or langue in g["langues"]) and texte.titre_contient(g["mot"])
                and any(m != g["mot"] and texte.contient(m) for m in g["garde"]) and not any(texte.contient(m) for m in g["ecarte"])}

    def _pieges_vus(self, pays: str, texte: "Texte", langue: str, xs: list[Indice]) -> tuple[list, set[str]]:
        doutes, ecartes = [], set()
        for g in self.pieges.get(pays, ()):
            if "*" not in g["langues"] and langue not in g["langues"]:
                continue
            # Un piège écrit pour cette langue se décline ; un piège écrit pour toutes (« Japon ») n'est pas « Japonya » décliné,
            # et « Ukraine » n'est pas « Ukrain », un médicament.
            if not (texte.contient(g["mot"]) if langue in g["langues"] else texte.ecrit(g["mot"])):
                continue
            touches = {x.forme for x in xs if _dans(x.forme, g["mot"]) or _dans(g["mot"], x.forme) or (
                langue in g["langues"] and not x.forme.startswith(g["mot"]) and (texte.meme(x.forme, g["mot"]) or texte.meme(x.ecrit, g["mot"])))}
            if not touches:
                continue
            if g["toujours"]:
                ecartes |= touches
                continue
            if any(texte.contient(m) for m in g["garde"]):
                continue
            # Un piège de plusieurs mots (« Paris Agreement ») se reconnaît tout seul ; un mot nu demande un signe.
            signes = [m for m in g["ecarte"] if texte.contient(m) and (langue, m) not in self.vagues]
            if signes or (" " in g["mot"] and all(g["mot"] != t for t in touches)):
                ecartes |= touches
            else:
                doutes += [(t, g["sens"]) for t in touches]
        return doutes, ecartes
