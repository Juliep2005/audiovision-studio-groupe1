"""
Tests de la partie import. Lancer : python test_import_audio.py
Crée des fichiers d'essai dans un dossier temporaire, puis vérifie
que chaque cas donne le bon résultat ou le bon message d'erreur.
"""

import os
import tempfile

from pydub import AudioSegment
from pydub.generators import Sine, WhiteNoise

from import_audio import ErreurImport, importer_audio

dossier = tempfile.mkdtemp(prefix="test_import_")
reussis = 0
echecs = 0


def chemin(nom):
    return os.path.join(dossier, nom)


def voix_simulee(secondes, frequence=44100, canaux=2):
    son = Sine(220).to_audio_segment(duration=secondes * 1000).apply_gain(-12)
    son = son.overlay(WhiteNoise().to_audio_segment(duration=secondes * 1000).apply_gain(-35))
    return son.set_frame_rate(frequence).set_channels(canaux)


def verifier(nom_test, fonction, erreur_attendue=None):
    global reussis, echecs
    try:
        resultat = fonction()
        if erreur_attendue:
            print(f"ÉCHEC  {nom_test} : une erreur était attendue")
            echecs += 1
        else:
            print(f"OK     {nom_test}")
            reussis += 1
        return resultat
    except ErreurImport as e:
        if erreur_attendue and erreur_attendue in str(e):
            print(f"OK     {nom_test} -> « {e} »")
            reussis += 1
        else:
            print(f"ÉCHEC  {nom_test} : {e}")
            echecs += 1


# 1. Fichiers valides dans plusieurs formats
voix = voix_simulee(30)
for fmt, extension in (("wav", "wav"), ("mp3", "mp3"), ("ipod", "m4a"), ("flac", "flac"), ("ogg", "ogg")):
    voix.export(chemin(f"essai.{extension}"), format=fmt)
    etapes = []
    infos = verifier(f"import {extension.upper()}",
                     lambda: importer_audio(chemin(f"essai.{extension}"),
                                            progression=lambda p, m: etapes.append(p)))
    if infos:
        wav = AudioSegment.from_wav(infos["chemin_wav"])
        assert wav.channels == 1 and wav.frame_rate == 44100 and wav.sample_width == 2
        assert abs(infos["duree_s"] - 30) < 0.5, infos["duree_s"]
        assert infos["canaux_origine"] == 2 and etapes[0] == 0 and etapes[-1] == 100

# 2. Cas refusés
open(chemin("vide.wav"), "wb").close()
verifier("fichier vide", lambda: importer_audio(chemin("vide.wav")), "vide")
verifier("fichier introuvable", lambda: importer_audio(chemin("absent.wav")), "introuvable")

with open(chemin("notes.txt"), "w") as f:
    f.write("pas de l'audio")
verifier("mauvais format", lambda: importer_audio(chemin("notes.txt")), "Format non pris en charge")

with open(chemin("faux.mp3"), "wb") as f:
    f.write(os.urandom(5000))
verifier("fichier corrompu", lambda: importer_audio(chemin("faux.mp3")), "Impossible de lire")

voix_simulee(1).export(chemin("court.wav"), format="wav")
verifier("trop court", lambda: importer_audio(chemin("court.wav")), "trop court")

AudioSegment.silent(duration=10000).export(chemin("silence.wav"), format="wav")
verifier("fichier silencieux", lambda: importer_audio(chemin("silence.wav")), "silencieux")

# 3. Avertissement pour une faible qualité
voix_simulee(10, frequence=8000, canaux=1).export(chemin("telephone.wav"), format="wav")
infos = verifier("qualité faible (8 kHz)", lambda: importer_audio(chemin("telephone.wav")))
if infos:
    assert infos["avertissements"], "avertissement attendu"
    print("       ->", infos["avertissements"][0])

print(f"\n{reussis} tests réussis, {echecs} en échec")
