# Contrat entre les parties du moteur vocal (Groupe 1)

Ce fichier fixe ce que chaque partie reçoit et renvoie. Tant que chacun
respecte ce contrat, les fichiers peuvent être poussés sur Git séparément et
s'emboîteront sans modification.

**Toute modification de ce fichier se décide en groupe.**

## Règles communes

1. Python 3.10 ou plus récent. Chaque partie est **un fichier** dans le dossier `moteur_vocal/`.
2. Une partie **n'importe pas** le fichier d'une autre partie. Le lien se fait par des chemins de fichiers WAV.
3. Chaque fonction principale renvoie un **dictionnaire** qui contient des chemins de fichiers, jamais de l'audio en mémoire.
4. Les traitements longs acceptent un paramètre `progression` : une fonction appelée avec `progression(pourcentage, message)`, de 0 à 100.
5. Pas de `print` ni de fenêtre dans les fonctions : c'est l'interface qui affiche.
6. En cas de problème, on lève une exception propre à la partie (`ErreurImport`, `ErreurSeparation`, …) avec un message **en français, compréhensible par l'utilisateur**.
7. On ne modifie jamais le fichier reçu : on écrit un nouveau fichier.
8. Chaque partie a son fichier de dépendances `requirements-<partie>.txt` et ses tests dans `tests/test_<partie>.py`.

## Partie 1 – Import (Juliette) · `moteur_vocal/import_audio.py`

```python
importer_audio(chemin_fichier, dossier_sortie=None, progression=None) -> dict
```

- Entrée : le chemin du fichier choisi par l'utilisateur (WAV, MP3, M4A, FLAC, OGG, AAC, WMA).
- Sortie : `chemin_wav` (WAV **mono, 16 bits, 44,1 kHz**), `duree_s`, `duree_texte`, `format_origine`, `frequence_origine`, `canaux_origine`, `frequence`, `canaux`, `volume_moyen_db`, `avertissements` (liste).
- Erreur : `ErreurImport`.

## Partie 2 – Séparation des voix (Bidias) · `moteur_vocal/separation.py`

```python
separer_voix(chemin_wav, dossier_sortie=None, progression=None) -> dict
```

- Entrée : `chemin_wav` renvoyé par la partie 1.
- Modèle : Conv-TasNet d'Asteroid (`JorisCos/ConvTasNet_Libri2Mix_sepnoisy_16k`), sur processeur, en 16 kHz en interne.
- Sortie : `voix_1`, `voix_2` (WAV mono 16 bits, 44,1 kHz), `frequence`, `duree_s`, `temps_traitement_s`.
- Erreur : `ErreurSeparation`.
- Les longs fichiers sont traités par morceaux de 8 s avec 1 s de chevauchement (remise en ordre des voix et fondu inclus).

## Partie 3 – Segmentation (intégrée à la partie 2)

Décision du groupe : le découpage des longs fichiers reste dans `separation.py`
(morceaux de 8 s, 1 s de chevauchement, remise en ordre des voix, fondu).
La personne de la partie 3 rejoint le nettoyage (partie 4A).

## Partie 4A – Réparation (Kevin) · `moteur_vocal/reparation.py`

```python
reparer_voix(chemin_wav, intensite=60, options=None, dossier_sortie=None, progression=None) -> dict
```

- Entrée : `voix_1` ou `voix_2` de la partie 2.
- Traitements : filtre passe-haut 80 Hz, filtre 50 Hz (et 100, 150 Hz), réduction du bruit de fond.
- `intensite` : 0 à 100, force de la réduction de bruit (le curseur de l'interface).
- `options` : `{"passe_haut": bool, "filtre_50hz": bool, "bruit": bool}` (tout activé par défaut).
- Sortie : `chemin_wav` (`<nom>_repare.wav`, même fréquence), `chemin_original`, `frequence`, `duree_s`, `traitements`, `bruit_avant_db`, `bruit_apres_db`.
- Erreur : `ErreurReparation`.

## Partie 4B – Amélioration (Polastri) · `moteur_vocal/amelioration.py`

```python
ameliorer_voix(chemin_wav, intensite=60, options=None, dossier_sortie=None, progression=None) -> dict
```

- Entrée : `chemin_wav` renvoyé par la partie 4A.
- Traitements : égalisation, compression, normalisation.
- `options` : `{"egalisation": bool, "compression": bool, "normalisation": bool}`.
- `intensite` : 0 à 100, force de l'égalisation et de la compression (la normalisation s'applique toujours).
- Sortie : `chemin_wav` (`<nom>_propre.wav`, 44,1 kHz, -16 LUFS), `chemin_original`, `frequence`, `duree_s`, `traitements`, `volume_lufs`.
- Erreur : `ErreurAmelioration`.

