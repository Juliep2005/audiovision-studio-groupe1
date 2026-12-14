"""
AudioVision Studio – Groupe 1, partie 4A : réparation du son.

Rôle : prendre une piste de voix séparée (voix_1.wav ou voix_2.wav, produite
par moteur_vocal.separation) et retirer ce qui n'est pas de la voix :
    1. les graves inutiles (chocs sur le micro, vibrations) : filtre passe-haut ;
    2. le ronflement électrique à 50 Hz et ses harmoniques (100, 150 Hz) ;
    3. le bruit de fond (souffle, ventilateur, rue) : réduction de bruit.

En une phrase : « Ma partie, c'est l'aspirateur. Je retire la poussière
autour de la voix pour que la partie 4B puisse ensuite la rendre belle. »

Point d'entrée :
    reparer_voix(chemin_wav, intensite=60, options=None,
                 dossier_sortie=None, progression=None) -> dict

Ce que la fonction renvoie (un dictionnaire) :
    {
        "chemin_wav":      chemin du WAV réparé (même fréquence que l'entrée),
        "chemin_original": chemin du WAV reçu (jamais modifié),
        "frequence":       fréquence en Hz,
        "duree_s":         durée en secondes,
        "traitements":     liste des traitements appliqués,
        "bruit_avant_db":  niveau du bruit de fond avant (dBFS),
        "bruit_apres_db":  niveau du bruit de fond après (dBFS),
    }

`intensite` (0 à 100) règle la force de la réduction de bruit : c'est le
curseur de l'interface. À 0, le bruit de fond n'est pas touché.

`options` permet d'activer ou non chaque traitement (tout est activé par défaut) :
    {"passe_haut": True, "filtre_50hz": True, "bruit": True}

En cas de problème, la fonction lève une ErreurReparation dont le message
est rédigé pour l'utilisateur, en français.

Comment ça s'emboîte :
    voix = separer_voix(infos["chemin_wav"])                 # partie 2
    propre = reparer_voix(voix["voix_1"], intensite=60)      # partie 4A (ce fichier)
    # puis partie 4B : ameliorer_voix(propre["chemin_wav"], ...)

Ce module n'importe rien des autres parties : il peut être poussé sur Git seul.
Dépendances : voir requirements-reparation.txt (noisereduce, soundfile, scipy, numpy).
"""

import os

import numpy as np

# --- Réglages (à ajuster ensemble si besoin) -------------------------------

FREQUENCE_PASSE_HAUT = 80        # Hz : en dessous, ce n'est pas de la voix
FREQUENCE_SECTEUR = 50           # Hz : courant électrique au Cameroun et en Europe
HARMONIQUES = (1, 2, 3)          # on filtre 50, 100 et 150 Hz
FACTEUR_QUALITE_50HZ = 30        # plus il est grand, plus le filtre est étroit
DUREE_TRAME_S = 0.05             # trames de 50 ms pour mesurer le bruit
PART_TRAMES_CALMES = 0.10        # 10 % des trames les plus calmes = bruit de fond
CRETE_MAX = 0.98                 # évite la saturation après traitement
OPTIONS_PAR_DEFAUT = {"passe_haut": True, "filtre_50hz": True, "bruit": True}


class ErreurReparation(Exception):
    """Erreur de réparation, avec un message prêt à montrer à l'utilisateur."""


# --- Fonctions utilitaires --------------------------------------------------

def _signaler(progression, pourcentage, message):
    """Appelle la fonction de progression de l'interface, si elle existe."""
    if progression is not None:
        try:
            progression(int(pourcentage), message)
        except Exception:
            pass


def _niveau_db(x):
    rms = float(np.sqrt(np.mean(np.square(x)))) if x.size else 0.0
    return 20 * np.log10(rms) if rms > 1e-10 else -120.0


