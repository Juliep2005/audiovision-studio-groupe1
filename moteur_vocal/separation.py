"""
AudioVision Studio – Groupe 1, partie 2 : séparation des voix.

Rôle : prendre le WAV produit par l'import (moteur_vocal.import_audio) et en
tirer deux pistes, une par personne, avec le modèle Conv-TasNet d'Asteroid
(JorisCos/ConvTasNet_Libri2Mix_sepnoisy_16k), sur processeur.

Point d'entrée pour l'interface :
    separer_voix(chemin_wav, dossier_sortie=None, progression=None) -> dict

Ce que la fonction renvoie (un dictionnaire) :
    {
        "voix_1":             chemin de voix_1.wav,
        "voix_2":             chemin de voix_2.wav,
        "frequence":          fréquence des deux WAV produits en Hz,
        "duree_s":            durée en secondes,
        "temps_traitement_s": temps de calcul en secondes,
    }

En cas de problème, la fonction lève une ErreurSeparation dont le message
est rédigé pour l'utilisateur, en français.

Comment ça s'emboîte avec l'import :
    infos = importer_audio(chemin)                 # partie 1 (Juliette)
    voix = separer_voix(infos["chemin_wav"])       # partie 2 (ce fichier)

Ce module n'importe rien de import_audio.py : chacun peut le pousser sur Git
séparément. Le seul lien entre les deux, c'est le contrat décrit dans
CONTRAT.md (un chemin de WAV en entrée).

Fonctionnement pour les longs fichiers : l'audio est traité par morceaux de
8 secondes qui se chevauchent d'une seconde. Comme le modèle peut inverser
l'ordre des voix d'un morceau à l'autre, chaque morceau est remis dans le bon
ordre en comparant la zone de chevauchement, puis les morceaux sont recollés
en fondu pour éviter toute coupure audible.

Dépendances : voir requirements-separation.txt (asteroid, torch, soundfile, scipy).
Au premier lancement, le modèle (environ 20 Mo) est téléchargé depuis
Hugging Face ; ensuite il reste en cache sur l'ordinateur.
"""

import math
import os
import time

import numpy as np

# --- Réglages (à ajuster ensemble si besoin) -------------------------------

NOM_MODELE = "JorisCos/ConvTasNet_Libri2Mix_sepnoisy_16k"
FREQUENCE_MODELE = 16000        # le modèle travaille en 16 kHz
FREQUENCE_SORTIE = 44100        # même fréquence que la sortie de l'import
DUREE_MORCEAU_S = 8.0           # taille des morceaux envoyés au modèle
DUREE_CHEVAUCHEMENT_S = 1.0     # zone commune entre deux morceaux
CRETE_SORTIE = 0.9              # niveau maximal des pistes (évite la saturation)
NOMS_FICHIERS = ("voix_1.wav", "voix_2.wav")


class ErreurSeparation(Exception):
    """Erreur de séparation, avec un message prêt à montrer à l'utilisateur."""


_modele_en_cache = None


# --- Fonctions utilitaires --------------------------------------------------

def _signaler(progression, pourcentage, message):
    """Appelle la fonction de progression de l'interface, si elle existe."""
    if progression is not None:
        try:
            progression(int(pourcentage), message)
        except Exception:
            pass


def charger_modele(chemin_modele=None):
    """
    Charge Conv-TasNet une seule fois et le garde en mémoire.
    chemin_modele : dossier local du modèle, pour travailler hors connexion
    (sinon le nom Hugging Face est utilisé).
    """
    global _modele_en_cache
    if _modele_en_cache is not None:
        return _modele_en_cache
    try:
        import torch
        from asteroid.models import ConvTasNet
    except ImportError:
        raise ErreurSeparation(
            "Les bibliothèques de séparation ne sont pas installées. "
            "Lancez : pip install -r requirements-separation.txt"
        )
    try:
        modele = ConvTasNet.from_pretrained(chemin_modele or NOM_MODELE)
    except Exception:
        raise ErreurSeparation(
            "Impossible de charger le modèle de séparation. Au premier "
            "lancement, une connexion Internet est nécessaire pour le télécharger."
        )
    modele.eval()
    torch.set_grad_enabled(False)
    _modele_en_cache = modele
    return modele