## Partie 4 – Fonction unique pour l'interface · `moteur_vocal/nettoyage.py` (livrée avec la 4B)

```python
nettoyer_voix(chemin_wav, intensite, options=None, dossier_sortie=None, progression=None) -> dict
```

Appelle simplement `reparer_voix` puis `ameliorer_voix`. L'original reste
intact pour la comparaison avant/après.

- `options` réunit les clés de 4A et de 4B.
- Sortie : `chemin_wav` (final), `chemin_original`, `chemin_repare`, `frequence`, `duree_s`, `traitements`, `bruit_avant_db`, `bruit_apres_db`, `volume_lufs`.
- Erreur : `ErreurNettoyage` (reprend le message de la partie qui a échoué).

## Partie 5 – Interface (Minela)

Un seul écran (PySide6, thème sombre vert sauge) : `interface/fenetre.py`, lancé par `python lancer_interface.py`.

- Appelle `importer_audio`, `separer_voix` puis `nettoyer_voix` (une fois par voix), chacun dans un fil séparé pour que la fenêtre ne se fige pas.
- Utilise `progression(pourcentage, message)` pour ses barres, et affiche tel quel le message des erreurs `Erreur…`.
- Écoute avant/après : « Avant » = `voix_1` / `voix_2` de la partie 2, « Après » = `chemin_wav` de `nettoyer_voix`.
- Chaque nettoyage écrit dans un nouveau sous-dossier `essai_HHMMSS` (Windows refuse de réécrire un fichier en cours de lecture).
- Export : copie en WAV, ou conversion en MP3 (pydub + FFmpeg), dans le dossier choisi.

**Pour le groupe 3** : `FenetreMoteurVocal` est un `QWidget` à placer dans la fenêtre finale. Le bouton « Envoyer au montage » émet le signal `pistes_pretes(dict)` avec `{"voix_1", "voix_2", "frequence"}` ; la méthode `pistes_propres()` renvoie la même chose.

## Partie 6 – Intégration et communication (Mélie) · `moteur_vocal/chaine.py`

```python
traiter_enregistrement(chemin_fichier, intensite=60, options=None, dossier_projet=None, progression=None) -> dict
pistes_pour_montage(resultat) -> list[dict]
ecrire_manifeste(pistes, dossier, source=None) -> str
lire_manifeste(chemin_json) -> list[dict]
verifier_contrat() -> dict
verifier_installation() -> dict
```

- `traiter_enregistrement` enchaîne import → séparation → nettoyage des deux voix, sans interface. Les fichiers sont rangés dans `AudioVision_projet/1_import`, `2_separation`, `3_nettoyage`.
- Entre deux étapes, elle vérifie que les fichiers attendus existent et ne sont pas vides.
- `verifier_contrat` contrôle que chaque partie poussée a la bonne fonction et les bons paramètres : à lancer après chaque `git pull` avec `python -m moteur_vocal.chaine --verifier`.
- Erreur : `ErreurChaine` (reprend le message de l'étape qui a échoué).

## Sortie vers le groupe 2

Fiche de chaque piste (contrat 7.1 du cahier des charges) :

```json
{"id": "voix_1", "nom": "Voix 1", "chemin": "3_nettoyage/voix_1_propre.wav",
 "format": "wav", "frequence": 44100, "canaux": 1, "duree_s": 754.2}
```

Le fichier `pistes_groupe1.json`, écrit à la racine du projet, contient les deux fiches avec des chemins **relatifs** : le groupe 2 le lit avec `lire_manifeste()`. Dans l'interface, le bouton « Envoyer au montage » l'écrit aussi et l'ajoute au signal `pistes_pretes` (clés `pistes` et `manifeste`).

Ancienne description, toujours valable :

Les deux WAV nettoyés (mono, 16 bits, 44,1 kHz), nommés `voix_1_propre.wav` et `voix_2_propre.wav`.
