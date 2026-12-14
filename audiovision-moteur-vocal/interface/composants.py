"""
Composants graphiques réutilisables de l'interface :
    IndicateurEtape : une étape de la barre de progression du haut
    ZoneDepot       : zone de glisser-déposer pour importer un fichier
    FormeOnde       : affichage d'une piste sous forme de barres
    BoutonLecture   : bouton rond lecture / pause
    Interrupteur    : bouton marche / arrêt
"""

import os

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import (QAbstractButton, QFrame, QHBoxLayout, QLabel,
                               QPushButton, QSizePolicy, QVBoxLayout, QWidget)

from interface.theme import C

EXTENSIONS_AUDIO = (".wav", ".mp3", ".m4a", ".flac", ".ogg", ".aac", ".wma")


class IndicateurEtape(QFrame):
    """Une étape : pastille numérotée (ou coche), titre et sous-titre."""

    def __init__(self, numero, titre, sous_titre, parent=None):
        super().__init__(parent)
        self.numero = str(numero)
        self.setMinimumHeight(62)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        disposition = QHBoxLayout(self)
        disposition.setContentsMargins(14, 10, 14, 10)
        disposition.setSpacing(12)
        self.pastille = QLabel(self.numero)
        self.pastille.setFixedSize(30, 30)
        self.pastille.setAlignment(Qt.AlignmentFlag.AlignCenter)
        textes = QVBoxLayout()
        textes.setSpacing(0)
        self.titre = QLabel(titre)
        self.sous_titre = QLabel(sous_titre)
        self.sous_titre.setObjectName("doux")
        textes.addWidget(self.titre)
        textes.addWidget(self.sous_titre)
        disposition.addWidget(self.pastille)
        disposition.addLayout(textes, 1)
        self.definir_etat("attente")

    def definir_etat(self, etat, sous_titre=None):
        """etat : 'fait', 'actif' ou 'attente'."""
        if sous_titre is not None:
            self.sous_titre.setText(sous_titre)
        fond, bord = (C["sauge_actif"], C["sauge"]) if etat == "actif" else (C["entete"], "#2A302E")
        self.setStyleSheet(
            f"IndicateurEtape {{ background: {fond}; border: 1px solid {bord}; border-radius: 12px; }}")
        if etat == "fait":
            pastille_fond, pastille_texte, texte = C["sauge_fonce"], C["blanc_casse"], "✓"
        elif etat == "actif":
            pastille_fond, pastille_texte, texte = C["sauge"], C["fond"], self.numero
        else:
            pastille_fond, pastille_texte, texte = C["bordure"], C["texte_doux"], self.numero
        self.pastille.setText(texte)
        self.pastille.setStyleSheet(
            f"background: {pastille_fond}; color: {pastille_texte}; border-radius: 15px; font-weight: 600;")
        couleur_titre = C["texte_doux"] if etat == "attente" else C["texte"]
        self.titre.setStyleSheet(f"color: {couleur_titre}; font-weight: 600;")


