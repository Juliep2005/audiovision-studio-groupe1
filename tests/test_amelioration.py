"""
Tests de la partie 4B (amélioration) et de nettoyer_voix.
Lancer depuis la racine du dépôt :
    python tests/test_amelioration.py
"""

import hashlib
import os
import sys
import tempfile

import numpy as np
import soundfile as sf

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from moteur_vocal.amelioration import (ErreurAmelioration, ameliorer_voix,  # noqa: E402
                                       mesurer_volume_lufs)

FREQ = 44100
dossier = tempfile.mkdtemp(prefix="test_amelioration_")
reussis = echecs = 0
rng = np.random.default_rng(1)

# Voix de test : une phrase forte puis une phrase faible, avec du contenu
# grave (300 Hz) et de présence (3 kHz)
t = np.arange(10 * FREQ) / FREQ
contenu = np.sin(2 * np.pi * 300 * t) + np.sin(2 * np.pi * 3000 * t)
enveloppe = np.where(t < 5, 0.5, 0.05)
signal = 0.5 * contenu * enveloppe + 0.001 * rng.standard_normal(len(t))
chemin = os.path.join(dossier, "voix_1_repare.wav")
sf.write(chemin, signal, FREQ, subtype="PCM_16")
empreinte = hashlib.md5(open(chemin, "rb").read()).hexdigest()


def verifier(nom, condition, detail=""):
    global reussis, echecs
    if condition:
        print(f"OK     {nom} {detail}")
        reussis += 1
    else:
        print(f"ÉCHEC  {nom} {detail}")
        echecs += 1


def energie(x, f):
    spectre = np.abs(np.fft.rfft(x)) ** 2
    freqs = np.fft.rfftfreq(len(x), 1 / FREQ)
    return 10 * np.log10(spectre[(freqs > f - 5) & (freqs < f + 5)].sum() + 1e-12)


def ecart_fort_faible(x):
    fort = np.sqrt(np.mean(x[FREQ:4 * FREQ] ** 2))
    faible = np.sqrt(np.mean(x[6 * FREQ:9 * FREQ] ** 2))
    return 20 * np.log10(fort / faible)


etapes = []
res = ameliorer_voix(chemin, intensite=100, dossier_sortie=os.path.join(dossier, "sortie"),
                     progression=lambda p, m: etapes.append(p))
sortie, f = sf.read(res["chemin_wav"])

verifier("fichier produit et nommé _propre", res["chemin_wav"].endswith("voix_1_propre.wav"))
verifier("original intact", hashlib.md5(open(chemin, "rb").read()).hexdigest() == empreinte)
verifier("44,1 kHz et même durée", f == FREQ and len(sortie) == len(signal))
verifier("progression de 0 à 100", etapes[0] == 0 and etapes[-1] == 100)

gain_presence = (energie(sortie, 3000) - energie(sortie, 300)) - (energie(signal, 3000) - energie(signal, 300))
verifier("égalisation : plus de présence à 3 kHz", gain_presence > 4, f"(+{gain_presence:.1f} dB)")
avant, apres = ecart_fort_faible(signal), ecart_fort_faible(sortie)
verifier("compression : écart fort/faible réduit", apres < avant - 3, f"({avant:.1f} -> {apres:.1f} dB)")
verifier("normalisation proche de -16 LUFS", abs(res["volume_lufs"] + 16) < 1.5, f"({res['volume_lufs']} LUFS)")
verifier("pas de saturation", np.max(np.abs(sortie)) <= 0.9 + 1e-3)

# Deux voix de volumes différents -> même volume final
sf.write(os.path.join(dossier, "voix_2_repare.wav"), signal * 0.2, FREQ, subtype="PCM_16")
r2 = ameliorer_voix(os.path.join(dossier, "voix_2_repare.wav"), intensite=100,
                    dossier_sortie=os.path.join(dossier, "sortie"))
verifier("les deux voix au même volume", abs(r2["volume_lufs"] - res["volume_lufs"]) < 1.0,
         f"({res['volume_lufs']} / {r2['volume_lufs']} LUFS)")

r0 = ameliorer_voix(chemin, intensite=0, dossier_sortie=os.path.join(dossier, "zero"))
verifier("intensité 0 : seulement la normalisation", r0["traitements"] == ["Normalisation -16 LUFS"],
         str(r0["traitements"]))

for nom, appel, attendu in (
    ("fichier introuvable", lambda: ameliorer_voix(os.path.join(dossier, "absent.wav")), "introuvable"),
    ("intensité invalide", lambda: ameliorer_voix(chemin, intensite=-5), "entre 0 et 100"),
):
    try:
        appel()
        verifier(nom, False, "(aucune erreur levée)")
    except ErreurAmelioration as e:
        verifier(nom, attendu in str(e), f"-> « {e} »")

# Chaîne complète 4A + 4B, si la partie de Kevin est présente
try:
    from moteur_vocal.nettoyage import nettoyer_voix
except ImportError:
    print("—      nettoyer_voix non testée : reparation.py absent (faire git pull)")
else:
    bruite = signal + 0.03 * np.sin(2 * np.pi * 50 * t) + 0.01 * rng.standard_normal(len(t))
    sf.write(os.path.join(dossier, "voix_1.wav"), bruite, FREQ, subtype="PCM_16")
    n = nettoyer_voix(os.path.join(dossier, "voix_1.wav"), intensite=60,
                      dossier_sortie=os.path.join(dossier, "chaine"))
    verifier("nettoyer_voix : fichier final voix_1_propre.wav",
             n["chemin_wav"].endswith("voix_1_propre.wav") and os.path.isfile(n["chemin_wav"]))
    verifier("nettoyer_voix : 4A puis 4B appliquées", len(n["traitements"]) >= 5, str(n["traitements"]))

print(f"\n{reussis} tests réussis, {echecs} en échec")
