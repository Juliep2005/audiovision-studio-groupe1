"""
Tests de la partie 4A (réparation). Lancer depuis la racine du dépôt :
    python tests/test_reparation.py

Fabrique une fausse voix (sons hachés comme des phrases) mélangée à du
souffle, un ronflement 50 Hz et des vibrations à 20 Hz, puis vérifie que
chaque défaut est bien réduit et que l'original n'est pas modifié.
"""

import hashlib
import os
import sys
import tempfile

import numpy as np
import soundfile as sf

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from moteur_vocal.reparation import ErreurReparation, reparer_voix  # noqa: E402

FREQ = 44100
DUREE = 12
dossier = tempfile.mkdtemp(prefix="test_reparation_")
reussis = echecs = 0
rng = np.random.default_rng(0)

t = np.arange(DUREE * FREQ) / FREQ
# « Phrases » : 1,5 s de parole, 1 s de silence
parole = ((t % 2.5) < 1.5).astype(float)
voix = 0.3 * parole * (np.sin(2 * np.pi * 220 * t) + 0.5 * np.sin(2 * np.pi * 440 * t))
souffle = 0.02 * rng.standard_normal(len(t))
ronflement = 0.05 * np.sin(2 * np.pi * 50 * t)
vibration = 0.05 * np.sin(2 * np.pi * 20 * t)
chemin = os.path.join(dossier, "voix_1.wav")
sf.write(chemin, voix + souffle + ronflement + vibration, FREQ, subtype="PCM_16")
empreinte = hashlib.md5(open(chemin, "rb").read()).hexdigest()


def verifier(nom, condition, detail=""):
    global reussis, echecs
    if condition:
        print(f"OK     {nom} {detail}")
        reussis += 1
    else:
        print(f"ÉCHEC  {nom} {detail}")
        echecs += 1


def energie_autour(signal, frequence):
    spectre = np.abs(np.fft.rfft(signal)) ** 2
    freqs = np.fft.rfftfreq(len(signal), 1 / FREQ)
    bande = (freqs > frequence - 2) & (freqs < frequence + 2)
    return 10 * np.log10(spectre[bande].sum() + 1e-12)


etapes = []
res = reparer_voix(chemin, intensite=80, dossier_sortie=os.path.join(dossier, "sortie"),
                   progression=lambda p, m: etapes.append(p))
sortie, f = sf.read(res["chemin_wav"])
entree, _ = sf.read(chemin)

verifier("fichier produit", os.path.isfile(res["chemin_wav"]))
verifier("original intact", hashlib.md5(open(chemin, "rb").read()).hexdigest() == empreinte)
verifier("même durée et fréquence", f == FREQ and len(sortie) == len(entree))
verifier("progression de 0 à 100", etapes[0] == 0 and etapes[-1] == 100)
verifier("3 traitements appliqués", len(res["traitements"]) == 3, str(res["traitements"]))

baisse_50 = energie_autour(entree, 50) - energie_autour(sortie, 50)
verifier("ronflement 50 Hz réduit", baisse_50 > 20, f"(-{baisse_50:.0f} dB)")
baisse_20 = energie_autour(entree, 20) - energie_autour(sortie, 20)
verifier("vibrations 20 Hz réduites", baisse_20 > 20, f"(-{baisse_20:.0f} dB)")
verifier("bruit de fond réduit", res["bruit_apres_db"] < res["bruit_avant_db"] - 6,
         f"({res['bruit_avant_db']} -> {res['bruit_apres_db']} dBFS)")
perte_voix = energie_autour(entree, 220) - energie_autour(sortie, 220)
verifier("voix conservée", perte_voix < 3, f"(-{perte_voix:.1f} dB à 220 Hz)")

res0 = reparer_voix(chemin, intensite=0, dossier_sortie=os.path.join(dossier, "zero"))
verifier("intensité 0 : pas de réduction de bruit",
         not any("bruit" in tr.lower() for tr in res0["traitements"]))

for nom, appel, attendu in (
    ("fichier introuvable", lambda: reparer_voix(os.path.join(dossier, "absent.wav")), "introuvable"),
    ("intensité invalide", lambda: reparer_voix(chemin, intensite=150), "entre 0 et 100"),
):
    try:
        appel()
        verifier(nom, False, "(aucune erreur levée)")
    except ErreurReparation as e:
        verifier(nom, attendu in str(e), f"-> « {e} »")

print(f"\n{reussis} tests réussis, {echecs} en échec")

