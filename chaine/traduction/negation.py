"""Une traduction garde-t-elle la négation de l'original ? « Le gouvernement ne fermera pas le port » n'est pas « le gouvernement fermera le port ».

    ecarts(original, langue, traduction, vers)  →  « négation perdue » ou « négation inventée », ou rien
    desaccord(a, b, langue)                     →  deux traductions du même titre : l'une nie, l'autre pas

Une négation peut se dire autrement : « n'a pas accepté » et « a refusé ». Elle n'est perdue que si la traduction n'a aucun mot qui nie,
refuse, empêche ou manque. « Sans-abri », « Pas-de-Calais », « No. 1 » ne nient rien. Une langue qui n'est pas ici, ou qui nie dans le verbe (le turc), n'est comparée que par les deux traductions.
"""
import re
import unicodedata

_FLAGS = re.I
_LETTRE = "[\\w\u0900-\u0963\u0971-\u0dff]"  # les signes des écritures de l'Inde comptent : « न » n'est pas dans « बरामद »
# Les mots qui nient, sans aucun doute.
_NIE = {
    "fr": r"n['’]|ne|pas|non|jamais|aucune?|sans|ni|rien|personne ne|nul(?:le)?",
    "en": r"not|no|never|without|none|nobody|nothing|neither|nor|cannot|\w+n['’]t",
    "es": r"no|nunca|jam[aá]s|sin|ning[uú]n[ao]?|nada|nadie|ni|tampoco",
    "pt": r"n[aã]o|nunca|jamais|sem|nenhuma?|nada|ningu[eé]m|nem|tampouco",
    "de": r"nicht|kein(?:e[nmrs]?)?|nie(?:mals|mand\w*)?|ohne|nichts|weder|nein",
    "ar": r"[وف]?(?:لا|لم|لن|ليس|ليست|ليسوا|دون(?! سن| ال?1?\d)|غير|عدم)|[ولب]?(?:بدون|بلا|بعدم|لعدم|بدون|من دون)",
    "it": r"non|mai|senza|nessun[ao]?|niente|nulla|n[eé]",
    "nl": r"niet|geen|nooit|zonder|niets|niemand|noch",
    "ca": r"no|mai|sense|ning[uú]",
    "gl": r"non|nunca|sen|ning[uú]n\w*|nada|nin",
    "ro": r"nu|n-\w+|niciodat[aă]|f[aă]r[aă]|nici\w*|nimic|nimeni",
    "ru": r"не|нет|ни|без|никогда|никто|ничего|нельзя|невозможно",
    "uk": r"не|немає|ні|без|ніколи|ніхто|нічого|нема",
    "be": r"не|няма|ні|без|ніколі|ніхто",
    "bg": r"не|няма|нито|без|никога|никой|нищо",
    "mk": r"не|нема|ниту|без|никогаш|никој|ништо",
    "sr": r"не|није|нису|неће|нема|без|никада|нико|ништа|ne|nije|nisu|neće|nema|bez|nikada|niko|ništa",
    "hr": r"ne|nije|nisu|neće|nema|bez|nikad\w*|nitko|ništa|nisam|nismo",
    "bs": r"ne|nije|nisu|neće|nema|bez|nikad\w*|niko|ništa|nisam|nismo",
    "sl": r"ne|ni|niso|nima|ne bo|brez|nikoli|nihče|nič|nisem|nismo",
    "pl": r"nie(?! żyj)|bez|nigdy|nikt|nic|ani|[zż]aden|[zż]adn\w+",
    "cs": r"ne|není|nejsou|bez|nikdy|nikdo|nic|ani|žádn\w+|nemá|nebude|nebudou|nechce",
    "sk": r"nie|nie je|bez|nikdy|nikto|nič|ani|žiadn\w+|nemá|nebude|nebudú|nechce",
    "hu": r"nem|ne|nincs\w*|sem|soha|senki|semmi|nélkül",
    "el": r"δεν|δε|μην|μη|όχι|χωρίς|ποτέ|κανείς|καμία|τίποτα|ούτε",
    "sv": r"inte|ingen|inget|inga|aldrig|utan|ej|icke",
    "no": r"ikke|ingen|aldri|uten|intet",
    "da": r"ikke|ingen|aldrig|uden|intet",
    "is": r"ekki|enginn|engin|ekkert|aldrei|án",
    "fi": r"ei|eivät|en|emme|eikä|ilman|koskaan",
    "et": r"ei|pole|ilma|mitte|keegi ei",
    "id": r"tidak|bukan|tanpa|belum|jangan",
    "ms": r"tidak|bukan|tanpa|belum|jangan",
    "vi": r"không|chưa|chẳng|đừng|chớ",
    "sq": r"nuk|asnjë|kurrë|mos|askush",
    "he": r"לא|אין|ללא|בלי|אינו|אינה|אינם|אף|מעולם",
    "fa": r"نه|بدون|هیچ|نیست|نیستند|ندارد|نمی\S*|نشد|نکرد|نخواهد|ندارند",
    "ur": r"نہیں|نہ|بغیر|بلا",
    "hi": r"नहीं|न|बिना|ना|मत|नही",
    "sw": r"si|bila|hapana|hakuna|kamwe",
    "af": r"nie|geen|nooit|sonder|niks",
}
# Le chinois ne sépare pas ses mots, le japonais et le coréen nient au bout du verbe : on ne garde que des suites sans équivoque,
# car « 不 », « 未 » ou « 불 » sont aussi dans « 不况 » (la crise), « 未成年 » (un mineur) et « 불가리아 » (la Bulgarie).
_SIGNES = {
    "zh": r"不会|不會|不能|不再|不得(?!不)|不可能|不愿|不願|不应|不應|不允许|不允許|不准|不许|不許|不打算|不接受|不同意|不承认|不承認|不支持|不参加|不參加|没有|沒有|未能|尚未|从未|從未|并未|並未|无法|無法|并非|並非|绝不|絕不|决不|決不|毫无|毫無",
    "ja": r"(?<![少危])ない(?![でか])|ません(?!か)|せず(?!に?は)|できず|ではなく",
    "ko": r"않|못(?=[하했한할해되됐된될 ])|없(?!애)|아니(?:다|라|며|고)|(?<![가-힣])안 (?=[하한할했되된될됐돼])",
}
# Des mots qui ont la forme d'une négation, et qui n'en sont pas une, ou qui se disent sans nier dans une autre langue.
_FIGES = {
    "fr": r"\bno\.? ?\d|pas[- ]de[- ]calais|(?:premiers?|grands?|faux|un|le|petits?|des|les|ses|à|deux|au) pas\b(?! (?:de|d'|un|le|la|les|encore|assez|que))|\bpas à pas|sans[- ](?:abri|papiers|faute|emploi|domicile|fil|plomb)\w*|que jamais|(?:match|score|bilan|résultat)s? nuls?|non[- ]lieu|sans pilote|sans (?:doute|cesse|précédent|surprise)|ni plus ni moins",
    "en": r"\bno[.s]*\s?\d|no-fly|\bno\. |not only|without precedent|nothing but|no matter|nothing less|no[- ]confidence|no wonder|no doubt",
    "es": r"sin (?:techo|hogar|papeles|precedentes?|duda|parar|cesar)|sinhogar|no (?:s[oó]lo|solamente)|\bno\.? ?\d|que nunca|sin embargo|ni m[aá]s ni menos",
    "pt": r"sem[- ](?:teto|abrigo|terra|precedentes?|d[uú]vida|parar|fio)|não s[oó]\b|(?:do )?que nunca|nem mais nem menos",
    "de": r"nicht nur|(?:wie|denn) nie(?: zuvor)?|mehr denn je|ohne zweifel|nichts als",
    "ar": r"(?:بدون|دون|بلا|من دون|غير) (?:طيار|طيارين|مأهول\w*|مسبوق\w*|شك|توقف|انقطاع)|بلا حدود|ليس فقط|لا (?:يقل|تقل|سيما)(?!\w)|غير مسبوق\w*",
    "it": r"senza(?:tetto| tetto| precedenti| dubbio| sosta)|non solo|più che mai",
    "nl": r"niet alleen|meer dan ooit",
    "ru": r"не только|без преувеличения|не менее|не более|без вести",
    "uk": r"не тільки|не лише|не менше|не більше|безвісти|без вісти",
    "pl": r"nie tylko|bez wątpienia|nie żyj\w+|nie mniej|nie więcej",
    "vi": r"(?:hàng|trên|tầm|phòng|chân|gia|thinh|bầu) không|không (?:quân|khí|gian|trung|kích|lực|phận|tặc|vận|lưu|chỉ|người lái|ngừng)|chưa từng có|chưa đầy",
    "hi": r"न सिर्फ|न केवल|ना सिर्फ",
    "id": r"tidak hanya|tanpa awak|bukan hanya",
    "ms": r"tidak hanya|tanpa awak|bukan sahaja",
    "hu": r"nem csak|nemcsak",
    "ro": r"nu doar|nu numai",
    "zh": r"前所未有|不得不|毫无疑问|毫無疑問",
}
# Ce qui dit la même chose sans nier : refuser, échouer, empêcher, manquer, cesser. Le début du mot suffit.
_PROCHE = {
    "fr": r"met(?:tent)? en garde|refus|rejet|échou|échec|emp[êe]ch|interdi|nie(?:r|nt)?\b|dément|démen|manqu|absen|cess|arr[êe]t|évit|exclu|impossib|priv|faute|loin|renonc|abandon|annul|suspen|boycott|dépourv|contre|bloqu|peu\b|seul|qu['’]|moins|perd|incapab|imp[aeor]|in[a-zà-ÿ]{4}|ill[ée]g|dés[a-z]{3}|stop|hors|au lieu|plutôt|oppos|défaut|inconnu|toujours|encore|hésit|dout|critiqu|pire|à peine|pénurie|rupture|fin\b|sauf|zéro",
    "en": r"warn|refus|reject|fail|prevent|ban|den(?:y|ie)|lack|absen|ceas|stop|halt|avoid|exclu|impossib|unable|depriv|miss|abandon|cancel|suspend|boycott|against|block|few|little|only|just|less|los[et]|in[a-z]{5}|un[a-z]{4}|im[a-z]{5}|dis[a-z]{4}|il+eg|out\b|instead|rather|oppos|default|still|yet|until|unless|hesit|doubt|worse|barely|hardly|shortage|end\b|ends\b|ended|rul(?:e|ed|es) out|free\b|away|except|zero|drop|short|keep|far from|avert|declin|withhold|but\b|leave|mis[a-z]{4}",
    "es": r"adviert|advert|rechaz|niega|neg[aóo]|fracas|imped|impid|prohib|desmi|desment|falt|ausen|ces[aeó]|deten|det[ui]|evit|exclu|imposib|priv|lejos|renunci|abandon|cancel|anul|suspen|boicot|contra|bloque|poc[oa]|s[oó]lo|solament|menos|pierd|perd|incap|in[a-z]{5}|im[a-z]{5}|ileg|des[a-z]{4}|fuera|en lugar|en vez|opon|defecto|desconoc|todav|a[uú]n|dud|peor|apenas|escas|fin\b|salvo|cero|dej|sigue|carec|excepto",
    "pt": r"alert|advert|rejeit|recus|nega|fracass|falh|imped|proib|desment|falt|ausen|cess|det[eé]|par[ao]u|evit|exclu|imposs|priv|longe|ren[uú]nci|abandon|cancel|anul|suspen|boicot|contra|bloque|pouc|s[oó]\b|apenas|somente|menos|perd|incap|in[a-z]{5}|im[a-z]{5}|ileg|des[a-z]{4}|fora|em vez|op[oõ]e|descon|ainda|d[uú]vid|pior|escass|fim\b|salvo|zero|deix|segue|carec|exceto",
    "de": r"warn|weiger|ablehn|lehn|gelehnt|zurückgew|scheiter|verhinder|verb(?:ie|o)t|dementier|bestreit|leugn|fehl|mangel|abwesen|stopp|vermeid|ausgeschl|ausschl|unmög|verzicht|abgesagt|aus(?:ge)?setz|boykott|gegen|block|wenig|nur\b|bloß|verl[io]|verlier|un[a-zäöü]{3}|il+eg|außer|statt|anstatt|noch\b|zweifel|schlecht|kaum|knapp|ende\b|null|los\b|-?frei\b|los(?:e|er|en|es)\b|fern|erst\b|aus\b|miss",
    "ar": r"تحذ|يحذ|حذر|رفض|يرفض|ترفض|فشل|يفشل|تفشل|منع|يمنع|تمنع|حظر|يحظر|تحظر|نفى|نفت|ينفي|تنفي|نفي|غياب|نقص|توقف|يتوقف|وقف|تجنب|استبعد|يستبعد|تستبعد|استبعاد|مستحيل|حرم|تخل[ىي]|إلغاء|ألغ|تعليق|علق|مقاطع|ضد|عرقل|قليل|فقط|سوى|إلا|أقل|خسر|فقد|عجز|عاجز|بدل|معارض|يعارض|تعارض|مجهول|ما زال|لا يزال|شك|أسوأ|بالكاد|نهاية|انتهاء|صفر|كف|امتنع|خارج|رغم|انعدام|افتقار|يفتقر|تفتقر|بعيد",
}


