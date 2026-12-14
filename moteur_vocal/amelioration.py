"""
AudioVision Studio – Groupe 1, partie 4B : amélioration de la voix.

Rôle : prendre la piste déjà réparée par la partie 4A (moteur_vocal.reparation)
et la rendre claire et agréable, en trois étapes :
    1. l'égalisation : moins de « boue » vers 300 Hz, plus de présence
       vers 3 kHz, un peu d'air dans les aigus ;
    2. la compression : rapproche les passages forts et faibles ;
    3. la normalisation : volume final standard (-16 LUFS), identique pour
       les deux voix, sans dépasser -1 dBFS.

En une phrase : « Kevin passe l'aspirateur, moi je fais la déco : je rends
la voix claire, régulière et au bon volume. »

Point d'entrée :
    ameliorer_voix(chemin_wav, intensite=60, options=None,
                   dossier_sortie=None, progression=None) -> dict

Ce que la fonction renvoie (un dictionnaire) :
    {
        "chemin_wav":      chemin du WAV amélioré (<nom>_propre.wav, 44,1 kHz),
        "chemin_original": chemin du WAV reçu (jamais modifié),
        "frequence":       fréquence en Hz (44 100),
        "duree_s":         durée en secondes,
        "traitements":     liste des traitements appliqués,
        "volume_lufs":     volume final mesuré (LUFS),
    }

`intensite` (0 à 100) règle la force de l'égalisation et de la compression.
À 0, la voix n'est pas colorée ; seule la normalisation du volume s'applique.

`options` (tout activé par défaut) :
    {"egalisation": True, "compression": True, "normalisation": True}

En cas de problème, la fonction lève une ErreurAmelioration dont le message
est rédigé pour l'utilisateur, en français.

Comment ça s'emboîte :
    r = reparer_voix(voix["voix_1"], intensite=60)          # partie 4A
    a = ameliorer_voix(r["chemin_wav"], intensite=60)       # partie 4B (ce fichier)
L'interface, elle, appelle simplement nettoyer_voix (moteur_vocal/nettoyage.py),
qui enchaîne les deux.

Ce module n'importe rien des autres parties : il peut être poussé sur Git seul.
Dépendances : voir requirements-amelioration.txt.
"""

import math
import os

import numpy as np

# --- Réglages (à ajuster ensemble si besoin) -------------------------------

FREQUENCE_SORTIE = 44100        # Hz, fréquence attendue par le groupe 2
VOLUME_CIBLE_LUFS = -16.0       # standard voix (podcast, vidéo en ligne)
CRETE_MAX_DB = -1.0             # jamais au-dessus de -1 dBFS
# Égalisation à intensité 100 : (type, fréquence Hz, gain dB, Q)
EGALISEUR = (
    ("cloche", 300, -3.0, 1.0),     # enlève le côté sourd / « boueux »
    ("cloche", 3000, +4.0, 1.0),    # présence : la voix devient plus nette
    ("plateau_aigu", 10000, +2.0, 0.7),  # un peu d'air
)
SEUIL_COMPRESSION_DB = -24.0    # au-dessus, le volume est réduit
TAUX_MAX = 4.0                  # taux de compression à intensité 100
TEMPS_DETECTION_S = 0.010       # rapidité de la mesure du volume
TEMPS_LISSAGE_S = 0.080         # douceur des changements de volume
OPTIONS_PAR_DEFAUT = {"egalisation": True, "compression": True, "normalisation": True}


class ErreurAmelioration(Exception):
    """Erreur d'amélioration, avec un message prêt à montrer à l'utilisateur."""


# --- Fonctions utilitaires --------------------------------------------------

def _signaler(progression, pourcentage, message):
    """Appelle la fonction de progression de l'interface, si elle existe."""
    if progression is not None:
        try:
            progression(int(pourcentage), message)
        except Exception:
            pass


def _biquad(type_filtre, f0, gain_db, q, fs):
    """Coefficients d'un filtre d'égalisation (formules RBJ classiques)."""
    a_lin = 10 ** (gain_db / 40)
    w0 = 2 * math.pi * f0 / fs
    alpha = math.sin(w0) / (2 * q)
    cos_w0 = math.cos(w0)
    if type_filtre == "cloche":
        b = [1 + alpha * a_lin, -2 * cos_w0, 1 - alpha * a_lin]
        a = [1 + alpha / a_lin, -2 * cos_w0, 1 - alpha / a_lin]
    else:  # plateau_aigu
        racine = 2 * math.sqrt(a_lin) * alpha
        b = [a_lin * ((a_lin + 1) + (a_lin - 1) * cos_w0 + racine),
             -2 * a_lin * ((a_lin - 1) + (a_lin + 1) * cos_w0),
             a_lin * ((a_lin + 1) + (a_lin - 1) * cos_w0 - racine)]
        a = [(a_lin + 1) - (a_lin - 1) * cos_w0 + racine,
             2 * ((a_lin - 1) - (a_lin + 1) * cos_w0),
             (a_lin + 1) - (a_lin - 1) * cos_w0 - racine]
    return np.array(b) / a[0], np.array(a) / a[0]


