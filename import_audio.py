"""
AudioVision Studio – Groupe 1, partie 1 : import des conversations audio.

Rôle : recevoir le fichier choisi par l'utilisateur, vérifier qu'il est
valable (format, durée, fréquence, canaux), le lire, puis le convertir en
WAV standard pour la séparation des voix.

Point d'entrée pour l'interface :
    importer_audio(chemin_fichier, dossier_sortie=None, progression=None) -> dict

Ce que la fonction renvoie (un dictionnaire) :
    {
        "chemin_wav":       chemin du WAV converti (mono, 16 bits, 44,1 kHz par défaut),
        "chemin_original":  chemin du fichier choisi par l'utilisateur,
        "format_origine":   "mp3", "wav", "m4a", ...,
        "duree_s":          durée en secondes (float),
        "duree_texte":      durée lisible, ex. "12:34" ou "1:02:05",
        "frequence_origine": fréquence d'origine en Hz,
        "canaux_origine":   nombre de canaux d'origine (1 = mono, 2 = stéréo),
        "frequence":       fréquence du WAV produit en Hz,
        "canaux":          canaux du WAV produit (toujours 1),
        "volume_moyen_db": niveau moyen en dBFS,
        "avertissements":   liste de messages à afficher (ex. fichier long),
    }

En cas de problème, la fonction lève une ErreurImport dont le message est
rédigé pour l'utilisateur, en français. L'interface n'a qu'à l'afficher :

    try:
        infos = importer_audio(chemin)
    except ErreurImport as e:
        afficher_erreur(str(e))

Dépendances : pydub (pip install pydub) et FFmpeg installé sur la machine.
Sous Python 3.13 ou plus, installer aussi : pip install audioop-lts
"""

import math
import os
import shutil

try:
    from pydub import AudioSegment
    from pydub.exceptions import CouldntDecodeError
except ImportError:  # message clair si la bibliothèque manque
    AudioSegment = None
    CouldntDecodeError = Exception


# --- Réglages (à ajuster ensemble si besoin) -------------------------------

FORMATS_ACCEPTES = ("wav", "mp3", "m4a", "flac", "ogg", "aac", "wma")
DUREE_MIN_S = 2                # en dessous : refusé
DUREE_MAX_S = 60 * 60          # au-dessus : refusé (1 heure)
DUREE_LONGUE_S = 20 * 60       # au-dessus : avertissement (traitement long)
TAILLE_MAX_OCTETS = 2 * 1024**3  # 2 Go
SEUIL_SILENCE_DB = -60.0       # plus bas : considéré comme silencieux
FREQUENCE_SORTIE = 44100       # Hz ; la séparation rééchantillonne elle-même
CANAUX_SORTIE = 1              # mono
OCTETS_PAR_ECHANTILLON = 2     # 16 bits


class ErreurImport(Exception):
    """Erreur d'import, avec un message prêt à montrer à l'utilisateur."""


# --- Fonctions utilitaires --------------------------------------------------

def _signaler(progression, pourcentage, message):
    """Appelle la fonction de progression de l'interface, si elle existe."""
    if progression is not None:
        try:
            progression(pourcentage, message)
        except Exception:
            pass  # un souci d'affichage ne doit pas bloquer l'import