def _appliquer_modele(modele, morceau):
    """Envoie un morceau mono (numpy) au modèle, renvoie un tableau (2, n)."""
    import torch
    entree = torch.from_numpy(morceau.astype(np.float32)).unsqueeze(0)
    with torch.no_grad():
        sortie = modele(entree)            # forme : (1, 2, n)
    return sortie[0].cpu().numpy()[:, : len(morceau)]


def _reechantillonner(signal, depart, arrivee):
    if depart == arrivee:
        return signal
    from scipy.signal import resample_poly
    pgcd = math.gcd(int(depart), int(arrivee))
    return resample_poly(signal, arrivee // pgcd, depart // pgcd, axis=-1)


def _similarite(a, b):
    """Corrélation entre deux signaux (0 si l'un est silencieux)."""
    norme = np.linalg.norm(a) * np.linalg.norm(b)
    return float(np.dot(a, b) / norme) if norme > 1e-9 else 0.0


def separer_par_morceaux(signal, frequence, modele, progression=None,
                         debut_pct=10, fin_pct=85):
    """
    Sépare un signal mono long en deux voix, morceau par morceau.
    Renvoie un tableau numpy de forme (2, len(signal)).
    """
    taille = int(DUREE_MORCEAU_S * frequence)
    recouvrement = int(DUREE_CHEVAUCHEMENT_S * frequence)
    pas = taille - recouvrement
    total = len(signal)

    if total <= taille:
        _signaler(progression, debut_pct, "Séparation des voix…")
        return _appliquer_modele(modele, signal)

    nb_morceaux = math.ceil((total - recouvrement) / pas)
    resultat = np.zeros((2, total), dtype=np.float32)
    fondu_entree = np.linspace(0.0, 1.0, recouvrement, dtype=np.float32)
    fondu_sortie = 1.0 - fondu_entree

    for i in range(nb_morceaux):
        debut = i * pas
        fin = min(debut + taille, total)
        voix = _appliquer_modele(modele, signal[debut:fin])

        if i > 0:
            # Remettre les voix dans le même ordre que le morceau précédent
            zone = min(recouvrement, fin - debut)
            avant = resultat[:, debut:debut + zone]
            nouveau = voix[:, :zone]
            meme_ordre = _similarite(avant[0], nouveau[0]) + _similarite(avant[1], nouveau[1])
            inverse = _similarite(avant[0], nouveau[1]) + _similarite(avant[1], nouveau[0])
            if inverse > meme_ordre:
                voix = voix[::-1]
            # Fondu enchaîné sur la zone commune
            resultat[:, debut:debut + zone] = (avant * fondu_sortie[:zone]
                                               + voix[:, :zone] * fondu_entree[:zone])
            resultat[:, debut + zone:fin] = voix[:, zone:]
        else:
            resultat[:, debut:fin] = voix

        pct = debut_pct + (fin_pct - debut_pct) * (i + 1) / nb_morceaux
        _signaler(progression, pct, f"Séparation du segment {i + 1}/{nb_morceaux}")

    return resultat


# --- Point d'entrée ---------------------------------------------------------

def separer_voix(chemin_wav, dossier_sortie=None, progression=None,
                 frequence_sortie=FREQUENCE_SORTIE, chemin_modele=None, modele=None):
    """
    Sépare les deux voix d'un enregistrement.

    Paramètres
        chemin_wav       : WAV produit par importer_audio (clé "chemin_wav").
        dossier_sortie   : où écrire voix_1.wav et voix_2.wav (par défaut :
                           dossier « AudioVision_voix » à côté du WAV).
        progression      : fonction optionnelle progression(pourcentage, message).
        frequence_sortie : fréquence des WAV produits (44 100 Hz par défaut).
        chemin_modele    : dossier local du modèle, pour travailler hors connexion.
        modele           : modèle déjà chargé (sert surtout aux tests).

    Renvoie un dictionnaire (voir en haut du fichier).
    Lève ErreurSeparation avec un message en français en cas de problème.

    Exemple
        voix = separer_voix("C:/.../interview_import.wav")
        print(voix["voix_1"], voix["voix_2"])
    """
    depart_chrono = time.time()
    _signaler(progression, 0, "Préparation de la séparation…")

    if not chemin_wav or not os.path.isfile(chemin_wav):
        raise ErreurSeparation("Le fichier à séparer est introuvable. Importez-le de nouveau.")

    try:
        import soundfile as sf
    except ImportError:
        raise ErreurSeparation(
            "Les bibliothèques de séparation ne sont pas installées. "
            "Lancez : pip install -r requirements-separation.txt"
        )

    try:
        signal, frequence = sf.read(chemin_wav, dtype="float32", always_2d=False)
    except Exception:
        raise ErreurSeparation("Impossible de lire le fichier importé. Importez-le de nouveau.")
    if signal.ndim > 1:                      # sécurité si le WAV n'est pas mono
        signal = signal.mean(axis=1)
    if len(signal) == 0:
        raise ErreurSeparation("Le fichier à séparer est vide.")
    duree_s = len(signal) / frequence

    _signaler(progression, 3, "Chargement du modèle d'IA…")
    if modele is None:
        modele = charger_modele(chemin_modele)

    _signaler(progression, 8, "Conversion en 16 kHz…")
    signal16 = _reechantillonner(signal, frequence, FREQUENCE_MODELE).astype(np.float32)

    try:
        voix = separer_par_morceaux(signal16, FREQUENCE_MODELE, modele, progression)
    except MemoryError:
        raise ErreurSeparation(
            "Mémoire insuffisante pour séparer ce fichier. "
            "Fermez d'autres programmes et réessayez."
        )
    except ErreurSeparation:
        raise
    except Exception:
        raise ErreurSeparation("La séparation des voix a échoué de façon inattendue.")

    _signaler(progression, 88, "Finalisation des pistes…")
    voix = _reechantillonner(voix, FREQUENCE_MODELE, frequence_sortie)
    for k in range(2):
        crete = float(np.max(np.abs(voix[k]))) if voix[k].size else 0.0
        if crete > 1e-6:
            voix[k] = voix[k] * (CRETE_SORTIE / crete)

    if dossier_sortie is None:
        dossier_sortie = os.path.join(os.path.dirname(os.path.abspath(chemin_wav)),
                                      "AudioVision_voix")
    chemins = []
    try:
        os.makedirs(dossier_sortie, exist_ok=True)
        for k, nom in enumerate(NOMS_FICHIERS):
            chemin = os.path.abspath(os.path.join(dossier_sortie, nom))
            sf.write(chemin, voix[k].astype(np.float32), frequence_sortie, subtype="PCM_16")
            chemins.append(chemin)
    except OSError:
        raise ErreurSeparation(
            "Impossible d'enregistrer les pistes. "
            "Vérifiez qu'il reste de la place sur le disque."
        )

    _signaler(progression, 100, "Séparation terminée")
    return {
        "voix_1": chemins[0],
        "voix_2": chemins[1],
        "frequence": frequence_sortie,
        "duree_s": round(duree_s, 2),
        "temps_traitement_s": round(time.time() - depart_chrono, 1),
    }


if __name__ == "__main__":
    # Essai rapide : python -m moteur_vocal.separation fichier_import.wav
    import sys
    if len(sys.argv) < 2:
        print("Utilisation : python -m moteur_vocal.separation <fichier.wav>")
        sys.exit(1)
    try:
        resultat = separer_voix(sys.argv[1],
                                progression=lambda p, m: print(f"[{p:3d} %] {m}"))
        for cle, valeur in resultat.items():
            print(f"{cle:20} : {valeur}")
    except ErreurSeparation as e:
        print("Erreur :", e)
        sys.exit(2)