def _nu(texte: str) -> str:
    t = unicodedata.normalize("NFKC", texte).replace("’", "'")
    return re.sub("[\u064b-\u0652\u0640]", "", t)


def _nie(texte: str, langue: str) -> bool | None:
    """Ce titre nie-t-il ? Rien si on ne sait pas lire cette langue."""
    t = _nu(texte)
    if f := _FIGES.get(langue):
        t = re.sub(f, " ", t, flags=_FLAGS)
    if s := _SIGNES.get(langue):
        return bool(re.search(s, t))
    if m := _NIE.get(langue):
        # « n' » et « s' » finissent par une apostrophe, sans blanc derrière.
        return bool(re.search(rf"(?<!{_LETTRE})(?:{m})(?:(?<=')|(?!{_LETTRE}))", t, _FLAGS))
    return None


def _proche(texte: str, langue: str) -> bool:
    """La traduction dit-elle, au moins, un refus, un manque ou un empêchement ?"""
    prefixe = r"(?<![^\W])" if langue != "ar" else r"(?<!\w)[ولبفك]{0,2}(?:ال)?"
    if langue == "de":  # « abgelehnt », « Verkaufsverbot » : au milieu d'un mot
        prefixe = ""
    return bool(re.search(rf"{prefixe}(?:{_PROCHE[langue]})", _nu(texte), _FLAGS))


def ecarts(original: str, langue: str, traduction: str, vers: str) -> list[str]:
    a, b = _nie(original, langue), _nie(traduction, vers)
    if a and not b and not _proche(traduction, vers):
        return ["négation perdue"]
    if b and a is False and langue in _PROCHE and not _proche(original, langue):
        return ["négation inventée"]
    return []


def desaccord(a: str, b: str, langue: str) -> bool:
    x, y = _nie(a, langue), _nie(b, langue)
    return x is not y and not _proche(b if x else a, langue)
