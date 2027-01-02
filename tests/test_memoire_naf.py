from pathlib import Path
import tempfile
import unittest

import pandas as pd

import collecte
from statistiques import resumer
from test_naf2025 import etab, periode

EI, SOCIETE = "1000", "5499"


class MemoireTests(unittest.TestCase):
    def setUp(self):
        dossier = tempfile.TemporaryDirectory()
        self.addCleanup(dossier.cleanup)
        self.fichier = Path(dossier.name) / "memoire" / "codes_naf_ei.csv"

    def test_code_de_la_veille_garde_a_la_bascule(self):
        # 47.21Y : primeur (47.21Z) ou éventaire (47.81Z), que la table donne pour le plus probable
        collecte.ecrire_memoire(self.fichier, [resumer(etab(periode("47.21Z", "NAFRev2"), cj=EI))])
        bascule = etab(periode("47.21Y", "NAF25"), cj=EI)
        self.assertEqual(resumer(bascule)["naf"], "47.81Z")
        self.assertEqual(resumer(bascule, collecte.lire_memoire(self.fichier))["naf"], "47.21Z")

    def test_seuls_les_entrepreneurs_individuels_actifs_et_classes(self):
        collecte.ecrire_memoire(self.fichier, [
            resumer(etab(periode("47.21Z", "NAFRev2"), siret="11111111100011", cj=EI)),
            resumer(etab(periode("47.21Z", "NAFRev2"), siret="22222222200022", cj=SOCIETE)),
            resumer(etab(periode("47.21Z", "NAFRev2", etat="F"), siret="33333333300033", cj=EI)),
            resumer(etab(periode("00.00Q", "NAF25"), siret="44444444400044", cj=EI))])
        self.assertEqual(collecte.lire_memoire(self.fichier), {"11111111100011": "47.21Z"})

    def test_siret_garde_ses_zeros_et_rien_de_nominatif(self):
        collecte.ecrire_memoire(self.fichier, [resumer(etab(periode("01.11Z", "NAFRev2"), siret="00111111100011", cj=EI))])
        self.assertEqual(self.fichier.read_text(encoding="utf-8"), "siret,naf\n00111111100011,01.11Z\n")
        self.assertEqual(collecte.lire_memoire(self.fichier), {"00111111100011": "01.11Z"})

    def test_memoire_absente(self):
        self.assertEqual(collecte.lire_memoire(self.fichier), {})


class CodesConnusTests(unittest.TestCase):
    def test_annuaire_et_memoire_reunis(self):
        ancien = pd.DataFrame({"siret": ["1", "2"], "naf": ["56.10A", "00.00Q"], "nomenclature_naf": ["NAFRev2", "NAF25"]})
        self.assertEqual(collecte.codes_connus(ancien, {"3": "47.21Z"}), {"1": "56.10A", "3": "47.21Z"})

    def test_annuaire_prioritaire_sur_la_memoire(self):
        # entrepreneur individuel devenu société : il est désormais suivi dans l'annuaire
        ancien = pd.DataFrame({"siret": ["1"], "naf": ["56.10A"], "nomenclature_naf": ["NAFRev2"]})
        self.assertEqual(collecte.codes_connus(ancien, {"1": "47.21Z"}), {"1": "56.10A"})

    def test_premiere_collecte(self):
        self.assertEqual(collecte.codes_connus(None, {}), {})


if __name__ == "__main__":
    unittest.main()
