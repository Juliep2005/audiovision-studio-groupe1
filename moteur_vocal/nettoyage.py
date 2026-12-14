"""
AudioVision Studio – Groupe 1, partie 4 : fonction unique de nettoyage.

C'est la fonction que l'interface appelle. Elle enchaîne :
    partie 4A (reparation.py)   : passe-haut, filtre 50 Hz, réduction du bruit ;
    partie 4B (amelioration.py) : égalisation, compression, normalisation.

Point d'entrée :
    nettoyer_voix(chemin_wav, intensite=60, options=None,
                  dossier_sortie=None, progression=None) -> dict

`options` réunit les réglages des deux parties (tout activé par défaut) :
    {"passe_haut", "filtre_50hz", "bruit",               # partie 4A
     "egalisation", "compression", "normalisation"}      # partie 4B

Ce que la fonction renvoie :
    {
        "chemin_wav":      WAV final, prêt pour le groupe 2 (voix_1_propre.wav),
        "chemin_original": piste reçue (jamais modifiée : sert à l'écoute « Avant »),
        "chemin_repare":   étape intermédiaire après la partie 4A,
        "frequence":       44 100 Hz,
        "duree_s":         durée en secondes,
        "traitements":     liste de tous les traitements appliqués,
        "bruit_avant_db", "bruit_apres_db", "volume_lufs",
    }

En cas de problème : ErreurNettoyage, avec le message en français de la
partie qui a échoué.

Ce fichier dépend de reparation.py et amelioration.py : il est livré avec la
partie 4B, après que Kevin a poussé la partie 4A.
"""

from moteur_vocal.amelioration import ErreurAmelioration, ameliorer_voix
from moteur_vocal.reparation import ErreurReparation, reparer_voix

CLES_REPARATION = ("passe_haut", "filtre_50hz", "bruit")
CLES_AMELIORATION = ("egalisation", "compression", "normalisation")


class ErreurNettoyage(Exception):
    """Erreur de nettoyage, avec un message prêt à montrer à l'utilisateur."""


def nettoyer_voix(chemin_wav, intensite=60, options=None, dossier_sortie=None,
                  progression=None):
    """
    Nettoie une piste de voix : partie 4A puis partie 4B.

    Exemple
        n = nettoyer_voix(voix["voix_1"], intensite=60)
        print(n["chemin_wav"])      # ... /AudioVision_nettoyage/voix_1_propre.wav
    """
    options = options or {}

    def etape(debut, fin):
        if progression is None:
            return None
        return lambda p, m: progression(int(debut + (fin - debut) * p / 100), m)

    try:
        reparee = reparer_voix(
            chemin_wav, intensite,
            options={k: v for k, v in options.items() if k in CLES_REPARATION},
            dossier_sortie=dossier_sortie, progression=etape(0, 55))
        amelioree = ameliorer_voix(
            reparee["chemin_wav"], intensite,
            options={k: v for k, v in options.items() if k in CLES_AMELIORATION},
            dossier_sortie=dossier_sortie, progression=etape(55, 100))
    except (ErreurReparation, ErreurAmelioration) as e:
        raise ErreurNettoyage(str(e)) from e

    return {
        "chemin_wav": amelioree["chemin_wav"],
        "chemin_original": reparee["chemin_original"],
        "chemin_repare": reparee["chemin_wav"],
        "frequence": amelioree["frequence"],
        "duree_s": amelioree["duree_s"],
        "traitements": reparee["traitements"] + amelioree["traitements"],
        "bruit_avant_db": reparee["bruit_avant_db"],
        "bruit_apres_db": reparee["bruit_apres_db"],
        "volume_lufs": amelioree["volume_lufs"],
    }
