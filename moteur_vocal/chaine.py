"""
AudioVision Studio – Groupe 1, partie 6 : intégration et communication
entre les modules (Mélie).

Ce fichier est le « gardien de la chaîne ». Il fournit :

1. traiter_enregistrement(...)  : enchaîne import → séparation → nettoyage
   des deux voix, en une seule fonction, utilisable sans l'interface.

2. Le point d'entrée pour le groupe 2 (montage), conforme au contrat
   d'échange du cahier des charges (fichiers WAV, fréquence, canaux,
   durée, nom de piste) :
       pistes_pour_montage(resultat) -> list[dict]
       ecrire_manifeste(pistes, dossier) -> chemin de pistes_groupe1.json
       lire_manifeste(chemin_json) -> list[dict]      (pour le groupe 2)

3. verifier_contrat() : vérifie que chaque partie poussée sur Git expose
   bien la fonction et les paramètres prévus dans CONTRAT.md.
   verifier_installation() : vérifie FFmpeg et les bibliothèques.

En ligne de commande, depuis la racine du dépôt :
    python -m moteur_vocal.chaine --verifier
    python -m moteur_vocal.chaine mon_enregistrement.mp3 [intensite]
"""

import importlib
import inspect
import json
import os
import shutil
import time

VERSION_MANIFESTE = 1
NOM_MANIFESTE = "pistes_groupe1.json"
NOMS_PISTES = {"voix_1": "Voix 1", "voix_2": "Voix 2"}

# Ce que CONTRAT.md exige de chaque partie : module, fonction, paramètres.
CONTRAT = {
    "importer": ("moteur_vocal.import_audio", "importer_audio",
                 ("chemin_fichier", "dossier_sortie", "progression")),
    "separer": ("moteur_vocal.separation", "separer_voix",
                ("chemin_wav", "dossier_sortie", "progression")),
    "reparer": ("moteur_vocal.reparation", "reparer_voix",
                ("chemin_wav", "intensite", "options", "dossier_sortie", "progression")),
    "ameliorer": ("moteur_vocal.amelioration", "ameliorer_voix",
                  ("chemin_wav", "intensite", "options", "dossier_sortie", "progression")),
    "nettoyer": ("moteur_vocal.nettoyage", "nettoyer_voix",
                 ("chemin_wav", "intensite", "options", "dossier_sortie", "progression")),
}
PARTIES = {
    "importer": "Partie 1 – Import (Juliette)",
    "separer": "Partie 2 – Séparation (Bidias)",
    "reparer": "Partie 4A – Réparation (Kevin)",
    "ameliorer": "Partie 4B – Amélioration (Polastri)",
    "nettoyer": "Partie 4 – nettoyer_voix (Polastri)",
}


class ErreurChaine(Exception):
    """Erreur d'enchaînement, avec un message prêt à montrer à l'utilisateur."""


# --- 3. Vérifications ------------------------------------------------------

def verifier_contrat():
    """
    Pour chaque partie : est-elle présente, et sa fonction a-t-elle les
    paramètres prévus ? Renvoie {cle: {"ok": bool, "message": str}}.
    """
    rapport = {}
    for cle, (module, fonction, parametres) in CONTRAT.items():
        try:
            mod = importlib.import_module(module)
        except ImportError as e:
            rapport[cle] = {"ok": False, "message": f"absente ou dépendance manquante ({e})"}
            continue
        except Exception as e:  # noqa: BLE001
            rapport[cle] = {"ok": False, "message": f"erreur au chargement : {e}"}
            continue
        f = getattr(mod, fonction, None)
        if f is None:
            rapport[cle] = {"ok": False, "message": f"fonction {fonction} introuvable"}
            continue
        presents = inspect.signature(f).parameters
        manquants = [p for p in parametres if p not in presents]
        if manquants:
            rapport[cle] = {"ok": False,
                            "message": f"paramètres manquants : {', '.join(manquants)}"}
        else:
            rapport[cle] = {"ok": True, "message": f"{fonction} conforme"}
    return rapport


def verifier_installation():
    """Vérifie FFmpeg et les bibliothèques. Renvoie {nom: bool}."""
    resultat = {"ffmpeg": shutil.which("ffmpeg") is not None}
    for bibliotheque in ("pydub", "numpy", "scipy", "soundfile", "torch",
                         "asteroid", "noisereduce", "pyloudnorm", "PySide6"):
        try:
            importlib.import_module(bibliotheque)
            resultat[bibliotheque] = True
        except Exception:  # noqa: BLE001
            resultat[bibliotheque] = False
    return resultat


