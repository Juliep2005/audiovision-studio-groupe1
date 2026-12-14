"""
Lance l'interface du moteur vocal.
Depuis la racine du dépôt :
    python lancer_interface.py
"""

import sys

from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication, QMainWindow, QMessageBox

from interface.fenetre import FenetreMoteurVocal
from interface.theme import FEUILLE_STYLE, POLICE


class FenetrePrincipale(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("AudioVision Studio – Moteur vocal")
        self.moteur = FenetreMoteurVocal()
        self.setCentralWidget(self.moteur)
        self.resize(1320, 900)
        self.setMinimumSize(1100, 700)
        # Exemple pour le groupe 3 : récupérer les pistes envoyées au montage
        self.moteur.pistes_pretes.connect(lambda pistes: print("Pistes pour le montage :", pistes))

    def closeEvent(self, evenement):
        if self.moteur.occupe():
            reponse = QMessageBox.question(
                self, "Traitement en cours",
                "Un traitement est en cours. Voulez-vous vraiment quitter ?")
            if reponse != QMessageBox.StandardButton.Yes:
                evenement.ignore()
                return
        self.moteur.fermer_proprement()
        evenement.accept()


def main():
    application = QApplication(sys.argv)
    application.setApplicationName("AudioVision Studio")
    application.setFont(QFont(POLICE, 10))
    application.setStyleSheet(FEUILLE_STYLE)
    fenetre = FenetrePrincipale()
    fenetre.show()
    sys.exit(application.exec())


if __name__ == "__main__":
    main()
