"""Couleurs et feuille de style de l'interface (thème sombre, vert sauge)."""

C = {
    "fond": "#141716",
    "entete": "#1A1E1D",
    "panneau": "#1F2423",
    "panneau_fonce": "#181C1B",
    "bordure": "#2C3331",
    "bordure_forte": "#3E4845",
    "texte": "#E9ECE8",
    "texte_doux": "#9AA59F",
    "texte_inactif": "#6F7A75",
    "sauge": "#8FB39A",
    "sauge_fonce": "#4A7358",
    "sauge_survol": "#56856A",
    "sauge_actif": "#243029",
    "sauge_clair": "#C9E0CF",
    "bleu": "#8EA6C0",
    "blanc_casse": "#F2F0EA",
    "erreur": "#E8A096",
    "erreur_fond": "#3A2422",
    "alerte": "#D9B77A",
    "alerte_fond": "#352E1F",
    "succes_fond": "#22302A",
}

# Couleurs des deux voix : (jouée, non jouée)
COULEURS_VOIX = {
    "voix_1": (C["sauge"], "#3F5248"),
    "voix_2": (C["bleu"], "#3E4A58"),
}

POLICE = "Segoe UI"

FEUILLE_STYLE = f"""
QWidget {{
    color: {C['texte']};
    font-family: "{POLICE}", "Inter", sans-serif;
    font-size: 10pt;
}}
QWidget#racine, QScrollArea, QScrollArea > QWidget > QWidget {{
    background: {C['fond']};
}}
QFrame#entete {{
    background: {C['entete']};
    border-bottom: 1px solid #2A302E;
}}
QFrame#carte {{
    background: {C['panneau']};
    border: 1px solid {C['bordure']};
    border-radius: 16px;
}}
QFrame#encadre {{
    background: {C['panneau_fonce']};
    border-radius: 12px;
}}
QLabel {{ background: transparent; }}
QLabel#titreApp {{ font-size: 13pt; font-weight: 600; }}
QLabel#titreCarte {{ font-size: 12pt; font-weight: 600; }}
QLabel#doux {{ color: {C['texte_doux']}; font-size: 9pt; }}
QLabel#valeur {{ color: {C['texte']}; font-size: 9pt; font-weight: 600; }}
QLabel#succes {{ color: {C['sauge']}; font-size: 9pt; }}
QLabel#alerte {{ color: {C['alerte']}; font-size: 9pt; }}
QLabel#intensite {{ color: {C['sauge']}; font-weight: 600; }}

QPushButton {{
    border-radius: 10px;
    padding: 9px 18px;
    min-height: 24px;
}}
QPushButton#principal {{
    background: {C['sauge_fonce']};
    color: {C['blanc_casse']};
    border: none;
    font-weight: 600;
}}
QPushButton#principal:hover {{ background: {C['sauge_survol']}; }}
QPushButton#secondaire {{
    background: transparent;
    color: {C['sauge_clair']};
    border: 1px solid {C['sauge_fonce']};
}}
QPushButton#secondaire:hover {{ background: {C['sauge_actif']}; }}
QPushButton#neutre {{
    background: transparent;
    color: {C['texte']};
    border: 1px solid {C['bordure_forte']};
}}
QPushButton#neutre:hover {{ background: {C['panneau_fonce']}; }}
QPushButton:disabled {{
    background: {C['bordure']};
    color: {C['texte_inactif']};
    border: none;
}}
QPushButton#segment {{
    background: transparent;
    color: {C['texte_doux']};
    border: none;
    border-radius: 8px;
    padding: 6px 16px;
    font-weight: 600;
}}
QPushButton#segment:checked {{ background: {C['sauge']}; color: {C['fond']}; }}
QPushButton#segment[voix="avant"]:checked {{ background: {C['bleu']}; }}
QPushButton#segment:disabled {{ color: {C['texte_inactif']}; background: transparent; }}
QPushButton#format {{
    background: transparent;
    color: {C['texte_doux']};
    border: 1px solid {C['bordure_forte']};
    border-radius: 8px;
    padding: 6px 14px;
}}
QPushButton#format:checked {{
    background: {C['sauge_actif']};
    color: {C['texte']};
    border: 1px solid {C['sauge']};
}}
QPushButton#fermer {{
    background: transparent; border: none; padding: 2px 8px;
    color: {C['texte_doux']}; font-size: 12pt;
}}

QProgressBar {{
    background: {C['bordure']};
    border: none;
    border-radius: 4px;
    max-height: 8px;
    min-height: 8px;
}}
QProgressBar::chunk {{ background: {C['sauge']}; border-radius: 4px; }}

QSlider::groove:horizontal {{
    height: 6px; background: {C['bordure']}; border-radius: 3px;
}}
QSlider::sub-page:horizontal {{ background: {C['sauge']}; border-radius: 3px; }}
QSlider::handle:horizontal {{
    background: {C['blanc_casse']};
    border: 3px solid {C['sauge']};
    width: 14px; height: 14px; margin: -7px 0; border-radius: 10px;
}}
QSlider::handle:horizontal:disabled {{ border-color: {C['bordure_forte']}; }}
QSlider::sub-page:horizontal:disabled {{ background: {C['bordure_forte']}; }}

QScrollBar:vertical {{ background: {C['fond']}; width: 10px; }}
QScrollBar::handle:vertical {{ background: {C['bordure_forte']}; border-radius: 5px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}

QToolTip {{
    background: {C['panneau']}; color: {C['texte']};
    border: 1px solid {C['bordure_forte']}; padding: 4px;
}}
"""