def _fonction(cle, fonctions):
    if fonctions and fonctions.get(cle):
        return fonctions[cle]
    module, nom, _ = CONTRAT[cle]
    try:
        return getattr(importlib.import_module(module), nom)
    except Exception:  # noqa: BLE001
        raise ErreurChaine(
            f"{PARTIES[cle]} n'est pas installée. Faites un « git pull » "
            f"et installez ses dépendances.")


# --- 1. Enchaînement complet -----------------------------------------------

def traiter_enregistrement(chemin_fichier, intensite=60, options=None,
                           dossier_projet=None, progression=None, fonctions=None):
    """
    Import → séparation → nettoyage des deux voix → manifeste pour le groupe 2.

    Paramètres
        chemin_fichier : enregistrement choisi par l'utilisateur.
        intensite      : 0 à 100, transmis au nettoyage.
        options        : options du nettoyage (clés de 4A et 4B).
        dossier_projet : dossier où tout est rangé (par défaut :
                         « AudioVision_projet » à côté du fichier).
        progression    : fonction optionnelle progression(pourcentage, message).
        fonctions      : pour les tests, remplace les fonctions des parties
                         ({"importer", "separer", "nettoyer"}).

    Renvoie
        {
          "import":     dict de importer_audio,
          "separation": dict de separer_voix,
          "nettoyage":  {"voix_1": dict, "voix_2": dict},
          "pistes":     liste pour le groupe 2 (voir pistes_pour_montage),
          "manifeste":  chemin de pistes_groupe1.json,
          "temps_total_s": durée du traitement,
        }
    Lève ErreurChaine avec le message en français de l'étape qui a échoué.
    """
    debut = time.time()
    importer = _fonction("importer", fonctions)
    separer = _fonction("separer", fonctions)
    nettoyer = _fonction("nettoyer", fonctions)

    if dossier_projet is None:
        dossier_projet = os.path.join(os.path.dirname(os.path.abspath(chemin_fichier)),
                                      "AudioVision_projet")
    dossiers = {nom: os.path.join(dossier_projet, nom)
                for nom in ("1_import", "2_separation", "3_nettoyage")}

    def etape(debut_pct, fin_pct, prefixe):
        def relais(p, m):
            if progression is not None:
                try:
                    progression(int(debut_pct + (fin_pct - debut_pct) * p / 100), f"{prefixe} · {m}")
                except Exception:  # noqa: BLE001
                    pass
        return relais

    try:
        infos = importer(chemin_fichier, dossier_sortie=dossiers["1_import"],
                         progression=etape(0, 10, "Import"))
        _verifier_cles(infos, ("chemin_wav",), "l'import")

        voix = separer(infos["chemin_wav"], dossier_sortie=dossiers["2_separation"],
                       progression=etape(10, 70, "Séparation"))
        _verifier_cles(voix, ("voix_1", "voix_2"), "la séparation")

        nettoyage = {}
        for i, cle in enumerate(("voix_1", "voix_2")):
            nettoyage[cle] = nettoyer(
                voix[cle], intensite, options=options, dossier_sortie=dossiers["3_nettoyage"],
                progression=etape(70 + i * 14, 84 + i * 14, NOMS_PISTES[cle]))
            _verifier_cles(nettoyage[cle], ("chemin_wav",), "le nettoyage")
    except ErreurChaine:
        raise
    except Exception as e:  # noqa: BLE001
        if type(e).__name__.startswith("Erreur"):
            raise ErreurChaine(str(e)) from e
        raise ErreurChaine(f"Erreur inattendue pendant le traitement : {e}") from e

    resultat = {"import": infos, "separation": voix, "nettoyage": nettoyage}
    pistes = pistes_pour_montage(resultat)
    if progression is not None:
        progression(99, "Préparation des pistes pour le montage…")
    manifeste = ecrire_manifeste(pistes, dossier_projet, source=infos.get("chemin_original"))
    if progression is not None:
        progression(100, "Traitement terminé")
    resultat.update({"pistes": pistes, "manifeste": manifeste,
                     "temps_total_s": round(time.time() - debut, 1)})
    return resultat


def _verifier_cles(dictionnaire, cles, etape):
    """Vérifie qu'une partie a bien renvoyé ce que le contrat prévoit."""
    if not isinstance(dictionnaire, dict):
        raise ErreurChaine(f"Réponse invalide de {etape} : un dictionnaire était attendu.")
    for cle in cles:
        chemin = dictionnaire.get(cle)
        if not chemin or not os.path.isfile(chemin):
            raise ErreurChaine(f"Fichier manquant après {etape} ({cle}).")
        if os.path.getsize(chemin) <= 44:          # en-tête WAV seul = fichier vide
            raise ErreurChaine(f"Fichier vide produit par {etape} ({cle}).")


# --- 2. Point d'entrée pour le groupe 2 --------------------------------------