def _trames_calmes(signal, frequence):
    """Renvoie les passages les plus calmes (là où personne ne parle)."""
    taille = max(1, int(DUREE_TRAME_S * frequence))
    nb = len(signal) // taille
    if nb < 4:
        return signal
    trames = signal[: nb * taille].reshape(nb, taille)
    energies = np.sqrt(np.mean(trames ** 2, axis=1))
    nb_calmes = max(2, int(nb * PART_TRAMES_CALMES))
    indices = np.sort(np.argsort(energies)[:nb_calmes])
    return trames[indices].reshape(-1)


def mesurer_bruit_de_fond(signal, frequence):
    """Niveau du bruit de fond en dBFS (moyenne des passages les plus calmes)."""
    return round(_niveau_db(_trames_calmes(signal, frequence)), 1)


def filtre_passe_haut(signal, frequence, coupure=FREQUENCE_PASSE_HAUT):
    """Coupe les très basses fréquences (chocs, vibrations)."""
    from scipy.signal import butter, sosfiltfilt
    sos = butter(4, coupure, btype="highpass", fs=frequence, output="sos")
    return sosfiltfilt(sos, signal)


def filtre_50hz(signal, frequence):
    """Retire le ronflement électrique à 50 Hz et ses harmoniques."""
    from scipy.signal import filtfilt, iirnotch
    for rang in HARMONIQUES:
        f = FREQUENCE_SECTEUR * rang
        if f < frequence / 2:
            b, a = iirnotch(f, FACTEUR_QUALITE_50HZ, fs=frequence)
            signal = filtfilt(b, a, signal)
    return signal


def reduire_bruit(signal, frequence, intensite):
    """Soustrait le bruit de fond appris sur les passages calmes."""
    import noisereduce as nr
    profil_bruit = _trames_calmes(signal, frequence)
    return nr.reduce_noise(
        y=signal,
        sr=frequence,
        y_noise=profil_bruit,
        stationary=True,                         # plus rapide sur processeur
        prop_decrease=min(max(intensite, 0), 100) / 100.0,
    )


# --- Point d'entrée ---------------------------------------------------------

