"""Fabrique referentiel/pays.json : les 195 pays, les 25 territoires et leurs noms dans les six langues.

Les noms viennent d'Unicode CLDR, dans leur forme courte. La liste des 193 membres de l'ONU et des
deux États observateurs est écrite ici : un robot la compare chaque mois à la source officielle.
"""
import json
import pathlib
import sys
import urllib.request

RACINE = pathlib.Path(__file__).resolve().parents[2]
LANGUES = ["fr", "en", "es", "pt", "ar", "de"]
CLDR = "49.1.0"
SOURCE = "https://raw.githubusercontent.com/unicode-org/cldr-json/{v}/cldr-json/cldr-localenames-full/main/{l}/territories.json"

ONU = """AF AL DZ AD AO AG AR AM AU AT AZ BS BH BD BB BY BE BZ BJ BT BO BA BW BR BN BG BF BI CV KH CM CA CF TD
CL CN CO KM CG CD CR CI HR CU CY CZ DK DJ DM DO EC EG SV GQ ER EE SZ ET FJ FI FR GA GM GE DE GH GR GD GT GN GW GY HT HN
HU IS IN ID IR IQ IE IL IT JM JP JO KZ KE KI KP KR KW KG LA LV LB LS LR LY LI LT LU MG MW MY MV ML MT MH MR MU MX FM MD
MC MN ME MA MZ MM NA NR NP NL NZ NI NE NG MK NO OM PK PW PA PG PY PE PH PL PT QA RO RU RW KN LC VC WS SM ST SA SN RS SC
SL SG SK SI SB SO ZA SS ES LK SD SR SE CH SY TJ TZ TH TL TG TO TT TN TR TM TV UG UA AE GB US UY UZ VU VE VN YE ZM ZW""".split()
OBSERVATEURS = ["VA", "PS"]
TERRITOIRES = "TW XK HK MO PR GL FO GI BM KY GU NC PF AW CW SX IM JE GG VG VI TC EH CK MP".split()

# CLDR propose une forme longue par défaut pour ces codes, et la forme courte à part.
COURTS = {"PS": "PS-alt-short", "HK": "HK-alt-short", "MO": "MO-alt-short"}


def lire(url: str) -> dict:
    with urllib.request.urlopen(url, timeout=60) as r:  # noqa: S310 (adresse fixe en https)
        return json.load(r)


def principal() -> int:
    assert len(ONU) == len(set(ONU)) == 193, len(ONU)
    assert len(TERRITOIRES) == len(set(TERRITOIRES)) == 25
    noms = {}
    for l in LANGUES:
        d = lire(SOURCE.format(v=CLDR, l=l))["main"][l]["localeDisplayNames"]["territories"]
        for c in ONU + OBSERVATEURS + TERRITOIRES:
            noms.setdefault(c, {})[l] = d.get(COURTS.get(c, ""), d[c]).replace("\u2019", "'") if l == "fr" else d.get(COURTS.get(c, ""), d[c])
    pays = [
        {"code": c, "statut": s, "noms": noms[c]}
        for s, codes in (("onu", ONU), ("observateur", OBSERVATEURS), ("territoire", TERRITOIRES))
        for c in sorted(codes)
    ]
    sortie = RACINE / "referentiel" / "pays.json"
    sortie.write_text(
        json.dumps({"source": f"Unicode CLDR {CLDR}", "langues": LANGUES, "pays": pays}, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8", newline="\n",
    )
    print(f"{len(pays)} pays et territoires, {len(LANGUES)} langues")
    return 0


if __name__ == "__main__":
    sys.exit(principal())
