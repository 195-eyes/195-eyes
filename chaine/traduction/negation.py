"""Une traduction garde-t-elle la négation de l'original ? « Le gouvernement ne fermera pas le port » n'est pas « le gouvernement fermera le port ».

    ecarts(original, langue, traduction, vers)  →  « négation perdue » ou « négation inventée », ou rien
    desaccord(a, b, langue)                     →  deux traductions du même titre : l'une nie, l'autre pas

Une négation peut se dire autrement : « n'a pas accepté » et « a refusé ». Elle n'est perdue que si la traduction n'a aucun mot qui nie,
refuse, empêche ou manque. Une langue qui n'est pas ici, ou qui nie dans le verbe (le turc), n'est comparée que par les deux traductions.
"""
import re
import unicodedata

_FLAGS = re.I
_LETTRE = "[\\w\u0900-\u0963\u0971-\u0dff]"  # les signes des écritures de l'Inde comptent : « न » n'est pas dans « बरामद »
# Les mots qui nient, sans aucun doute.
_NIE = {
    "fr": r"n['’]|ne|pas|non|jamais|aucune?|sans|ni|rien|personne ne|nul(?:le)?",
    "en": r"not|no|never|without|none|nobody|nothing|neither|nor|cannot|\w+n['’]t|non",
    "es": r"no|nunca|jam[aá]s|sin|ning[uú]n[ao]?|nada|nadie|ni|tampoco",
    "pt": r"n[aã]o|nunca|jamais|sem|nenhuma?|nada|ningu[eé]m|nem|tampouco",
    "de": r"nicht|kein(?:e[nmrs]?)?|nie(?:mals|mand\w*)?|ohne|nichts|weder|nein",
    "ar": r"[وف]?(?:لا|لم|لن|ليس|ليست|ليسوا|دون(?! سن| ال?1?\d)|غير|عدم)|[ولب]?(?:بدون|بلا|بعدم|لعدم|بدون|من دون)",
    "it": r"non|mai|senza|nessun[ao]?|niente|nulla|n[eé]",
    "nl": r"niet|geen|nooit|zonder|niets|niemand|noch",
    "ca": r"no|mai|sense|cap|res|ning[uú]|ni",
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
    "id": r"tidak|bukan|tanpa|belum|jangan|tak|enggan",
    "ms": r"tidak|bukan|tanpa|belum|jangan|tak",
    "vi": r"không|chưa|chẳng|đừng|chớ",
    "sq": r"nuk|s['’]\w+|pa|asnjë|kurrë|mos|askush",
    "he": r"לא|אין|ללא|בלי|אינו|אינה|אינם|אף|מעולם",
    "fa": r"نه|بدون|هیچ|نیست|نیستند|ندارد|نمی\S*|نشد|نکرد|نخواهد|ندارند",
    "ur": r"نہیں|نہ|بغیر|بلا",
    "hi": r"नहीं|न|बिना|ना|मत|नही",
    "sw": r"si|bila|hapana|hakuna|kamwe",
    "af": r"nie|geen|nooit|sonder|niks",
}
# Le chinois ne sépare pas ses mots, le japonais et le coréen nient au bout du verbe : on cherche des signes.
_SIGNES = {
    "zh": r"不(?!断|斷|仅|僅|过|過|同|久|少|锈|鏽|丹|列|动产|動產|止|只|单|單|得不|忘|丹)|没|沒|未(?!来|來|必)|无(?!人机|锡|线|限|疑|论)|無(?!人機|錫|線|限|疑|論)|非法?(?=[^洲凡常同物])",
    "ja": r"ない|ません|せず|なし|ぬ(?=$|[、。「」 ])|未(?!来|明)|不(?!動産|思議)",
    "ko": r"않|못|없|아니|안 |말라|불(?:가|발|허)",
}
# Ce qui dit la même chose sans nier : refuser, échouer, empêcher, manquer, cesser. Le début du mot suffit.
_PROCHE = {
    "fr": r"refus|rejet|échou|échec|emp[êe]ch|interdi|nie(?:r|nt)?\b|dément|démen|manqu|absen|cess|arr[êe]t|évit|exclu|impossib|priv|faute|loin|renonc|abandon|annul|suspen|boycott|dépourv|contre|bloqu|peu\b|seul|qu['’]|moins|perd|incapab|imp[aeor]|in[a-zà-ÿ]{4}|ill[ée]g|dés[a-z]{3}|stop|hors|au lieu|plutôt|oppos|défaut|inconnu|toujours|encore|hésit|dout|critiqu|pire|à peine|pénurie|rupture|fin\b|sauf|zéro",
    "en": r"refus|reject|fail|prevent|ban|den(?:y|ie)|lack|absen|ceas|stop|halt|avoid|exclu|impossib|unable|depriv|miss|abandon|cancel|suspend|boycott|against|block|few|little|only|just|less|los[et]|in[a-z]{5}|un[a-z]{4}|im[a-z]{5}|dis[a-z]{4}|il+eg|out\b|instead|rather|oppos|default|still|yet|until|unless|hesit|doubt|worse|barely|hardly|shortage|end\b|ends\b|ended|rul(?:e|ed|es) out|free\b|away|except|zero|drop|short|keep|far from|avert|declin|withhold|but\b|leave|mis[a-z]{4}",
    "es": r"rechaz|niega|neg[aóo]|fracas|imped|impid|prohib|desmi|desment|falt|ausen|ces[aeó]|deten|det[ui]|evit|exclu|imposib|priv|lejos|renunci|abandon|cancel|anul|suspen|boicot|contra|bloque|poc[oa]|s[oó]lo|solament|menos|pierd|perd|incap|in[a-z]{5}|im[a-z]{5}|ileg|des[a-z]{4}|fuera|en lugar|en vez|opon|defecto|desconoc|todav|a[uú]n|dud|peor|apenas|escas|fin\b|salvo|cero|dej|sigue|carec|excepto",
    "pt": r"rejeit|recus|nega|fracass|falh|imped|proib|desment|falt|ausen|cess|det[eé]|par[ao]u|evit|exclu|imposs|priv|longe|ren[uú]nci|abandon|cancel|anul|suspen|boicot|contra|bloque|pouc|s[oó]\b|apenas|somente|menos|perd|incap|in[a-z]{5}|im[a-z]{5}|ileg|des[a-z]{4}|fora|em vez|op[oõ]e|descon|ainda|d[uú]vid|pior|escass|fim\b|salvo|zero|deix|segue|carec|exceto",
    "de": r"weiger|ablehn|lehn|gelehnt|zurückgew|scheiter|verhinder|verb(?:ie|o)t|dementier|bestreit|leugn|fehl|mangel|abwesen|stopp|vermeid|ausgeschl|ausschl|unmög|verzicht|abgesagt|aus(?:ge)?setz|boykott|gegen|block|wenig|nur\b|bloß|verl[io]|verlier|un[a-zäöü]{3}|il+eg|außer|statt|anstatt|noch\b|zweifel|schlecht|kaum|knapp|ende\b|null|los\b|-?frei\b|los(?:e|er|en|es)\b|fern|erst\b|aus\b|miss",
    "ar": r"رفض|يرفض|ترفض|فشل|يفشل|تفشل|منع|يمنع|تمنع|حظر|يحظر|تحظر|نفى|نفت|ينفي|تنفي|نفي|غياب|نقص|توقف|يتوقف|وقف|تجنب|استبعد|يستبعد|تستبعد|استبعاد|مستحيل|حرم|تخل[ىي]|إلغاء|ألغ|تعليق|علق|مقاطع|ضد|عرقل|قليل|فقط|سوى|إلا|أقل|خسر|فقد|عجز|عاجز|بدل|معارض|يعارض|تعارض|مجهول|ما زال|لا يزال|شك|أسوأ|بالكاد|نهاية|انتهاء|صفر|كف|امتنع|خارج|رغم|انعدام|افتقار|يفتقر|تفتقر|بعيد",
}


def _nu(texte: str) -> str:
    t = unicodedata.normalize("NFKC", texte).replace("’", "'")
    return re.sub("[\u064b-\u0652\u0640]", "", t)


def _nie(texte: str, langue: str) -> bool | None:
    """Ce titre nie-t-il ? Rien si on ne sait pas lire cette langue."""
    t = _nu(texte)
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