class ZoneDepot(QFrame):
    """Zone où l'on glisse un fichier audio, avec un bouton Parcourir."""

    fichier_choisi = Signal(str)
    parcourir_demande = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self._survol = False
        disposition = QVBoxLayout(self)
        disposition.setContentsMargins(16, 16, 16, 16)
        disposition.setSpacing(8)
        disposition.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.icone = QLabel("⤒")
        self.icone.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.icone.setStyleSheet(f"color: {C['sauge']}; font-size: 20pt;")
        self.texte = QLabel("Glissez un fichier audio ici")
        self.texte.setObjectName("doux")
        self.texte.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.bouton = QPushButton("Parcourir…")
        self.bouton.setObjectName("secondaire")
        self.bouton.setCursor(Qt.CursorShape.PointingHandCursor)
        self.bouton.clicked.connect(self.parcourir_demande.emit)
        disposition.addWidget(self.icone)
        disposition.addWidget(self.texte)
        disposition.addWidget(self.bouton, 0, Qt.AlignmentFlag.AlignCenter)
        self._appliquer_style()

    def _appliquer_style(self):
        bord = C["sauge"] if self._survol else C["bordure_forte"]
        fond = C["sauge_actif"] if self._survol else "transparent"
        self.setStyleSheet(
            f"ZoneDepot {{ border: 2px dashed {bord}; border-radius: 12px; background: {fond}; }}")

    @staticmethod
    def _chemin_audio(evenement):
        if not evenement.mimeData().hasUrls():
            return None
        for url in evenement.mimeData().urls():
            chemin = url.toLocalFile()
            if chemin and os.path.splitext(chemin)[1].lower() in EXTENSIONS_AUDIO:
                return chemin
        return None

    def dragEnterEvent(self, evenement):
        if self.isEnabled() and self._chemin_audio(evenement):
            evenement.acceptProposedAction()
            self._survol = True
            self._appliquer_style()
        else:
            evenement.ignore()

    def dragLeaveEvent(self, evenement):
        self._survol = False
        self._appliquer_style()

    def dropEvent(self, evenement):
        self._survol = False
        self._appliquer_style()
        chemin = self._chemin_audio(evenement)
        if chemin:
            evenement.acceptProposedAction()
            self.fichier_choisi.emit(chemin)


class FormeOnde(QWidget):
    """Barres représentant le volume de la piste ; un clic déplace la lecture."""

    position_demandee = Signal(float)   # entre 0 et 1

    def __init__(self, couleurs, parent=None):
        super().__init__(parent)
        self.couleur_jouee = QColor(couleurs[0])
        self.couleur_reste = QColor(couleurs[1])
        self.enveloppe = []
        self.avancement = 0.0
        self.setMinimumHeight(56)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def definir_enveloppe(self, valeurs):
        self.enveloppe = list(valeurs or [])
        self.update()

    def definir_avancement(self, ratio):
        self.avancement = max(0.0, min(1.0, ratio))
        self.update()

    def mousePressEvent(self, evenement):
        if self.enveloppe and self.width() > 0:
            self.position_demandee.emit(evenement.position().x() / self.width())

    def paintEvent(self, _evenement):
        peintre = QPainter(self)
        peintre.setRenderHint(QPainter.RenderHint.Antialiasing)
        peintre.setPen(Qt.PenStyle.NoPen)
        largeur, hauteur = self.width(), self.height()
        if not self.enveloppe:
            peintre.setBrush(QColor(C["bordure"]))
            peintre.drawRoundedRect(QRectF(0, hauteur / 2 - 1, largeur, 2), 1, 1)
            return
        nb_affiche = max(1, min(len(self.enveloppe), int(largeur / 4)))
        pas = len(self.enveloppe) / nb_affiche
        largeur_barre = largeur / nb_affiche
        for i in range(nb_affiche):
            debut = int(i * pas)
            fin = max(debut + 1, int((i + 1) * pas))
            valeur = max(self.enveloppe[debut:fin])
            h = max(3.0, valeur * (hauteur - 4))
            x = i * largeur_barre
            jouee = (i + 0.5) / nb_affiche <= self.avancement
            peintre.setBrush(self.couleur_jouee if jouee else self.couleur_reste)
            peintre.drawRoundedRect(QRectF(x + 0.5, (hauteur - h) / 2, max(1.0, largeur_barre - 1.5), h), 1.5, 1.5)


