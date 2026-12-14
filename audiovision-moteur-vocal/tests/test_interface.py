"""
Test de l'interface sans affichage, avec de FAUSSES fonctions qui imitent
les autres parties (aucun modèle à télécharger). Vérifie tout le parcours :
import → séparation → nettoyage → avant/après → export → envoi au montage.

Lancer depuis la racine du dépôt :
    python tests/test_interface.py
"""

import os
import sys
import tempfile
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np  # noqa: E402
import soundfile as sf  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from interface.fenetre import FenetreMoteurVocal  # noqa: E402
from interface.theme import FEUILLE_STYLE  # noqa: E402

FREQ = 44100
dossier = tempfile.mkdtemp(prefix="test_interface_")
reussis = echecs = 0


def ecrire(nom, frequence_son):
    t = np.arange(3 * FREQ) / FREQ
    chemin = os.path.join(dossier, nom)
    sf.write(chemin, 0.3 * np.sin(2 * np.pi * frequence_son * t), FREQ, subtype="PCM_16")
    return chemin


# --- Fausses parties, qui respectent le contrat -----------------------------
def faux_import(chemin, progression=None):
    progression(50, "Lecture…")
    if chemin.endswith(".txt"):
        raise type("ErreurImport", (Exception,), {})("Format non pris en charge (TXT).")
    return {"chemin_wav": ecrire("import.wav", 220), "chemin_original": chemin,
            "format_origine": "mp3", "duree_s": 3.0, "duree_texte": "0:03",
            "frequence_origine": 48000, "canaux_origine": 2, "frequence": 44100,
            "canaux": 1, "volume_moyen_db": -20.0, "avertissements": []}


def fausse_separation(chemin, progression=None):
    progression(50, "Séparation du segment 1/2")
    return {"voix_1": ecrire("voix_1.wav", 200), "voix_2": ecrire("voix_2.wav", 330),
            "frequence": 44100, "duree_s": 3.0, "temps_traitement_s": 0.1}


def faux_nettoyage(chemin, intensite, options=None, dossier_sortie=None, progression=None):
    progression(50, "Réduction du bruit…")
    os.makedirs(dossier_sortie, exist_ok=True)
    nom = os.path.splitext(os.path.basename(chemin))[0] + "_propre.wav"
    sortie = os.path.join(dossier_sortie, nom)
    data, f = sf.read(chemin)
    sf.write(sortie, data * 0.8, f, subtype="PCM_16")
    return {"chemin_wav": sortie, "chemin_original": chemin, "frequence": 44100,
            "duree_s": 3.0, "traitements": ["test"], "bruit_avant_db": -40.0,
            "bruit_apres_db": -60.0, "volume_lufs": -16.0}


def attendre(fenetre, delai=10):
    application = QApplication.instance()
    fin = time.time() + delai
    while time.time() < fin:
        application.processEvents()
        if not fenetre.occupe():
            for _ in range(5):
                application.processEvents()
            return True
        time.sleep(0.02)
    return False


def verifier(nom, condition, detail=""):
    global reussis, echecs
    print(("OK     " if condition else "ÉCHEC  ") + nom + (f" {detail}" if detail else ""))
    if condition:
        reussis += 1
    else:
        echecs += 1


application = QApplication(sys.argv)
application.setStyleSheet(FEUILLE_STYLE)
fenetre = FenetreMoteurVocal(fonctions={"importer": faux_import,
                                        "separer": fausse_separation,
                                        "nettoyer": faux_nettoyage})
fenetre.dossier_export = os.path.join(dossier, "export")
fenetre.resize(1320, 900)
fenetre.show()
application.processEvents()

verifier("au départ, Séparer est grisé", not fenetre.bouton_separer.isEnabled())
verifier("au départ, Exporter est grisé", not fenetre.bouton_exporter.isEnabled())

fenetre.importer(os.path.join(dossier, "notes.txt"))
attendre(fenetre)
verifier("erreur d'import affichée en français",
         fenetre.bandeau.isVisible() and "Format non pris en charge" in fenetre.bandeau_texte.text())

fenetre.importer(os.path.join(dossier, "interview.mp3"))
attendre(fenetre)
verifier("import : fiche remplie", fenetre.infos_labels["duree"].text() == "0:03"
         and fenetre.infos_labels["canaux"].text() == "Stéréo")
verifier("import : Séparer devient actif", fenetre.bouton_separer.isEnabled())

fenetre.separer()
attendre(fenetre)
verifier("séparation : deux pistes chargées",
         all(p.chemin and p.onde.enveloppe for p in fenetre.pistes.values()))
verifier("séparation : « Après » grisé tant qu'on n'a pas nettoyé", not fenetre.bouton_apres.isEnabled())
verifier("séparation : Nettoyer actif", fenetre.bouton_nettoyer.isEnabled())

fenetre.curseur.setValue(75)
fenetre.nettoyer()
attendre(fenetre)
verifier("nettoyage : pistes « Après » chargées",
         fenetre.mode == "apres" and fenetre.pistes["voix_1"].chemin.endswith("voix_1_propre.wav"))
verifier("nettoyage : bruit affiché", "-40 → -60 dB" in fenetre.statut_nettoyage.text(),
         fenetre.statut_nettoyage.text())
verifier("nettoyage : bouton Appliquer grisé tant que rien ne change",
         not fenetre.bouton_nettoyer.isEnabled())
fenetre.curseur.setValue(40)
verifier("réglage modifié : Appliquer redevient actif", fenetre.bouton_nettoyer.isEnabled())
fenetre.curseur.setValue(75)

fenetre.changer_mode("avant")
verifier("Avant : on réécoute les voix séparées",
         fenetre.pistes["voix_1"].chemin.endswith(os.sep + "voix_1.wav"))
fenetre.changer_mode("apres")

recu = []
fenetre.pistes_pretes.connect(recu.append)
fenetre.envoyer_au_montage()
verifier("envoi au montage : signal pistes_pretes émis",
         recu and recu[0]["voix_1"].endswith("voix_1_propre.wav"))

fenetre.exporter()
attendre(fenetre)
verifier("export WAV : fichiers créés",
         os.path.isfile(os.path.join(dossier, "export", "voix_1.wav"))
         and os.path.isfile(os.path.join(dossier, "export", "voix_2.wav")))
verifier("étape Exporter cochée", fenetre.exporte)

fenetre.grab().save(os.path.join(dossier, "capture.png"))
print(f"\nCapture d'écran : {os.path.join(dossier, 'capture.png')}")
print(f"{reussis} tests réussis, {echecs} en échec")
fenetre.fermer_proprement()
