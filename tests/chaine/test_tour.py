"""Une mise à jour entière, avec les vrais programmes dans l'ordre du travail GitHub, dans un dossier vide. Presse inventée, juges simulés."""
import contextlib
import io
import json
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parents[2] / "chaine"), str(pathlib.Path(__file__).resolve().parents[2] / "chaine/tri")]
from edition import assembler, editer, juger, quarts, tranche  # noqa: E402
from registre import Registre  # noqa: E402

HEURE = "2026-12-31T09:00Z"
FIN = editer.datetime.datetime(2026, 12, 31, 9, tzinfo=editer.datetime.UTC)


def lancer(module, *a):
    with mock.patch.object(sys, "argv", ["x", *map(str, a)]), contextlib.redirect_stdout(io.StringIO()):
        return module.principal()


class Tour(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.d = pathlib.Path(d.name)
        r = Registre()
        self.sites = {p: [m.domaine for m in r.medias.values() if m.pays == p and m.reconnu and "fr" in m.langues][:3] for p in ("FR", "BE", "CH")}

    def passer(self, sources: dict[str, list], lus: list[str], traduire=True) -> dict:
        t = self.d / "travail"
        for s, xs in sources.items():
            tranche.ranger(t / f"{s}.jsonl.gz", xs)
        (t / "quarts.json").write_text(json.dumps(lus), encoding="utf-8")
        with mock.patch.object(tranche.concurrent.futures, "ProcessPoolExecutor", tranche.concurrent.futures.ThreadPoolExecutor):
            lancer(tranche, t / "tranche.jsonl.gz", *(t / f"{s}.jsonl.gz" for s in sources))
        notes = {e: [.01, .01, .98] for e, _, _ in juger.travail(tranche.ouvrir(t / "tranche.jsonl.gz"), 1, 1)}
        (self.d / "notes-1.json").write_text(json.dumps({"notes": notes, "faux": []}), encoding="utf-8")
        (t / "evenements.json").write_text('{"evenements":[]}', encoding="utf-8")
        lancer(editer, t / "etat.jsonl.gz", "--tranche", t / "tranche.jsonl.gz", "--notes", self.d / "notes-1.json", "--heure", HEURE, "--a-traduire", self.d / "a-traduire/titres.jsonl",
               "--parts", 6, "--comptages", self.d / "comptages", "--evenements", t / "evenements.json", "--quarts", t / "quarts.json")
        demandes = [json.loads(x) for n in range(1, 7) for x in (self.d / f"a-traduire/titres-{n}.jsonl").read_text(encoding="utf-8").splitlines()]
        dits = [{"id": x["id"], "v": dict.fromkeys(x["pour"], 1.0), "q": 0, "t": {l: f"Titre en {l}" for l in x["vers"]} if traduire else {}, "r": {}} for x in demandes]
        (self.d / "traduits-1.jsonl").write_text("".join(json.dumps(x) + "\n" for x in dits), encoding="utf-8")
        lancer(assembler, t / "etat.jsonl.gz", t / "edition", "--heure", HEURE, "--comptages", self.d / "comptages", "--avant", self.d / "avant", "--evenements", t / "evenements.json", "--traduits", self.d / "traduits-1.jsonl")
        return json.loads((t / "edition/edition.json").read_text(encoding="utf-8"))

    def articles(self, pays, quoi, n=2):
        return [{"u": f"https://{s}/{quoi}-{i}", "site": s, "l": "fr", "titre": f"Le Portugal {quoi} un nouvel hôpital, récit numéro {i} de {s}", "resume": "", "t": "2026-12-31T08:00Z"} for s in self.sites[pays] for i in range(n)]

    def test_de_la_lecture_a_l_edition(self):
        tous = quarts.entre(FIN - editer.FENETRE, FIN)
        e = self.passer({"gal": self.articles("FR", "ouvre"), "flux": self.articles("BE", "ouvre")}, tous)
        self.assertEqual((e["vues"]["PT"]["n"], e["sources"], e["lus"]["BE"]["articles"]), (2, {"flux": "ok", "gdelt": "ok"}, 6))
        self.assertTrue(e["vues"]["PT"]["cinq"]["de"])
        # GDELT se tait : les mêmes flux reviennent, rien n'est compté deux fois, et le site dit la panne.
        e = self.passer({"gal": [], "flux": self.articles("BE", "ouvre")}, [])
        self.assertEqual((e["sources"]["gdelt"], e["lus"]["BE"]["articles"]), ("absent", 6))

    def test_sans_machine_de_traduction(self):
        e = self.passer({"gal": self.articles("FR", "ouvre"), "flux": []}, [], traduire=False)
        self.assertEqual((e["sources"]["traduction"], e["vues"]["PT"]["n"]), ("absent", 1))
        self.assertTrue(e["vues"]["PT"]["cinq"]["de"])  # dans sa langue, faute de mieux


if __name__ == "__main__":
    unittest.main()
