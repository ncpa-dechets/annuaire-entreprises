import json
import unittest

import pandas as pd

import bodacc
from bodacc import CLOTURE, LIQUIDATION, OUVERTURE, PLAN, SUIVI, evenement_procedure

AJO, AJP = "Autre jugement et ordonnance", "Autre jugement prononçant"


class ClassementTests(unittest.TestCase):
    def verifier(self, cas):
        for nature, complement, attendu in cas:
            with self.subTest(nature=nature, complement=complement):
                self.assertEqual(evenement_procedure(nature, complement), attendu)

    def test_natures_explicites_inchangees(self):
        self.verifier([
            ("Jugement d'ouverture de liquidation judiciaire", "", LIQUIDATION),
            ("Jugement d'ouverture d'une procédure de redressement judiciaire", "", OUVERTURE),
            ("Jugement de clôture pour insuffisance d'actif", "", CLOTURE),
            ("Jugement de plan de redressement", "", PLAN),
            # une nature explicite n'est jamais remise en cause par le complément
            ("Dépôt de l'état des créances", "Ouvre la procédure de redressement", SUIVI),
            ("Jugement d'interdiction de gérer", "Jugement prononçant la liquidation judiciaire", SUIVI),
        ])

    def test_autre_jugement_classe_d_apres_le_complement(self):
        self.verifier([
            (AJO, "Ouvre la procédure de redressement - Date de cessation des paiements : 14 Décembre 2026", OUVERTURE),
            (AJO, "Ouvre la procédure de sauvegarde - Administrateur : X", OUVERTURE),
            (AJO, "Ouvre les opérations de la liquidation judiciaire simplifiée - Liquidateur : X", LIQUIDATION),
            (AJO, "Ouvre la liquidation judiciaire après résolution du plan de sauvegarde - X", LIQUIDATION),
            (AJO, "Prononce la liquidation judiciaire sur conversion de la procédure de redressement - X", LIQUIDATION),
            (AJP, "Jugement prononçant la liquidation judiciaire simplifiée. Date de cessation", LIQUIDATION),
            (AJO, "Jugement prononçant la résolution du plan et prononçant la liquidation judiciaire. Date", LIQUIDATION),
            (AJO, "Clôture pour insuffisance d'actif - Liquidateur : X", CLOTURE),
            (AJO, "Jugement prononçant la clôture de la procédure de liquidation judiciaire", CLOTURE),
            (AJO, "Clôture la procédure de redressement après arrêté d'un plan - N° RG : 1", CLOTURE),
            (AJO, "Arrête un plan de redressement - Mandataire : X", PLAN),
            (AJO, "Jugement adoptant le plan de sauvegarde. Durée du plan : 10 ans", PLAN),
        ])

    def test_autre_jugement_de_simple_suivi(self):
        self.verifier([
            (AJO, "", SUIVI),
            (AJO, "- Date de cessation des paiements : 1 mars - Liquidateur : X", SUIVI),
            (AJO, "Dépôt de l'état des créances - Prononce la liquidation judiciaire", SUIVI),
            (AJO, "Dépôt de la liste des créances nées après l'ouverture de la procédure de liquidation judiciaire", SUIVI),
            (AJO, "Jugement ordonnant le renouvellement de la période d’observation pour six mois", SUIVI),
            (AJO, "Jugement constatant l’état de confusion des patrimoines, ordonnant la jonction des 2 procédures de redressement", SUIVI),
            (AJO, "Prorogation du délai d'examen de la clôture de la procédure de liquidation judiciaire", SUIVI),
            ("Autre avis de dépôt", "Dépôt de l’état des créances nées avant le jugement d’ouverture", SUIVI),
        ])


class LectureTests(unittest.TestCase):
    def test_annonce_lue_avec_son_complement(self):
        a = bodacc.lire_annonce({"id": "A1", "familleavis": "collective", "typeavis": "annonce", "jugement": json.dumps(
            {"nature": AJO, "date": "2026-12-14", "complementJugement": "Ouvre la procédure de redressement - Mandataire : X"})})
        self.assertEqual(a["evenement"], OUVERTURE)
        self.assertTrue(a["detail"].startswith(AJO + " du 14/12/2026. Ouvre"))


class ReclassementTests(unittest.TestCase):
    def test_annonces_deja_enregistrees(self):
        t = pd.DataFrame([
            ("1", "collective", SUIVI, AJO + " du 30/01/2026. Ouvre les opérations de la liquidation judiciaire - X"),
            ("2", "collective", SUIVI, AJP + ". Jugement prononçant la liquidation judiciaire simplifiée. Date"),
            ("3", "collective", SUIVI, "Dépôt de l'état des créances du 05/11/2026. L'état des créances est déposé"),
            ("4", "collective", PLAN, "Jugement de plan de redressement du 05/11/2026"),
            ("5", "vente", "Vente de fonds", "Autre jugement. Ouvre la procédure de redressement"),
        ], columns=["id", "famille", "evenement", "detail"])
        r = bodacc.reclasser(t)
        self.assertEqual(list(r["evenement"]), [LIQUIDATION, LIQUIDATION, SUIVI, PLAN, "Vente de fonds"])


if __name__ == "__main__":
    unittest.main()
