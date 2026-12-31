"""La fabrication du registre des médias : ce qui touche un site interdit n'est jamais reconnu tout seul."""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "chaine"))
from referentiel import medias  # noqa: E402


class Voisins(unittest.TestCase):
    def test_toutes_les_adresses_de_la_fiche(self):
        w = {"Q1": {"sites": ["https://interdit.test/", "https://miroir.test/news/", "https://autre.test"]}, "Q2": {"sites": ["https://en.interdit.test/a/b/c", "https://edition.test/"]},
             "Q3": {"sites": ["https://journal.test/"]}, "Q4": {"sites": ["https://pasinterdit.test/", "https://voisin.test/"]}}
        self.assertEqual(medias.voisins_d_interdits(w, {"interdit.test"}), {"interdit.test": "Q1", "miroir.test": "Q1", "autre.test": "Q1", "edition.test": "Q2"})

    def test_un_flux_heberge_ailleurs_ne_dit_rien_du_media(self):
        self.assertIsNone(medias.domaine_flux("http://feeds.feedburner.com/x"))
        self.assertEqual(medias.domaine_flux("https://rss.journal.test/a"), ("journal.test", 1))


if __name__ == "__main__":
    unittest.main()
