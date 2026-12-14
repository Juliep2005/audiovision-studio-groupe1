"""
AudioVision Studio – Groupe 1, partie 5 : interface du moteur vocal.

Un seul écran, qui suit les étapes : Importer → Séparer → Nettoyer → Exporter.
Elle appelle les fonctions des autres parties, telles que fixées dans CONTRAT.md :
    importer_audio (Juliette), separer_voix (Bidias),
    nettoyer_voix  (Kevin + Polastri).

Pour le groupe 3, qui assemble l'application finale :
    FenetreMoteurVocal est un QWidget qu'on peut placer dans n'importe quelle
    fenêtre. Quand l'utilisateur clique « Envoyer au montage », il émet le
    signal `pistes_pretes(dict)` :
        {"voix_1": chemin, "voix_2": chemin, "frequence": 44100}
    Les mêmes informations sont disponibles avec la méthode pistes_propres().
"""

import os
import shutil
import time

from PySide6.QtCore import QStandardPaths, Qt, QUrl, Signal
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtWidgets import (QButtonGroup, QFileDialog, QFrame, QGridLayout,
                               QHBoxLayout, QLabel, QProgressBar, QPushButton,
                               QScrollArea, QSizePolicy, QSlider, QVBoxLayout,
                               QWidget)

from interface.composants import (EXTENSIONS_AUDIO, BoutonLecture, CarteOption,
                                  FormeOnde, IndicateurEtape, ZoneDepot,
                                  ligne_info)
from interface.taches import Tache, calculer_enveloppe
from interface.theme import C, COULEURS_VOIX

OPTIONS_NETTOYAGE = (
    ("bruit", "Réduction du bruit", "Souffle, fond sonore"),
    ("filtre_50hz", "Filtre 50 Hz", "Ronflement électrique"),
    ("passe_haut", "Coupe des graves", "Chocs, vibrations"),
    ("egalisation", "Égalisation", "Clarté de la voix"),
    ("compression", "Compression", "Volume plus régulier"),
    ("normalisation", "Normalisation", "Même volume pour les 2 voix"),
)


def charger_fonctions():
    """Récupère les fonctions des autres parties ; celles absentes valent None."""
    fonctions = {"importer": None, "separer": None, "nettoyer": None}
    try:
        from moteur_vocal.import_audio import importer_audio
        fonctions["importer"] = importer_audio
    except Exception:
        pass
    try:
        from moteur_vocal.separation import separer_voix
        fonctions["separer"] = separer_voix
    except Exception:
        pass
    try:
        from moteur_vocal.nettoyage import nettoyer_voix
        fonctions["nettoyer"] = nettoyer_voix
    except Exception:
        pass
    return fonctions


