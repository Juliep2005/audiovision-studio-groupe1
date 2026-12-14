"""
Exécution des traitements longs en arrière-plan, pour que la fenêtre
ne se fige pas pendant l'import, la séparation ou le nettoyage.
"""

from PySide6.QtCore import QThread, Signal


class Tache(QThread):
    """
    Lance fonction(progression) dans un fil séparé.
    `progression(pourcentage, message)` est la fonction prévue par le contrat :
    chaque partie l'appelle, et l'interface met à jour sa barre.
    """

    progression = Signal(int, str)
    terminee = Signal(object)
    echec = Signal(str)

    def __init__(self, fonction, parent=None):
        super().__init__(parent)
        self._fonction = fonction

    def run(self):
        try:
            resultat = self._fonction(
                lambda pourcentage, message: self.progression.emit(int(pourcentage), str(message)))
        except Exception as erreur:  # noqa: BLE001 – tout doit remonter à l'écran
            # Les erreurs des parties (ErreurImport, ErreurSeparation, …) ont
            # déjà un message pour l'utilisateur ; les autres sont imprévues.
            if type(erreur).__name__.startswith("Erreur"):
                self.echec.emit(str(erreur))
            else:
                self.echec.emit(f"Une erreur inattendue est survenue : {erreur}")
            return
        self.terminee.emit(resultat)


def calculer_enveloppe(chemin_wav, nb_barres=240):
    """Volume de crête par tranche, entre 0 et 1, pour dessiner la forme d'onde."""
    import numpy as np
    import soundfile as sf

    signal, _frequence = sf.read(chemin_wav, dtype="float32", always_2d=True)
    signal = np.abs(signal).max(axis=1)
    if signal.size == 0:
        return []
    taille = max(1, signal.size // nb_barres)
    nb = max(1, signal.size // taille)
    cretes = signal[: nb * taille].reshape(nb, taille).max(axis=1)
    maximum = float(cretes.max()) or 1.0
    return [float(v) for v in np.sqrt(cretes / maximum)]