def reparer_voix(chemin_wav, intensite=60, options=None, dossier_sortie=None,
                 progression=None):
    """
    Retire les graves inutiles, le ronflement 50 Hz et le bruit de fond.

    Paramètres
        chemin_wav     : piste de voix (voix_1 ou voix_2 de la séparation).
        intensite      : 0 à 100, force de la réduction de bruit (curseur).
        options        : dict pour activer/désactiver "passe_haut",
                         "filtre_50hz" et "bruit" (tout activé par défaut).
        dossier_sortie : où écrire le WAV réparé (par défaut : dossier
                         « AudioVision_nettoyage » à côté de la piste).
        progression    : fonction optionnelle progression(pourcentage, message).

    Renvoie un dictionnaire (voir en haut du fichier).
    Lève ErreurReparation avec un message en français en cas de problème.

    Exemple
        r = reparer_voix("C:/.../AudioVision_voix/voix_1.wav", intensite=70)
        print(r["chemin_wav"], r["bruit_avant_db"], "->", r["bruit_apres_db"])
    """
    _signaler(progression, 0, "Préparation de la réparation…")

    if not chemin_wav or not os.path.isfile(chemin_wav):
        raise ErreurReparation("La piste de voix est introuvable. Relancez la séparation.")
    try:
        intensite = float(intensite)
    except (TypeError, ValueError):
        raise ErreurReparation("L'intensité doit être un nombre entre 0 et 100.")
    if not 0 <= intensite <= 100:
        raise ErreurReparation("L'intensité doit être comprise entre 0 et 100.")

    reglages = dict(OPTIONS_PAR_DEFAUT)
    if options:
        reglages.update({k: bool(v) for k, v in options.items() if k in reglages})

    try:
        import soundfile as sf
    except ImportError:
        raise ErreurReparation(
            "Les bibliothèques de nettoyage ne sont pas installées. "
            "Lancez : pip install -r requirements-reparation.txt"
        )

    try:
        signal, frequence = sf.read(chemin_wav, dtype="float64", always_2d=False)
    except Exception:
        raise ErreurReparation("Impossible de lire la piste de voix.")
    if signal.ndim > 1:
        signal = signal.mean(axis=1)
    if len(signal) < frequence * 0.5:
        raise ErreurReparation("La piste de voix est trop courte pour être nettoyée.")

    bruit_avant = mesurer_bruit_de_fond(signal, frequence)
    traitements = []

    try:
        if reglages["passe_haut"]:
            _signaler(progression, 15, "Suppression des graves inutiles…")
            signal = filtre_passe_haut(signal, frequence)
            traitements.append(f"Filtre passe-haut {FREQUENCE_PASSE_HAUT} Hz")

        if reglages["filtre_50hz"]:
            _signaler(progression, 35, "Suppression du ronflement 50 Hz…")
            signal = filtre_50hz(signal, frequence)
            traitements.append("Filtre 50 Hz (et harmoniques)")

        if reglages["bruit"] and intensite > 0:
            _signaler(progression, 55, "Réduction du bruit de fond…")
            signal = reduire_bruit(signal, frequence, intensite)
            traitements.append(f"Réduction du bruit ({int(intensite)} %)")
    except ImportError:
        raise ErreurReparation(
            "Les bibliothèques de nettoyage ne sont pas installées. "
            "Lancez : pip install -r requirements-reparation.txt"
        )
    except MemoryError:
        raise ErreurReparation(
            "Mémoire insuffisante pour nettoyer cette piste. "
            "Fermez d'autres programmes et réessayez."
        )
    except Exception:
        raise ErreurReparation("Le nettoyage de la voix a échoué de façon inattendue.")

    _signaler(progression, 90, "Enregistrement…")
    crete = float(np.max(np.abs(signal))) if signal.size else 0.0
    if crete > CRETE_MAX:
        signal = signal * (CRETE_MAX / crete)
    bruit_apres = mesurer_bruit_de_fond(signal, frequence)

    if dossier_sortie is None:
        dossier_sortie = os.path.join(os.path.dirname(os.path.abspath(chemin_wav)),
                                      "AudioVision_nettoyage")
    nom = os.path.splitext(os.path.basename(chemin_wav))[0]
    chemin_sortie = os.path.abspath(os.path.join(dossier_sortie, f"{nom}_repare.wav"))
    if chemin_sortie == os.path.abspath(chemin_wav):
        raise ErreurReparation("Le fichier réparé remplacerait l'original : choisissez un autre dossier.")
    try:
        os.makedirs(dossier_sortie, exist_ok=True)
        sf.write(chemin_sortie, signal.astype(np.float32), frequence, subtype="PCM_16")
    except OSError:
        raise ErreurReparation(
            "Impossible d'enregistrer la piste réparée. "
            "Vérifiez qu'il reste de la place sur le disque."
        )

    _signaler(progression, 100, "Réparation terminée")
    return {
        "chemin_wav": chemin_sortie,
        "chemin_original": os.path.abspath(chemin_wav),
        "frequence": frequence,
        "duree_s": round(len(signal) / frequence, 2),
        "traitements": traitements,
        "bruit_avant_db": bruit_avant,
        "bruit_apres_db": bruit_apres,
    }


if __name__ == "__main__":
    # Essai rapide : python -m moteur_vocal.reparation voix_1.wav 70
    import sys
    if len(sys.argv) < 2:
        print("Utilisation : python -m moteur_vocal.reparation <voix.wav> [intensite]")
        sys.exit(1)
    try:
        niveau = float(sys.argv[2]) if len(sys.argv) > 2 else 60
        resultat = reparer_voix(sys.argv[1], intensite=niveau,
                                progression=lambda p, m: print(f"[{p:3d} %] {m}"))
        for cle, valeur in resultat.items():
            print(f"{cle:16} : {valeur}")
    except ErreurReparation as e:
        print("Erreur :", e)
        sys.exit(2)