def formater_temps(ms):
    secondes = max(0, int(ms // 1000))
    return f"{secondes // 60:02d}:{secondes % 60:02d}"


def carte(titre=None):
    """Panneau arrondi avec un titre optionnel ; renvoie (cadre, disposition)."""
    cadre = QFrame()
    cadre.setObjectName("carte")
    disposition = QVBoxLayout(cadre)
    disposition.setContentsMargins(20, 18, 20, 20)
    disposition.setSpacing(12)
    if titre:
        etiquette = QLabel(titre)
        etiquette.setObjectName("titreCarte")
        disposition.addWidget(etiquette)
    return cadre, disposition


class PisteVoix(QFrame):
    """Une piste : bouton lecture, nom, temps et forme d'onde, avec son lecteur."""

    lecture_demarree = Signal(object)

    def __init__(self, cle, nom, parent=None):
        super().__init__(parent)
        self.cle = cle
        self.setObjectName("encadre")
        couleur, couleur_reste = COULEURS_VOIX[cle]
        disposition = QHBoxLayout(self)
        disposition.setContentsMargins(14, 12, 14, 12)
        disposition.setSpacing(14)

        self.bouton = BoutonLecture(couleur)
        self.bouton.clicked.connect(self.basculer_lecture)
        colonne = QVBoxLayout()
        colonne.setSpacing(6)
        haut = QHBoxLayout()
        self.nom = QLabel(nom)
        self.nom.setStyleSheet(f"color: {couleur}; font-weight: 600;")
        self.temps = QLabel("00:00 / 00:00")
        self.temps.setObjectName("doux")
        haut.addWidget(self.nom)
        haut.addStretch(1)
        haut.addWidget(self.temps)
        self.onde = FormeOnde((couleur, couleur_reste))
        self.onde.position_demandee.connect(self._aller_a)
        colonne.addLayout(haut)
        colonne.addWidget(self.onde)
        disposition.addWidget(self.bouton)
        disposition.addLayout(colonne, 1)

        self.sortie_audio = QAudioOutput(self)
        self.lecteur = QMediaPlayer(self)
        self.lecteur.setAudioOutput(self.sortie_audio)
        self.lecteur.positionChanged.connect(self._position_changee)
        self.lecteur.durationChanged.connect(self._position_changee)
        self.lecteur.playbackStateChanged.connect(self._etat_change)
        self.chemin = None
        self.vider()

    # --- commandes ---
    def charger(self, chemin, enveloppe, garder_position=True):
        """Charge un fichier ; garde la position et la lecture si demandé."""
        position = self.lecteur.position() if garder_position else 0
        jouait = self.en_lecture()
        self.lecteur.stop()
        self.chemin = chemin
        self.lecteur.setSource(QUrl.fromLocalFile(chemin))
        self.onde.definir_enveloppe(enveloppe)
        self.bouton.setEnabled(True)
        if position:
            self.lecteur.setPosition(position)
        if jouait:
            self.lecteur.play()
        self._position_changee()

    def vider(self):
        """Libère le fichier (indispensable avant de le réécrire sous Windows)."""
        self.lecteur.stop()
        self.lecteur.setSource(QUrl())
        self.chemin = None
        self.onde.definir_enveloppe([])
        self.onde.definir_avancement(0)
        self.bouton.setEnabled(False)
        self.bouton.definir_lecture(False)
        self.temps.setText("00:00 / 00:00")

    def en_lecture(self):
        return self.lecteur.playbackState() == QMediaPlayer.PlaybackState.PlayingState

    def pause(self):
        if self.en_lecture():
            self.lecteur.pause()

    def basculer_lecture(self):
        if not self.chemin:
            return
        if self.en_lecture():
            self.lecteur.pause()
        else:
            self.lecture_demarree.emit(self)
            self.lecteur.play()

    def _aller_a(self, ratio):
        if self.lecteur.duration() > 0:
            self.lecteur.setPosition(int(ratio * self.lecteur.duration()))

    # --- retours du lecteur ---
    def _position_changee(self, *_):
        duree = self.lecteur.duration()
        position = self.lecteur.position()
        self.temps.setText(f"{formater_temps(position)} / {formater_temps(duree)}")
        self.onde.definir_avancement(position / duree if duree > 0 else 0)

    def _etat_change(self, *_):
        self.bouton.definir_lecture(self.en_lecture())


class FenetreMoteurVocal(QWidget):
    """L'écran complet du moteur vocal."""

    pistes_pretes = Signal(dict)

    def __init__(self, fonctions=None, parent=None):
        super().__init__(parent)
        self.setObjectName("racine")
        self.fonctions = fonctions or charger_fonctions()
        self._tache = None
        self._debut_tache = 0.0
        # État du parcours
        self.infos_import = None       # dict renvoyé par importer_audio
        self.voix = None               # dict renvoyé par separer_voix
        self.nettoyage = None          # {"voix_1": dict, "voix_2": dict}
        self.reglages_nettoyage = None # réglages utilisés pour le dernier nettoyage
        self.exporte = False
        self.enveloppes = {"avant": {}, "apres": {}}
        self.mode = "apres"
        self._construire()
        self._mettre_a_jour()

    # ------------------------------------------------------------------ UI
    def _construire(self):
        externe = QVBoxLayout(self)
        externe.setContentsMargins(0, 0, 0, 0)
        externe.setSpacing(0)
        externe.addWidget(self._entete())

        defilement = QScrollArea()
        defilement.setWidgetResizable(True)
        defilement.setFrameShape(QFrame.Shape.NoFrame)
        contenu = QWidget()
        contenu.setObjectName("racine")
        corps = QVBoxLayout(contenu)
        corps.setContentsMargins(28, 22, 28, 28)
        corps.setSpacing(18)
        defilement.setWidget(contenu)
        externe.addWidget(defilement, 1)

        corps.addWidget(self._bandeau())
        corps.addLayout(self._barre_etapes())

        colonnes = QHBoxLayout()
        colonnes.setSpacing(18)
        gauche = QVBoxLayout()
        gauche.setSpacing(18)
        gauche.addWidget(self._carte_import())
        gauche.addWidget(self._carte_separation())
        gauche.addStretch(1)
        conteneur_gauche = QWidget()
        conteneur_gauche.setLayout(gauche)
        conteneur_gauche.setFixedWidth(340)
        gauche.setContentsMargins(0, 0, 0, 0)
        droite = QVBoxLayout()
        droite.setSpacing(18)
        droite.setContentsMargins(0, 0, 0, 0)
        droite.addWidget(self._carte_pistes())
        droite.addWidget(self._carte_nettoyage())
        droite.addStretch(1)
        colonnes.addWidget(conteneur_gauche, 0, Qt.AlignmentFlag.AlignTop)
        colonnes.addLayout(droite, 1)
        corps.addLayout(colonnes)
        corps.addWidget(self._barre_export())
        corps.addStretch(1)

    def _entete(self):
        cadre = QFrame()
        cadre.setObjectName("entete")
        disposition = QHBoxLayout(cadre)
        disposition.setContentsMargins(28, 12, 28, 12)
        logo = QLabel("▮▮▮")
        logo.setFixedSize(36, 36)
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo.setStyleSheet(f"background: {C['sauge_fonce']}; color: {C['blanc_casse']};"
                           "border-radius: 10px; font-size: 7pt; letter-spacing: 1px;")
        titres = QVBoxLayout()
        titres.setSpacing(0)
        titre = QLabel("AudioVision Studio")
        titre.setObjectName("titreApp")
        sous_titre = QLabel("Module 1 · Moteur vocal")
        sous_titre.setObjectName("doux")
        titres.addWidget(titre)
        titres.addWidget(sous_titre)
        local = QLabel("●  Traitement local · aucun envoi en ligne")
        local.setObjectName("doux")
        disposition.addWidget(logo)
        disposition.addSpacing(10)
        disposition.addLayout(titres)
        disposition.addStretch(1)
        disposition.addWidget(local)
        return cadre

    def _bandeau(self):
        self.bandeau = QFrame()
        disposition = QHBoxLayout(self.bandeau)
        disposition.setContentsMargins(16, 10, 10, 10)
        self.bandeau_texte = QLabel()
        self.bandeau_texte.setWordWrap(True)
        fermer = QPushButton("×")
        fermer.setObjectName("fermer")
        fermer.setAccessibleName("Fermer le message")
        fermer.clicked.connect(self.bandeau.hide)
        disposition.addWidget(self.bandeau_texte, 1)
        disposition.addWidget(fermer)
        self.bandeau.hide()
        return self.bandeau

    def afficher_message(self, texte, genre="info"):
        """genre : 'erreur', 'alerte', 'succes' ou 'info'."""
        couleurs = {
            "erreur": (C["erreur_fond"], C["erreur"]),
            "alerte": (C["alerte_fond"], C["alerte"]),
            "succes": (C["succes_fond"], C["sauge"]),
            "info": (C["panneau"], C["texte"]),
        }
        fond, texte_couleur = couleurs.get(genre, couleurs["info"])
        self.bandeau.setStyleSheet(
            f"QFrame {{ background: {fond}; border-radius: 10px; }}"
            f"QLabel {{ color: {texte_couleur}; }}")
        self.bandeau_texte.setText(texte)
        self.bandeau.show()

    def _barre_etapes(self):
        disposition = QHBoxLayout()
        disposition.setSpacing(10)
        self.etapes = {
            "importer": IndicateurEtape(1, "Importer", "Choisir un fichier"),
            "separer": IndicateurEtape(2, "Séparer", "2 voix"),
            "nettoyer": IndicateurEtape(3, "Nettoyer", "Bruit et clarté"),
            "exporter": IndicateurEtape(4, "Exporter", "WAV ou MP3"),
        }
        for etape in self.etapes.values():
            disposition.addWidget(etape)
        return disposition

    def _carte_import(self):
        cadre, disposition = carte("1. Importer")
        self.zone_depot = ZoneDepot()
        self.zone_depot.fichier_choisi.connect(self.importer)
        self.zone_depot.parcourir_demande.connect(self._parcourir)
        disposition.addWidget(self.zone_depot)

        self.fiche = QFrame()
        self.fiche.setObjectName("encadre")
        fiche = QVBoxLayout(self.fiche)
        fiche.setContentsMargins(14, 12, 14, 12)
        fiche.setSpacing(8)
        haut = QHBoxLayout()
        self.nom_fichier = QLabel()
        self.nom_fichier.setStyleSheet("font-weight: 600;")
        self.nom_fichier.setWordWrap(True)
        valide = QLabel("✓ Valide")
        valide.setObjectName("succes")
        haut.addWidget(self.nom_fichier, 1)
        haut.addWidget(valide, 0, Qt.AlignmentFlag.AlignTop)
        fiche.addLayout(haut)
        grille = QGridLayout()
        grille.setHorizontalSpacing(12)
        grille.setVerticalSpacing(6)
        self.infos_labels = {}
        for i, (cle, libelle) in enumerate((("duree", "Durée"), ("format", "Format"),
                                            ("frequence", "Fréquence"), ("canaux", "Canaux"))):
            widget, valeur = ligne_info(libelle)
            self.infos_labels[cle] = valeur
            grille.addWidget(widget, i // 2, i % 2)
        fiche.addLayout(grille)
        self.avertissements = QLabel()
        self.avertissements.setObjectName("alerte")
        self.avertissements.setWordWrap(True)
        fiche.addWidget(self.avertissements)
        disposition.addWidget(self.fiche)

        self.progression_import = QProgressBar()
        self.progression_import.setTextVisible(False)
        self.statut_import = QLabel()
        self.statut_import.setObjectName("doux")
        disposition.addWidget(self.progression_import)
        disposition.addWidget(self.statut_import)
        return cadre

    def _carte_separation(self):
        cadre, disposition = carte("2. Séparer les voix")
        explication = QLabel("Le modèle d'IA isole chaque personne dans sa propre piste.")
        explication.setObjectName("doux")
        explication.setWordWrap(True)
        disposition.addWidget(explication)
        self.progression_separation = QProgressBar()
        self.progression_separation.setTextVisible(False)
        self.progression_separation.setValue(0)
        disposition.addWidget(self.progression_separation)
        ligne = QHBoxLayout()
        self.statut_separation = QLabel("En attente d'un fichier")
        self.statut_separation.setObjectName("doux")
        self.statut_separation.setWordWrap(True)
        self.temps_separation = QLabel()
        self.temps_separation.setObjectName("doux")
        ligne.addWidget(self.statut_separation, 1)
        ligne.addWidget(self.temps_separation)
        disposition.addLayout(ligne)
        self.bouton_separer = QPushButton("Séparer les voix")
        self.bouton_separer.setObjectName("principal")
        self.bouton_separer.setCursor(Qt.CursorShape.PointingHandCursor)
        self.bouton_separer.clicked.connect(self.separer)
        disposition.addWidget(self.bouton_separer)
        return cadre

    def _carte_pistes(self):
        cadre, disposition = carte()
        haut = QHBoxLayout()
        titre = QLabel("Pistes séparées")
        titre.setObjectName("titreCarte")
        haut.addWidget(titre)
        haut.addStretch(1)
        segments = QFrame()
        segments.setStyleSheet(f"QFrame {{ background: {C['panneau_fonce']}; border-radius: 10px; }}")
        disposition_segments = QHBoxLayout(segments)
        disposition_segments.setContentsMargins(4, 4, 4, 4)
        disposition_segments.setSpacing(4)
        self.groupe_mode = QButtonGroup(self)
        self.bouton_avant = QPushButton("Avant")
        self.bouton_apres = QPushButton("Après")
        for bouton, mode in ((self.bouton_avant, "avant"), (self.bouton_apres, "apres")):
            bouton.setObjectName("segment")
            bouton.setProperty("voix", mode)
            bouton.setCheckable(True)
            bouton.setCursor(Qt.CursorShape.PointingHandCursor)
            self.groupe_mode.addButton(bouton)
            disposition_segments.addWidget(bouton)
            bouton.clicked.connect(lambda _=False, m=mode: self.changer_mode(m))
        haut.addWidget(segments)
        disposition.addLayout(haut)

        self.pistes = {"voix_1": PisteVoix("voix_1", "Voix 1"),
                       "voix_2": PisteVoix("voix_2", "Voix 2")}
        for piste in self.pistes.values():
            piste.lecture_demarree.connect(self._une_seule_lecture)
            disposition.addWidget(piste)
        self.note_mode = QLabel()
        self.note_mode.setObjectName("doux")
        self.note_mode.setWordWrap(True)
        disposition.addWidget(self.note_mode)
        return cadre

    def _carte_nettoyage(self):
        cadre, disposition = carte("3. Nettoyer et améliorer")
        ligne = QHBoxLayout()
        ligne.setSpacing(14)
        libelle = QLabel("Intensité du traitement")
        libelle.setStyleSheet("font-weight: 500;")
        self.curseur = QSlider(Qt.Orientation.Horizontal)
        self.curseur.setRange(0, 100)
        self.curseur.setValue(60)
        self.curseur.setAccessibleName("Intensité du traitement")
        self.valeur_intensite = QLabel("60 %")
        self.valeur_intensite.setObjectName("intensite")
        self.valeur_intensite.setFixedWidth(48)
        self.valeur_intensite.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.curseur.valueChanged.connect(self._reglage_change)
        ligne.addWidget(libelle)
        ligne.addWidget(self.curseur, 1)
        ligne.addWidget(self.valeur_intensite)
        disposition.addLayout(ligne)

        grille = QGridLayout()
        grille.setSpacing(10)
        self.options = {}
        for i, (cle, titre, aide) in enumerate(OPTIONS_NETTOYAGE):
            option = CarteOption(titre, aide)
            option.interrupteur.toggled.connect(self._reglage_change)
            self.options[cle] = option
            grille.addWidget(option, i // 3, i % 3)
        disposition.addLayout(grille)

        self.progression_nettoyage = QProgressBar()
        self.progression_nettoyage.setTextVisible(False)
        disposition.addWidget(self.progression_nettoyage)
        bas = QHBoxLayout()
        self.statut_nettoyage = QLabel()
        self.statut_nettoyage.setObjectName("doux")
        self.statut_nettoyage.setWordWrap(True)
        self.bouton_nettoyer = QPushButton("Appliquer le nettoyage")
        self.bouton_nettoyer.setObjectName("principal")
        self.bouton_nettoyer.setCursor(Qt.CursorShape.PointingHandCursor)
        self.bouton_nettoyer.clicked.connect(self.nettoyer)
        bas.addWidget(self.statut_nettoyage, 1)
        bas.addWidget(self.bouton_nettoyer)
        disposition.addLayout(bas)
        return cadre

    def _barre_export(self):
        cadre, disposition_carte = carte()
        ligne = QHBoxLayout()
        ligne.setSpacing(14)
        titre = QLabel("4. Exporter")
        titre.setObjectName("titreCarte")
        ligne.addWidget(titre)
        self.groupe_format = QButtonGroup(self)
        self.formats = {}
        for nom in ("WAV", "MP3"):
            bouton = QPushButton(nom)
            bouton.setObjectName("format")
            bouton.setCheckable(True)
            bouton.setCursor(Qt.CursorShape.PointingHandCursor)
            self.groupe_format.addButton(bouton)
            self.formats[nom] = bouton
            ligne.addWidget(bouton)
        self.formats["WAV"].setChecked(True)
        self.dossier_export = os.path.join(
            QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation),
            "AudioVision")
        self.bouton_dossier = QPushButton()
        self.bouton_dossier.setObjectName("neutre")
        self.bouton_dossier.setCursor(Qt.CursorShape.PointingHandCursor)
        self.bouton_dossier.setToolTip("Choisir le dossier d'export")
        self.bouton_dossier.clicked.connect(self._choisir_dossier)
        self.bouton_dossier.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        ligne.addWidget(self.bouton_dossier)
        ligne.addStretch(1)
        self.bouton_montage = QPushButton("Envoyer au montage")
        self.bouton_montage.setObjectName("secondaire")
        self.bouton_montage.setCursor(Qt.CursorShape.PointingHandCursor)
        self.bouton_montage.clicked.connect(self.envoyer_au_montage)
        self.bouton_exporter = QPushButton("Exporter les pistes")
        self.bouton_exporter.setObjectName("principal")
        self.bouton_exporter.setCursor(Qt.CursorShape.PointingHandCursor)
        self.bouton_exporter.clicked.connect(self.exporter)
        ligne.addWidget(self.bouton_montage)
        ligne.addWidget(self.bouton_exporter)
        disposition_carte.addLayout(ligne)
        self.progression_export = QProgressBar()
        self.progression_export.setTextVisible(False)
        disposition_carte.addWidget(self.progression_export)
        self.statut_export = QLabel()
        self.statut_export.setObjectName("doux")
        disposition_carte.addWidget(self.statut_export)
        self._afficher_dossier()
        return cadre

    # ------------------------------------------------------------ état
    def occupe(self):
        return self._tache is not None and self._tache.isRunning()

    def _mettre_a_jour(self):
        """Active ou grise chaque élément selon l'étape où l'on est."""
        occupe = self.occupe()
        a_fichier = self.infos_import is not None
        a_voix = self.voix is not None
        a_nettoyage = self.nettoyage is not None

        self.zone_depot.setEnabled(not occupe)
        self.fiche.setVisible(a_fichier)
        self.bouton_separer.setEnabled(a_fichier and not occupe and self.fonctions["separer"] is not None)
        self.bouton_separer.setText("Relancer la séparation" if a_voix else "Séparer les voix")

        for option in self.options.values():
            option.interrupteur.setEnabled(a_voix and not occupe)
        self.curseur.setEnabled(a_voix and not occupe)
        reglages_modifies = a_nettoyage and self._reglages() != self.reglages_nettoyage
        self.bouton_nettoyer.setEnabled(
            a_voix and not occupe and self.fonctions["nettoyer"] is not None
            and (not a_nettoyage or reglages_modifies))
        if a_nettoyage and reglages_modifies and not occupe:
            self.statut_nettoyage.setText("Réglages modifiés : cliquez sur « Appliquer » pour réécouter.")

        self.bouton_avant.setEnabled(a_voix)
        self.bouton_apres.setEnabled(a_nettoyage)
        if not a_nettoyage and self.mode == "apres":
            self.mode = "avant"
        (self.bouton_apres if self.mode == "apres" else self.bouton_avant).setChecked(True)
        if not a_voix:
            self.note_mode.setText("Les deux voix apparaîtront ici après la séparation.")
        elif not a_nettoyage:
            self.note_mode.setText("Voix séparées, avant nettoyage. Réglez le nettoyage puis cliquez sur « Appliquer ».")
        elif self.mode == "avant":
            self.note_mode.setText("Vous écoutez le son d'origine, avant nettoyage.")
        else:
            self.note_mode.setText("Vous écoutez le son nettoyé. Cliquez sur « Avant » pour comparer.")

        for bouton in (*self.formats.values(), self.bouton_dossier):
            bouton.setEnabled(not occupe)
        self.bouton_exporter.setEnabled(a_nettoyage and not occupe)
        self.bouton_montage.setEnabled(a_nettoyage and not occupe)

        # Barre d'étapes
        self.etapes["importer"].definir_etat(
            "fait" if a_fichier else "actif",
            "Fichier validé" if a_fichier else "Choisir un fichier")
        self.etapes["separer"].definir_etat(
            "fait" if a_voix else ("actif" if a_fichier else "attente"),
            "2 voix extraites" if a_voix else "2 voix")
        self.etapes["nettoyer"].definir_etat(
            "fait" if a_nettoyage and not reglages_modifies else ("actif" if a_voix else "attente"),
            "Voix nettoyées" if a_nettoyage else "Bruit et clarté")
        self.etapes["exporter"].definir_etat(
            "fait" if self.exporte else ("actif" if a_nettoyage else "attente"),
            "Pistes exportées" if self.exporte else "WAV ou MP3")

    def _reglages(self):
        return (self.curseur.value(),
                tuple(sorted((cle, opt.interrupteur.isChecked()) for cle, opt in self.options.items())))

    def _reglage_change(self, *_):
        self.valeur_intensite.setText(f"{self.curseur.value()} %")
        self._mettre_a_jour()

    def _une_seule_lecture(self, piste_qui_joue):
        for piste in self.pistes.values():
            if piste is not piste_qui_joue:
                piste.pause()

    def _liberer_fichiers(self):
        for piste in self.pistes.values():
            piste.vider()

    def _lancer(self, fonction, barre, statut, en_cas_de_succes, en_cas_d_echec=None):
        """Démarre une tâche en arrière-plan reliée à une barre et un texte."""
        self.bandeau.hide()
        barre.setValue(0)
        self._debut_tache = time.time()
        tache = Tache(fonction, self)
        tache.progression.connect(lambda p, m: (barre.setValue(p), statut.setText(m)))
        tache.terminee.connect(en_cas_de_succes)
        tache.echec.connect(lambda message: self._echec(message, barre, statut))
        if en_cas_d_echec is not None:
            tache.echec.connect(en_cas_d_echec)
        tache.finished.connect(self._tache_finie)
        self._tache = tache
        tache.start()
        self._mettre_a_jour()

    def _tache_finie(self):
        if self._tache is not None:
            self._tache.deleteLater()
        self._tache = None
        self._mettre_a_jour()

    def _echec(self, message, barre, statut):
        barre.setValue(0)
        statut.setText("Échec")
        self.afficher_message(message, "erreur")

    def _partie_absente(self, nom):
        self.afficher_message(
            f"La partie « {nom} » n'est pas encore installée. Faites un « git pull » "
            f"et installez ses dépendances.", "alerte")

    # ------------------------------------------------------------ étape 1
    def _parcourir(self):
        filtre = "Fichiers audio (" + " ".join(f"*{e}" for e in EXTENSIONS_AUDIO) + ")"
        chemin, _ = QFileDialog.getOpenFileName(self, "Choisir un enregistrement", "", filtre)
        if chemin:
            self.importer(chemin)

    def importer(self, chemin):
        if self.occupe():
            return
        if self.fonctions["importer"] is None:
            self._partie_absente("Import")
            return
        self._liberer_fichiers()
        self.infos_import = self.voix = self.nettoyage = self.reglages_nettoyage = None
        self.exporte = False
        self.enveloppes = {"avant": {}, "apres": {}}
        self.progression_separation.setValue(0)
        self.progression_nettoyage.setValue(0)
        self.statut_separation.setText("En attente")
        self.temps_separation.setText("")
        self.statut_nettoyage.setText("")
        self.statut_export.setText("")
        importer = self.fonctions["importer"]
        self._lancer(lambda progression: importer(chemin, progression=progression),
                     self.progression_import, self.statut_import, self._import_reussi)

    def _import_reussi(self, infos):
        self.infos_import = infos
        self.nom_fichier.setText(os.path.basename(infos.get("chemin_original", "")))
        self.infos_labels["duree"].setText(infos.get("duree_texte", ""))
        self.infos_labels["format"].setText(str(infos.get("format_origine", "")).upper())
        frequence = infos.get("frequence_origine", 0)
        self.infos_labels["frequence"].setText(f"{frequence / 1000:.1f} kHz".replace(".", ","))
        canaux = infos.get("canaux_origine", 0)
        self.infos_labels["canaux"].setText({1: "Mono", 2: "Stéréo"}.get(canaux, f"{canaux} canaux"))
        alertes = infos.get("avertissements") or []
        self.avertissements.setText("\n".join(f"⚠ {a}" for a in alertes))
        self.avertissements.setVisible(bool(alertes))
        self.statut_import.setText("Import terminé")
        self.statut_separation.setText("Prêt : cliquez sur « Séparer les voix »")

    # ------------------------------------------------------------ étape 2
    def separer(self):
        if self.occupe() or not self.infos_import:
            return
        if self.fonctions["separer"] is None:
            self._partie_absente("Séparation")
            return
        self._liberer_fichiers()
        self.voix = self.nettoyage = self.reglages_nettoyage = None
        self.exporte = False
        separer = self.fonctions["separer"]
        chemin = self.infos_import["chemin_wav"]

        def travail(progression):
            resultat = separer(chemin, progression=progression)
            enveloppes = {cle: calculer_enveloppe(resultat[cle]) for cle in ("voix_1", "voix_2")}
            return resultat, enveloppes

        self._lancer(travail, self.progression_separation, self.statut_separation,
                     self._separation_reussie)

    def _separation_reussie(self, donnees):
        resultat, enveloppes = donnees
        self.voix = resultat
        self.enveloppes = {"avant": enveloppes, "apres": {}}
        duree = time.time() - self._debut_tache
        self.statut_separation.setText("✓ Terminé · 2 voix trouvées")
        self.temps_separation.setText(f"{int(duree // 60)} min {int(duree % 60):02d} s")
        self.mode = "avant"
        self._charger_pistes(garder_position=False)
        self.statut_nettoyage.setText("Choisissez les réglages puis cliquez sur « Appliquer ».")

    # ------------------------------------------------------------ étape 3
    def nettoyer(self):
        if self.occupe() or not self.voix:
            return
        if self.fonctions["nettoyer"] is None:
            self._partie_absente("Nettoyage")
            return
        nettoyer = self.fonctions["nettoyer"]
        intensite = self.curseur.value()
        options = {cle: opt.interrupteur.isChecked() for cle, opt in self.options.items()}
        reglages = self._reglages()
        # Nouveau dossier à chaque essai : Windows refuse de réécrire un
        # fichier encore ouvert par le lecteur.
        dossier = os.path.join(os.path.dirname(self.voix["voix_1"]), "AudioVision_nettoyage",
                               time.strftime("essai_%H%M%S"))
        self._liberer_fichiers()

        def travail(progression):
            resultats, enveloppes = {}, {}
            for i, cle in enumerate(("voix_1", "voix_2")):
                def sous_progression(p, m, i=i, cle=cle):
                    progression(i * 50 + p / 2, f"{'Voix 1' if cle == 'voix_1' else 'Voix 2'} · {m}")
                resultats[cle] = nettoyer(self.voix[cle], intensite, options=options,
                                          dossier_sortie=dossier, progression=sous_progression)
                enveloppes[cle] = calculer_enveloppe(resultats[cle]["chemin_wav"])
            return resultats, enveloppes, reglages

        def echec_puis_recharger(message):
            self._charger_pistes(garder_position=False)

        self._lancer(travail, self.progression_nettoyage, self.statut_nettoyage,
                     self._nettoyage_reussi, echec_puis_recharger)

    def _nettoyage_reussi(self, donnees):
        resultats, enveloppes, reglages = donnees
        self.nettoyage = resultats
        self.reglages_nettoyage = reglages
        self.enveloppes["apres"] = enveloppes
        self.exporte = False
        r1 = resultats["voix_1"]
        texte = "✓ Nettoyage terminé"
        if "bruit_avant_db" in r1 and "bruit_apres_db" in r1:
            texte += f" · bruit de fond {r1['bruit_avant_db']:.0f} → {r1['bruit_apres_db']:.0f} dB"
        self.statut_nettoyage.setText(texte)
        self.mode = "apres"
        self._charger_pistes(garder_position=False)

    # ------------------------------------------------------------ écoute
    def _chemins_mode(self, mode):
        if mode == "apres" and self.nettoyage:
            return {cle: self.nettoyage[cle]["chemin_wav"] for cle in self.pistes}
        if self.voix:
            return {cle: self.voix[cle] for cle in self.pistes}
        return {}

    def _charger_pistes(self, garder_position=True):
        chemins = self._chemins_mode(self.mode)
        cle_mode = "apres" if self.mode == "apres" and self.nettoyage else "avant"
        for cle, piste in self.pistes.items():
            if cle in chemins:
                piste.charger(chemins[cle], self.enveloppes[cle_mode].get(cle, []), garder_position)
        self._mettre_a_jour()

    def changer_mode(self, mode):
        if mode == self.mode:
            return
        if mode == "apres" and not self.nettoyage:
            return
        self.mode = mode
        self._charger_pistes(garder_position=True)

    # ------------------------------------------------------------ étape 4
    def _afficher_dossier(self):
        nom = os.path.basename(self.dossier_export.rstrip("\\/")) or self.dossier_export
        self.bouton_dossier.setText(f"Dossier : {nom}")
        self.bouton_dossier.setToolTip(self.dossier_export)

    def _choisir_dossier(self):
        dossier = QFileDialog.getExistingDirectory(self, "Dossier d'export", self.dossier_export)
        if dossier:
            self.dossier_export = dossier
            self._afficher_dossier()

    def pistes_propres(self):
        """
        Les deux voix nettoyées (None si le nettoyage n'est pas fait) :
            {"voix_1": chemin, "voix_2": chemin, "frequence": 44100,
             "pistes": [fiches nom/chemin/fréquence/canaux/durée],   # partie 6
             "manifeste": chemin de pistes_groupe1.json}             # partie 6
        """
        if not self.nettoyage:
            return None
        resultat = {"voix_1": self.nettoyage["voix_1"]["chemin_wav"],
                    "voix_2": self.nettoyage["voix_2"]["chemin_wav"],
                    "frequence": self.nettoyage["voix_1"].get("frequence", 44100)}
        try:  # partie 6 (Mélie) : fiches complètes + manifeste pour le groupe 2
            from moteur_vocal.chaine import ecrire_manifeste, pistes_pour_montage
            pistes = pistes_pour_montage({"nettoyage": self.nettoyage})
            dossier = os.path.dirname(os.path.dirname(resultat["voix_1"]))
            resultat["pistes"] = pistes
            resultat["manifeste"] = ecrire_manifeste(
                pistes, dossier, source=(self.infos_import or {}).get("chemin_original"))
        except Exception:  # noqa: BLE001 – partie 6 absente : on garde l'essentiel
            pass
        return resultat

    def exporter(self):
        if self.occupe() or not self.nettoyage:
            return
        en_mp3 = self.formats["MP3"].isChecked()
        sources = self.pistes_propres()
        dossier = self.dossier_export

        def travail(progression):
            os.makedirs(dossier, exist_ok=True)
            produits = []
            for i, cle in enumerate(("voix_1", "voix_2")):
                progression(i * 50, f"Export de la {'voix 1' if cle == 'voix_1' else 'voix 2'}…")
                if en_mp3:
                    try:
                        from pydub import AudioSegment
                    except ImportError:
                        raise ErreurExport("L'export MP3 demande la bibliothèque pydub et FFmpeg.")
                    cible = os.path.join(dossier, f"{cle}.mp3")
                    try:
                        AudioSegment.from_wav(sources[cle]).export(cible, format="mp3", bitrate="192k")
                    except Exception:
                        raise ErreurExport("La conversion en MP3 a échoué. Vérifiez que FFmpeg est installé.")
                else:
                    cible = os.path.join(dossier, f"{cle}.wav")
                    try:
                        shutil.copyfile(sources[cle], cible)
                    except OSError:
                        raise ErreurExport(
                            "Impossible d'écrire dans le dossier choisi. "
                            "Le fichier est peut-être ouvert dans un autre programme.")
                produits.append(cible)
            progression(100, "Export terminé")
            return produits

        self._lancer(travail, self.progression_export, self.statut_export, self._export_reussi)

    def _export_reussi(self, produits):
        self.exporte = True
        noms = " · ".join(os.path.basename(p) for p in produits)
        self.statut_export.setText(f"✓ {noms} → {self.dossier_export}")
        self.afficher_message(f"Pistes exportées dans {self.dossier_export}", "succes")

    def envoyer_au_montage(self):
        pistes = self.pistes_propres()
        if not pistes:
            return
        self.pistes_pretes.emit(pistes)
        self.afficher_message("Les deux voix nettoyées ont été transmises au module de montage.", "succes")

    def fermer_proprement(self):
        """À appeler avant de fermer : arrête la lecture."""
        for piste in self.pistes.values():
            piste.vider()


class ErreurExport(Exception):
    """Erreur d'export, avec un message prêt à montrer à l'utilisateur."""