class BoutonLecture(QAbstractButton):
    """Bouton rond : triangle (lecture) ou deux barres (pause)."""

    def __init__(self, couleur, parent=None):
        super().__init__(parent)
        self.couleur = QColor(couleur)
        self.en_lecture = False
        self.setFixedSize(44, 44)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def definir_lecture(self, en_lecture):
        self.en_lecture = en_lecture
        self.setAccessibleName("Pause" if en_lecture else "Lecture")
        self.update()

    def sizeHint(self):
        return QSize(44, 44)

    def paintEvent(self, _evenement):
        peintre = QPainter(self)
        peintre.setRenderHint(QPainter.RenderHint.Antialiasing)
        peintre.setPen(Qt.PenStyle.NoPen)
        fond = self.couleur if self.isEnabled() else QColor(C["bordure"])
        if self.underMouse() and self.isEnabled():
            fond = fond.lighter(112)
        peintre.setBrush(fond)
        peintre.drawEllipse(QRectF(0, 0, 44, 44))
        peintre.setBrush(QColor(C["fond"]) if self.isEnabled() else QColor(C["texte_inactif"]))
        if self.en_lecture:
            peintre.drawRoundedRect(QRectF(15, 14, 5, 16), 1.5, 1.5)
            peintre.drawRoundedRect(QRectF(24, 14, 5, 16), 1.5, 1.5)
        else:
            peintre.drawPolygon(QPolygonF([QPointF(17, 13), QPointF(31, 22), QPointF(17, 31)]))

    def enterEvent(self, evenement):
        self.update()
        super().enterEvent(evenement)

    def leaveEvent(self, evenement):
        self.update()
        super().leaveEvent(evenement)


class Interrupteur(QAbstractButton):
    """Interrupteur marche / arrêt."""

    def __init__(self, actif=True, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(actif)
        self.setFixedSize(38, 22)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def sizeHint(self):
        return QSize(38, 22)

    def paintEvent(self, _evenement):
        peintre = QPainter(self)
        peintre.setRenderHint(QPainter.RenderHint.Antialiasing)
        peintre.setPen(Qt.PenStyle.NoPen)
        if not self.isEnabled():
            fond = QColor(C["bordure"])
        else:
            fond = QColor(C["sauge_fonce"] if self.isChecked() else C["bordure_forte"])
        chemin = QPainterPath()
        chemin.addRoundedRect(QRectF(0, 0, 38, 22), 11, 11)
        peintre.fillPath(chemin, fond)
        x = 19 if self.isChecked() else 3
        peintre.setBrush(QColor(C["blanc_casse"] if self.isEnabled() else C["texte_inactif"]))
        peintre.drawEllipse(QRectF(x, 3, 16, 16))


class CarteOption(QFrame):
    """Une option de nettoyage : titre, explication et interrupteur."""

    def __init__(self, titre, explication, parent=None):
        super().__init__(parent)
        self.setObjectName("encadre")
        self.setMinimumHeight(56)
        disposition = QHBoxLayout(self)
        disposition.setContentsMargins(12, 8, 12, 8)
        textes = QVBoxLayout()
        textes.setSpacing(1)
        libelle = QLabel(titre)
        libelle.setStyleSheet("font-weight: 500;")
        aide = QLabel(explication)
        aide.setObjectName("doux")
        textes.addWidget(libelle)
        textes.addWidget(aide)
        self.interrupteur = Interrupteur(True)
        self.interrupteur.setAccessibleName(titre)
        disposition.addLayout(textes, 1)
        disposition.addWidget(self.interrupteur)

    def mousePressEvent(self, evenement):
        if self.interrupteur.isEnabled():
            self.interrupteur.toggle()
        super().mousePressEvent(evenement)


def ligne_info(libelle, valeur=""):
    """Petit couple « Durée 12:34 » pour la fiche du fichier."""
    conteneur = QWidget()
    disposition = QHBoxLayout(conteneur)
    disposition.setContentsMargins(0, 0, 0, 0)
    disposition.setSpacing(6)
    etiquette = QLabel(libelle)
    etiquette.setObjectName("doux")
    valeur_label = QLabel(valeur)
    valeur_label.setObjectName("valeur")
    disposition.addWidget(etiquette)
    disposition.addWidget(valeur_label)
    disposition.addStretch(1)
    return conteneur, valeur_label


def pen_nulle():
    return QPen(Qt.PenStyle.NoPen)
