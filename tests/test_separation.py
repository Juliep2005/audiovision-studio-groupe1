"""
Tests de la partie séparation. Lancer depuis la racine du dépôt :
    python tests/test_separation.py

Ces tests utilisent un FAUX modèle, pour vérifier le découpage, la remise
en ordre des voix, le recollage et les fichiers produits sans rien
télécharger. Pour un essai avec le vrai modèle :
    python -m moteur_vocal.separation mon_fichier_import.wav
"""

import os
import sys
import tempfile

import numpy as np
import soundfile as sf

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from moteur_vocal.separation import ErreurSeparation, separer_voix  # noqa: E402

FREQ = 44100
dossier = tempfile.mkdtemp(prefix="test_separation_")
reussis = echecs = 0

# Deux « voix » de test : deux sons purs de hauteurs différentes
t = np.arange(int(30 * FREQ)) / FREQ
voix_a = 0.4 * np.sin(2 * np.pi * 200 * t)
voix_b = 0.4 * np.sin(2 * np.pi * 330 * t)
chemin_melange = os.path.join(dossier, "melange_import.wav")
sf.write(chemin_melange, (voix_a + voix_b) / 2, FREQ, subtype="PCM_16")


class FauxModele:
    """Renvoie les deux voix connues, en inversant l'ordre un morceau sur deux,
    comme peut le faire un vrai modèle."""

    def __init__(self):
        self.appels = 0
        t16 = np.arange(int(30 * 16000)) / 16000
        self.a = 0.4 * np.sin(2 * np.pi * 200 * t16)
        self.b = 0.4 * np.sin(2 * np.pi * 330 * t16)
        self.position = 0

    def __call__(self, entree):
        import torch
        n = entree.shape[-1]
        debut = self.position
        a, b = self.a[debut:debut + n], self.b[debut:debut + n]
        self.position += int(7 * 16000)          # pas = morceau - chevauchement
        sortie = np.stack([b, a] if self.appels % 2 else [a, b])
        self.appels += 1
        return torch.from_numpy(sortie.astype(np.float32)).unsqueeze(0)


def verifier(nom, condition, detail=""):
    global reussis, echecs
    if condition:
        print(f"OK     {nom}")
        reussis += 1
    else:
        print(f"ÉCHEC  {nom} {detail}")
        echecs += 1


etapes = []
modele = FauxModele()
res = separer_voix(chemin_melange, dossier_sortie=os.path.join(dossier, "sortie"),
                   progression=lambda p, m: etapes.append((p, m)), modele=modele)

verifier("deux fichiers produits", os.path.isfile(res["voix_1"]) and os.path.isfile(res["voix_2"]))
v1, f1 = sf.read(res["voix_1"])
v2, _ = sf.read(res["voix_2"])
verifier("fréquence de sortie 44,1 kHz", f1 == 44100 and res["frequence"] == 44100)
verifier("durée conservée", abs(len(v1) / f1 - 30) < 0.05, f"({len(v1) / f1:.2f} s)")
verifier("plusieurs morceaux traités", modele.appels >= 4, f"({modele.appels})")
verifier("progression de 0 à 100", etapes[0][0] == 0 and etapes[-1][0] == 100)


def correlation(x, y):
    n = min(len(x), len(y))
    return abs(np.corrcoef(x[:n], y[:n])[0, 1])


# Chaque piste doit rester la même voix du début à la fin, malgré les inversions
fin = slice(len(v1) - 5 * FREQ, len(v1))
verifier("voix 1 cohérente du début à la fin",
         correlation(v1[fin], voix_a[fin]) > 0.95 or correlation(v1[fin], voix_b[fin]) > 0.95)
meme_voix_debut = correlation(v1[:5 * FREQ], voix_a[:5 * FREQ]) > 0.95
meme_voix_fin = correlation(v1[fin], voix_a[fin]) > 0.95
verifier("pas d'inversion des voix entre morceaux", meme_voix_debut == meme_voix_fin)

try:
    separer_voix(os.path.join(dossier, "absent.wav"), modele=FauxModele())
    verifier("fichier introuvable", False, "(aucune erreur levée)")
except ErreurSeparation as e:
    verifier("fichier introuvable -> « " + str(e) + " »", "introuvable" in str(e))

print(f"\n{reussis} tests réussis, {echecs} en échec")