def egaliser(signal, fs, intensite):
    """Applique l'égaliseur, dosé par l'intensité (0 à 100)."""
    from scipy.signal import lfilter
    dose = intensite / 100.0
    for type_filtre, f0, gain, q in EGALISEUR:
        if f0 < fs / 2 * 0.9 and dose > 0:
            b, a = _biquad(type_filtre, f0, gain * dose, q, fs)
            signal = lfilter(b, a, signal)
    return signal


def _lissage(x, temps_s, fs):
    """Moyenne glissante exponentielle (filtre à un pôle)."""
    from scipy.signal import lfilter
    coef = math.exp(-1.0 / max(1.0, temps_s * fs))
    return lfilter([1 - coef], [1, -coef], x)


def compresser(signal, fs, intensite):
    """Réduit l'écart entre passages forts et faibles."""
    taux = 1.0 + (TAUX_MAX - 1.0) * intensite / 100.0
    if taux <= 1.0:
        return signal
    puissance = _lissage(signal ** 2, TEMPS_DETECTION_S, fs)
    niveau_db = 10 * np.log10(np.maximum(puissance, 1e-12))
    depassement = np.maximum(niveau_db - SEUIL_COMPRESSION_DB, 0.0)
    reduction_db = depassement * (1.0 - 1.0 / taux)
    reduction_db = _lissage(reduction_db, TEMPS_LISSAGE_S, fs)
    return signal * 10 ** (-reduction_db / 20)


def mesurer_volume_lufs(signal, fs):
    """Volume perçu en LUFS (pyloudnorm si présent, sinon approximation RMS)."""
    try:
        import pyloudnorm as pyln
        valeur = pyln.Meter(fs).integrated_loudness(signal)
        if np.isfinite(valeur):
            return float(valeur)
    except Exception:
        pass
    rms = float(np.sqrt(np.mean(signal ** 2))) if signal.size else 0.0
    return 20 * math.log10(rms) - 0.7 if rms > 1e-10 else -120.0


def normaliser(signal, fs):
    """Met le volume à VOLUME_CIBLE_LUFS sans dépasser CRETE_MAX_DB."""
    volume = mesurer_volume_lufs(signal, fs)
    if volume > -100:
        signal = signal * 10 ** ((VOLUME_CIBLE_LUFS - volume) / 20)
    crete_max = 10 ** (CRETE_MAX_DB / 20)
    crete = float(np.max(np.abs(signal))) if signal.size else 0.0
    if crete > crete_max:
        signal = signal * (crete_max / crete)
    return signal


# --- Point d'entrée ---------------------------------------------------------