def decrire_wav(chemin, nom):
    """Fiche d'une piste : nom, chemin, fréquence, canaux, durée."""
    try:
        import soundfile as sf
        infos = sf.info(chemin)
        frequence, canaux, duree = infos.samplerate, infos.channels, infos.duration
    except Exception:  # noqa: BLE001  – repli sans soundfile
        import wave
        with wave.open(chemin, "rb") as w:
            frequence, canaux = w.getframerate(), w.getnchannels()
            duree = w.getnframes() / float(frequence)
    return {
        "nom": nom,
        "chemin": os.path.abspath(chemin),
        "format": "wav",
        "frequence": int(frequence),
        "canaux": int(canaux),
        "duree_s": round(float(duree), 3),
    }


def pistes_pour_montage(resultat):
    """
    Liste des pistes à transmettre au groupe 2, dans l'ordre Voix 1, Voix 2.
    `resultat` : celui de traiter_enregistrement, ou simplement
    {"nettoyage": {"voix_1": {...}, "voix_2": {...}}} (comme dans l'interface).
    """
    nettoyage = resultat.get("nettoyage") if isinstance(resultat, dict) else None
    if not nettoyage:
        raise ErreurChaine("Les voix n'ont pas encore été nettoyées.")
    pistes = []
    for cle in ("voix_1", "voix_2"):
        piste = decrire_wav(nettoyage[cle]["chemin_wav"], NOMS_PISTES[cle])
        piste["id"] = cle
        pistes.append(piste)
    return pistes


def ecrire_manifeste(pistes, dossier, source=None):
    """
    Écrit pistes_groupe1.json dans `dossier` : c'est le fichier que le
    groupe 2 lit pour importer les voix. Les chemins y sont relatifs au
    dossier du manifeste (projet déplaçable), comme le demande le cahier
    des charges. Renvoie le chemin du fichier JSON.
    """
    os.makedirs(dossier, exist_ok=True)
    chemin_json = os.path.join(dossier, NOM_MANIFESTE)
    contenu = {
        "version": VERSION_MANIFESTE,
        "emetteur": "Groupe 1 – Moteur vocal",
        "cree_le": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "source": os.path.basename(source) if source else None,
        "pistes": [
            {**{k: v for k, v in p.items() if k != "chemin"},
             "chemin": os.path.relpath(p["chemin"], dossier).replace("\\", "/")}
            for p in pistes
        ],
    }
    with open(chemin_json, "w", encoding="utf-8") as f:
        json.dump(contenu, f, ensure_ascii=False, indent=2)
    return os.path.abspath(chemin_json)


def lire_manifeste(chemin_json):
    """
    Pour le groupe 2 : lit pistes_groupe1.json et renvoie la liste des
    pistes avec des chemins absolus, en vérifiant que les fichiers existent.
    """
    try:
        with open(chemin_json, encoding="utf-8") as f:
            contenu = json.load(f)
    except (OSError, ValueError):
        raise ErreurChaine("Le fichier des pistes du groupe 1 est introuvable ou illisible.")
    dossier = os.path.dirname(os.path.abspath(chemin_json))
    pistes = []
    for piste in contenu.get("pistes", []):
        chemin = os.path.normpath(os.path.join(dossier, piste["chemin"]))
        if not os.path.isfile(chemin):
            raise ErreurChaine(f"Piste introuvable : {piste.get('nom', piste['chemin'])}.")
        pistes.append({**piste, "chemin": chemin})
    return pistes


# --- Ligne de commande ------------------------------------------------------

def _afficher_verifications():
    print("Contrat des parties :")
    for cle, etat in verifier_contrat().items():
        print(f"  {'✓' if etat['ok'] else '✗'} {PARTIES[cle]} : {etat['message']}")
    print("\nInstallation :")
    for nom, ok in verifier_installation().items():
        print(f"  {'✓' if ok else '✗'} {nom}")


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("Utilisation :\n  python -m moteur_vocal.chaine --verifier\n"
              "  python -m moteur_vocal.chaine <fichier_audio> [intensite]")
        sys.exit(1)
    if sys.argv[1] == "--verifier":
        _afficher_verifications()
        sys.exit(0)
    try:
        niveau = float(sys.argv[2]) if len(sys.argv) > 2 else 60
        res = traiter_enregistrement(sys.argv[1], intensite=niveau,
                                     progression=lambda p, m: print(f"[{p:3d} %] {m}"))
        print("\nPistes pour le groupe 2 :")
        for p in res["pistes"]:
            print(f"  {p['nom']} : {p['chemin']} ({p['duree_s']} s, {p['frequence']} Hz, {p['canaux']} canal)")
        print(f"Manifeste : {res['manifeste']}")
        print(f"Temps total : {res['temps_total_s']} s")
    except ErreurChaine as e:
        print("Erreur :", e)
        sys.exit(2)