def formater_duree(secondes):
    """12.5 -> '0:12', 754 -> '12:34', 3725 -> '1:02:05'."""
    secondes = int(round(secondes))
    h, reste = divmod(secondes, 3600)
    m, s = divmod(reste, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def _verifier_outils():
    if AudioSegment is None:
        raise ErreurImport(
            "La bibliothèque audio n'est pas installée. "
            "Lancez : pip install pydub"
        )
    if shutil.which("ffmpeg") is None:
        raise ErreurImport(
            "FFmpeg est introuvable sur cet ordinateur. "
            "Installez-le pour pouvoir lire les fichiers audio."
        )


def _verifier_fichier(chemin_fichier):
    """Vérifications avant lecture : existence, taille, extension."""
    if not chemin_fichier or not os.path.isfile(chemin_fichier):
        raise ErreurImport("Le fichier est introuvable. Vérifiez qu'il n'a pas été déplacé.")

    taille = os.path.getsize(chemin_fichier)
    if taille == 0:
        raise ErreurImport("Ce fichier est vide.")
    if taille > TAILLE_MAX_OCTETS:
        raise ErreurImport("Ce fichier est trop volumineux (plus de 2 Go).")

    extension = os.path.splitext(chemin_fichier)[1].lower().lstrip(".")
    if extension not in FORMATS_ACCEPTES:
        liste = ", ".join(f.upper() for f in FORMATS_ACCEPTES)
        raise ErreurImport(
            f"Format non pris en charge ({extension.upper() or 'inconnu'}). "
            f"Formats acceptés : {liste}."
        )
    return extension


def lire_audio(chemin_fichier):
    """Lit le fichier et renvoie un AudioSegment, ou lève ErreurImport."""
    try:
        # FFmpeg détecte lui-même le vrai contenu du fichier
        return AudioSegment.from_file(chemin_fichier)
    except Exception:
        raise ErreurImport(
            "Impossible de lire ce fichier. Il est peut-être endommagé "
            "ou ce n'est pas un vrai fichier audio."
        )


def _verifier_contenu(audio):
    """Vérifications après lecture : durée et silence."""
    duree_s = len(audio) / 1000.0
    if duree_s < DUREE_MIN_S:
        raise ErreurImport(f"Ce fichier est trop court (moins de {DUREE_MIN_S} secondes).")
    if duree_s > DUREE_MAX_S:
        raise ErreurImport(
            f"Ce fichier est trop long ({formater_duree(duree_s)}). "
            f"La durée maximale est d'une heure."
        )
    volume = audio.dBFS
    if volume == -math.inf or volume < SEUIL_SILENCE_DB:
        raise ErreurImport("Ce fichier semble silencieux : aucune voix n'a été détectée.")
    return duree_s, volume


# --- Point d'entrée ---------------------------------------------------------

def importer_audio(chemin_fichier, dossier_sortie=None, progression=None,
                   frequence_sortie=FREQUENCE_SORTIE):
    """
    Vérifie, lit et convertit un fichier audio en WAV mono 16 bits.

    Paramètres
        chemin_fichier   : chemin du fichier choisi par l'utilisateur.
        dossier_sortie   : où écrire le WAV (par défaut : dossier
                           « AudioVision_import » à côté du fichier).
        progression      : fonction optionnelle progression(pourcentage, message)
                           appelée pour la barre de progression.
        frequence_sortie : fréquence du WAV produit (44 100 Hz par défaut).

    Renvoie un dictionnaire d'informations (voir en haut du fichier).
    Lève ErreurImport avec un message en français si le fichier ne convient pas.

    Exemple
        infos = importer_audio("C:/Users/Minela/interview.mp3")
        print(infos["chemin_wav"], infos["duree_texte"])
    """
    _signaler(progression, 0, "Vérification du fichier…")
    _verifier_outils()
    extension = _verifier_fichier(chemin_fichier)

    _signaler(progression, 15, "Lecture du fichier…")
    audio = lire_audio(chemin_fichier)

    _signaler(progression, 45, "Analyse du contenu…")
    duree_s, volume = _verifier_contenu(audio)
    frequence_origine = audio.frame_rate
    canaux_origine = audio.channels

    avertissements = []
    if duree_s > DUREE_LONGUE_S:
        avertissements.append(
            f"Fichier long ({formater_duree(duree_s)}) : la séparation des voix "
            f"peut prendre plusieurs minutes."
        )
    if frequence_origine < 16000:
        avertissements.append(
            f"Qualité d'origine faible ({frequence_origine} Hz) : "
            f"le résultat sera limité."
        )
    if canaux_origine > 2:
        avertissements.append(f"{canaux_origine} canaux détectés : ils ont été mélangés en mono.")

    _signaler(progression, 60, "Conversion en WAV…")
    audio = (audio.set_channels(CANAUX_SORTIE)
                  .set_frame_rate(frequence_sortie)
                  .set_sample_width(OCTETS_PAR_ECHANTILLON))

    if dossier_sortie is None:
        dossier_sortie = os.path.join(os.path.dirname(os.path.abspath(chemin_fichier)),
                                      "AudioVision_import")
    try:
        os.makedirs(dossier_sortie, exist_ok=True)
        nom = os.path.splitext(os.path.basename(chemin_fichier))[0]
        chemin_wav = os.path.join(dossier_sortie, f"{nom}_import.wav")
        audio.export(chemin_wav, format="wav")
    except OSError:
        raise ErreurImport(
            "Impossible d'enregistrer le fichier converti. "
            "Vérifiez qu'il reste de la place sur le disque."
        )

    _signaler(progression, 100, "Import terminé")
    return {
        "chemin_wav": os.path.abspath(chemin_wav),
        "chemin_original": os.path.abspath(chemin_fichier),
        "format_origine": extension,
        "duree_s": round(duree_s, 2),
        "duree_texte": formater_duree(duree_s),
        "frequence_origine": frequence_origine,
        "canaux_origine": canaux_origine,
        "frequence": frequence_sortie,
        "canaux": CANAUX_SORTIE,
        "volume_moyen_db": round(volume, 1),
        "avertissements": avertissements,
    }


if __name__ == "__main__":
    # Essai rapide : python import_audio.py mon_fichier.mp3
    import sys
    if len(sys.argv) < 2:
        print("Utilisation : python import_audio.py <fichier_audio>")
        sys.exit(1)
    try:
        resultat = importer_audio(sys.argv[1],
                                  progression=lambda p, m: print(f"[{p:3d} %] {m}"))
        for cle, valeur in resultat.items():
            print(f"{cle:18} : {valeur}")
    except ErreurImport as e:
        print("Erreur :", e)
        sys.exit(2)