def ameliorer_voix(chemin_wav, intensite=60, options=None, dossier_sortie=None,
                   progression=None):
    """
    Égalise, compresse et normalise une piste de voix.

    Paramètres
        chemin_wav     : piste réparée (clé "chemin_wav" de reparer_voix).
        intensite      : 0 à 100, force de l'égalisation et de la compression.
        options        : dict pour activer/désactiver "egalisation",
                         "compression" et "normalisation".
        dossier_sortie : où écrire le WAV (par défaut : même dossier que la piste).
        progression    : fonction optionnelle progression(pourcentage, message).

    Renvoie un dictionnaire (voir en haut du fichier).
    Lève ErreurAmelioration avec un message en français en cas de problème.

    Exemple
        a = ameliorer_voix("C:/.../voix_1_repare.wav", intensite=60)
        print(a["chemin_wav"], a["volume_lufs"])
    """
    _signaler(progression, 0, "Préparation de l'amélioration…")

    if not chemin_wav or not os.path.isfile(chemin_wav):
        raise ErreurAmelioration("La piste à améliorer est introuvable. Relancez le nettoyage.")
    try:
        intensite = float(intensite)
    except (TypeError, ValueError):
        raise ErreurAmelioration("L'intensité doit être un nombre entre 0 et 100.")
    if not 0 <= intensite <= 100:
        raise ErreurAmelioration("L'intensité doit être comprise entre 0 et 100.")

    reglages = dict(OPTIONS_PAR_DEFAUT)
    if options:
        reglages.update({k: bool(v) for k, v in options.items() if k in reglages})

    try:
        import soundfile as sf
    except ImportError:
        raise ErreurAmelioration(
            "Les bibliothèques d'amélioration ne sont pas installées. "
            "Lancez : pip install -r requirements-amelioration.txt"
        )
    try:
        signal, fs = sf.read(chemin_wav, dtype="float64", always_2d=False)
    except Exception:
        raise ErreurAmelioration("Impossible de lire la piste à améliorer.")
    if signal.ndim > 1:
        signal = signal.mean(axis=1)
    if len(signal) < fs * 0.5:
        raise ErreurAmelioration("La piste est trop courte pour être améliorée.")

    traitements = []
    try:
        if fs != FREQUENCE_SORTIE:
            from scipy.signal import resample_poly
            pgcd = math.gcd(int(fs), FREQUENCE_SORTIE)
            signal = resample_poly(signal, FREQUENCE_SORTIE // pgcd, int(fs) // pgcd)
            fs = FREQUENCE_SORTIE

        if reglages["egalisation"] and intensite > 0:
            _signaler(progression, 20, "Égalisation de la voix…")
            signal = egaliser(signal, fs, intensite)
            traitements.append(f"Égalisation ({int(intensite)} %)")

        if reglages["compression"] and intensite > 0:
            _signaler(progression, 50, "Compression…")
            signal = compresser(signal, fs, intensite)
            taux = 1.0 + (TAUX_MAX - 1.0) * intensite / 100.0
            traitements.append(f"Compression {taux:.1f}:1")

        if reglages["normalisation"]:
            _signaler(progression, 80, "Normalisation du volume…")
            signal = normaliser(signal, fs)
            traitements.append(f"Normalisation {VOLUME_CIBLE_LUFS:.0f} LUFS")
        else:
            crete = float(np.max(np.abs(signal)))
            if crete > 0.99:
                signal = signal * (0.99 / crete)
    except ImportError:
        raise ErreurAmelioration(
            "Les bibliothèques d'amélioration ne sont pas installées. "
            "Lancez : pip install -r requirements-amelioration.txt"
        )
    except MemoryError:
        raise ErreurAmelioration(
            "Mémoire insuffisante pour améliorer cette piste. "
            "Fermez d'autres programmes et réessayez."
        )
    except Exception:
        raise ErreurAmelioration("L'amélioration de la voix a échoué de façon inattendue.")

    _signaler(progression, 92, "Enregistrement…")
    if dossier_sortie is None:
        dossier_sortie = os.path.dirname(os.path.abspath(chemin_wav))
    nom = os.path.splitext(os.path.basename(chemin_wav))[0]
    if nom.endswith("_repare"):
        nom = nom[: -len("_repare")]
    chemin_sortie = os.path.abspath(os.path.join(dossier_sortie, f"{nom}_propre.wav"))
    if chemin_sortie == os.path.abspath(chemin_wav):
        raise ErreurAmelioration("Le fichier amélioré remplacerait l'original : choisissez un autre dossier.")
    try:
        os.makedirs(dossier_sortie, exist_ok=True)
        sf.write(chemin_sortie, signal.astype(np.float32), fs, subtype="PCM_16")
    except OSError:
        raise ErreurAmelioration(
            "Impossible d'enregistrer la piste améliorée. "
            "Vérifiez qu'il reste de la place sur le disque."
        )

    _signaler(progression, 100, "Amélioration terminée")
    return {
        "chemin_wav": chemin_sortie,
        "chemin_original": os.path.abspath(chemin_wav),
        "frequence": fs,
        "duree_s": round(len(signal) / fs, 2),
        "traitements": traitements,
        "volume_lufs": round(mesurer_volume_lufs(signal, fs), 1),
    }


if __name__ == "__main__":
    # Essai rapide : python -m moteur_vocal.amelioration voix_1_repare.wav 60
    import sys
    if len(sys.argv) < 2:
        print("Utilisation : python -m moteur_vocal.amelioration <voix.wav> [intensite]")
        sys.exit(1)
    try:
        niveau = float(sys.argv[2]) if len(sys.argv) > 2 else 60
        resultat = ameliorer_voix(sys.argv[1], intensite=niveau,
                                  progression=lambda p, m: print(f"[{p:3d} %] {m}"))
        for cle, valeur in resultat.items():
            print(f"{cle:16} : {valeur}")
    except ErreurAmelioration as e:
        print("Erreur :", e)
        sys.exit(2)
