# AudioVision Studio – Moteur vocal (Groupe 1)

Import, séparation, segmentation et nettoyage des voix, puis interface.
Ce que chaque partie reçoit et renvoie est fixé dans **CONTRAT.md**.

## Qui s'occupe de quels fichiers

| Partie | Responsable | Fichiers |
|---|---|---|
| 1. Import | Juliette | `moteur_vocal/import_audio.py`, `tests/test_import_audio.py`, `requirements-import.txt` |
| 2. Séparation | Bidias | `moteur_vocal/separation.py`, `tests/test_separation.py`, `requirements-separation.txt` |
| 3. Segmentation | intégrée à la séparation | (dans `moteur_vocal/separation.py`) |
| 4A. Réparation | Kevin | `moteur_vocal/reparation.py`, `tests/test_reparation.py`, `requirements-reparation.txt` |
| 4B. Amélioration | Polastri | `moteur_vocal/amelioration.py`, `moteur_vocal/nettoyage.py`, `tests/test_amelioration.py`, `requirements-amelioration.txt` |
| 7. Tests et documentation | Tatiana | `validation/`, `lancer_tests.py`, `requirements-validation.txt`, rapport technique |
| 6. Intégration | Mélie | `moteur_vocal/chaine.py`, `tests/test_chaine.py`, `requirements-chaine.txt` |
| 5. Interface | Minela | dossier `interface/`, `lancer_interface.py`, `tests/test_interface.py`, `requirements-interface.txt` |
| Commun | livré avec l'import | `README.md`, `CONTRAT.md`, `.gitignore`, `moteur_vocal/__init__.py`, `exemple_chaine.py` |

Chacun ne modifie que **ses** fichiers : il n'y a donc jamais de conflit Git.

## Ordre des envois

1. Juliette pousse la partie import **avec les fichiers communs** : c'est elle qui crée la structure du dépôt.
2. Bidias fait `git pull`, copie ses fichiers aux mêmes emplacements, puis pousse. Rien d'autre à modifier : la séparation lit directement le `chemin_wav` renvoyé par l'import.
3. Kevin fait `git pull`, copie ses fichiers (dont ce README et CONTRAT.md mis à jour pour le découpage 4A / 4B), puis pousse.
4. Polastri (4B) fait `git pull` **après le push de Kevin**, copie ses fichiers (dont `nettoyage.py`, qui appelle la 4A), puis pousse.
5. Minela (interface) fait `git pull`, copie ses fichiers, puis pousse.
6. Mélie (intégration) fait `git pull` en dernier, copie ses fichiers (dont ce README et CONTRAT.md à jour), puis pousse et vérifie que tout s'emboîte :

```bash
python -m moteur_vocal.chaine --verifier
python tests/test_chaine.py
```

7. Tatiana (tests et documentation) fait `git pull` en dernier, copie ses fichiers (dont ce README), puis pousse.

## Tests et validation

```bash
python lancer_tests.py                                   # tous les tests automatiques
python validation/creer_scenarios.py --voix-a a.wav --voix-b b.wav
python validation/valider.py                             # mesures à recopier dans le rapport
python validation/valider.py --fichier conversation.mp3  # enregistrement réel (S5)
```

Les scénarios générés (`validation/scenarios/`) ne sont pas envoyés sur Git
(fichiers WAV lourds) ; seuls les résultats en JSON le sont.

## Traiter un fichier sans l'interface

```bash
python -m moteur_vocal.chaine mon_enregistrement.mp3 60
```

Résultat : un dossier `AudioVision_projet` avec les deux voix propres et
`pistes_groupe1.json`, le fichier que lit le groupe 2.

## Lancer l'application

```bash
pip install -r requirements-import.txt -r requirements-separation.txt -r requirements-reparation.txt -r requirements-amelioration.txt -r requirements-interface.txt
python lancer_interface.py
```

Si une partie n'est pas encore poussée, l'interface s'ouvre quand même et
affiche un message clair au moment d'utiliser l'étape manquante.

```bash
git clone <adresse-du-depot>
cd audiovision-moteur-vocal
git checkout -b partie-separation    # ou partie-import, etc.
```

## Livrer sa partie

```bash
git add moteur_vocal/import_audio.py tests/test_import_audio.py requirements-import.txt
git commit -m "Partie import : vérification et conversion en WAV"
git push -u origin partie-import
```

Puis on ouvre une *pull request* vers `main`. Avant de fusionner, on vérifie que les tests de la partie passent.

## Installer et tester

Il faut **FFmpeg** installé sur l'ordinateur (pour lire MP3, M4A, …).

```bash
pip install -r requirements-import.txt
pip install -r requirements-separation.txt
python tests/test_import_audio.py
python tests/test_separation.py
python exemple_chaine.py mon_enregistrement.mp3
```

Au premier lancement de la séparation, le modèle Conv-TasNet est téléchargé
depuis Hugging Face (connexion Internet nécessaire), puis gardé en cache.

## Lancer l'application en un clic (Windows)

Double-cliquez sur **`Lancer_AudioVision.bat`**. Au premier lancement, il
installe ce qui manque (Python, FFmpeg, bibliothèques, modèle d'IA), ce qui
peut prendre 5 à 15 minutes ; les fois suivantes, l'application s'ouvre
directement. Après un `git pull` qui change les dépendances, il les met à
jour tout seul.

`Creer_raccourci_bureau.bat` ajoute une icône « AudioVision Studio » sur le
bureau. En cas de souci, `Lancer_AudioVision.bat --console` affiche les
messages d'erreur.
