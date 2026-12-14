"""
Tests de la partie 6 (intégration). Lancer depuis la racine du dépôt :
    python tests/test_chaine.py

1. Avec de FAUSSES fonctions : vérifie l'enchaînement, la progression,
   les erreurs et le manifeste pour le groupe 2, sans aucun modèle.
2. Avec les VRAIES parties présentes dans le dépôt : vérifie qu'elles
   respectent le contrat (noms de fonctions et paramètres).
"""

import json
import os
import shutil
import sys
import tempfile

import numpy as np
import soundfile as sf

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from moteur_vocal.chaine import (ErreurChaine, ecrire_manifeste,  # noqa: E402
                                 lire_manifeste, pistes_pour_montage,
                                 traiter_enregistrement, verifier_contrat)

FREQ = 44100
dossier = tempfile.mkdtemp(prefix="test_chaine_")
reussis = echecs = 0


def verifier(nom, condition, detail=""):
    global reussis, echecs
    print(("OK     " if condition else "ÉCHEC  ") + nom + (f" {detail}" if detail else ""))
    if condition:
        reussis += 1
    else:
        echecs += 1


def ecrire_wav(chemin, secondes=3, f=220):
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    t = np.arange(int(secondes * FREQ)) / FREQ
    sf.write(chemin, 0.3 * np.sin(2 * np.pi * f * t), FREQ, subtype="PCM_16")
    return chemin


def faux_import(chemin, dossier_sortie=None, progression=None):
    progression(100, "ok")
    return {"chemin_wav": ecrire_wav(os.path.join(dossier_sortie, "import.wav")),
            "chemin_original": chemin}


def fausse_separation(chemin, dossier_sortie=None, progression=None):
    progression(100, "ok")
    return {"voix_1": ecrire_wav(os.path.join(dossier_sortie, "voix_1.wav"), f=200),
            "voix_2": ecrire_wav(os.path.join(dossier_sortie, "voix_2.wav"), f=330)}


def faux_nettoyage(chemin, intensite, options=None, dossier_sortie=None, progression=None):
    progression(100, "ok")
    nom = os.path.splitext(os.path.basename(chemin))[0] + "_propre.wav"
    return {"chemin_wav": ecrire_wav(os.path.join(dossier_sortie, nom))}


FAUSSES = {"importer": faux_import, "separer": fausse_separation, "nettoyer": faux_nettoyage}
source = os.path.join(dossier, "interview.mp3")
open(source, "wb").close()

# --- 1. Enchaînement avec de fausses fonctions -------------------------------
etapes = []
res = traiter_enregistrement(source, intensite=60, dossier_projet=os.path.join(dossier, "projet"),
                             progression=lambda p, m: etapes.append(p), fonctions=FAUSSES)
verifier("enchaînement complet", set(res) >= {"import", "separation", "nettoyage", "pistes", "manifeste"})
verifier("progression croissante de 0 à 100",
         etapes == sorted(etapes) and etapes[-1] == 100, str(etapes))
verifier("deux pistes pour le groupe 2", [p["nom"] for p in res["pistes"]] == ["Voix 1", "Voix 2"])
p1 = res["pistes"][0]
verifier("fiche de piste complète (contrat 7.1)",
         p1["frequence"] == 44100 and p1["canaux"] == 1 and abs(p1["duree_s"] - 3) < 0.01
         and p1["chemin"].endswith("voix_1_propre.wav"), str(p1))

with open(res["manifeste"], encoding="utf-8") as f:
    manifeste = json.load(f)
verifier("manifeste : chemins relatifs",
         not os.path.isabs(manifeste["pistes"][0]["chemin"]), manifeste["pistes"][0]["chemin"])

# Projet déplacé : le groupe 2 doit toujours retrouver les pistes
deplace = os.path.join(dossier, "projet_deplace")
shutil.move(os.path.join(dossier, "projet"), deplace)
lues = lire_manifeste(os.path.join(deplace, "pistes_groupe1.json"))
verifier("lire_manifeste après déplacement du projet",
         len(lues) == 2 and all(os.path.isfile(p["chemin"]) for p in lues))

# --- Erreurs -----------------------------------------------------------------
class ErreurSeparation(Exception):
    pass


def separation_en_echec(chemin, dossier_sortie=None, progression=None):
    raise ErreurSeparation("Mémoire insuffisante pour séparer ce fichier.")


def separation_vide(chemin, dossier_sortie=None, progression=None):
    os.makedirs(dossier_sortie, exist_ok=True)
    vide = os.path.join(dossier_sortie, "voix_1.wav")
    open(vide, "wb").close()
    return {"voix_1": vide, "voix_2": vide}


for nom, separation, attendu in (
    ("message d'une partie transmis tel quel", separation_en_echec, "Mémoire insuffisante"),
    ("fichier vide détecté entre deux parties", separation_vide, "vide"),
):
    try:
        traiter_enregistrement(source, dossier_projet=os.path.join(dossier, nom.replace(" ", "_")),
                               fonctions={**FAUSSES, "separer": separation})
        verifier(nom, False, "(aucune erreur levée)")
    except ErreurChaine as e:
        verifier(nom, attendu in str(e), f"-> « {e} »")

try:
    pistes_pour_montage({})
    verifier("pistes demandées avant nettoyage", False)
except ErreurChaine as e:
    verifier("pistes demandées avant nettoyage", "pas encore" in str(e), f"-> « {e} »")

chemin_json = ecrire_manifeste(lues, os.path.join(dossier, "autre"))
verifier("ecrire_manifeste vers un autre dossier", os.path.isfile(chemin_json))

# --- 2. Contrat des vraies parties présentes dans le dépôt -------------------
print("\nContrat des parties présentes dans le dépôt :")
for cle, etat in verifier_contrat().items():
    if "absente" in etat["message"]:
        print(f"—      {cle} : {etat['message']}")
    else:
        verifier(f"contrat {cle}", etat["ok"], f"({etat['message']})")

print(f"\n{reussis} tests réussis, {echecs} en échec")
