from __future__ import annotations

LIGHT_COLORS = {
    "primary": "#163B65",
    "primary_hover": "#0F3155",
    "primary_pressed": "#0B2847",
    "accent": "#2563EB",
    "accent_hover": "#1D4ED8",
    "accent_soft": "#E8F1FF",
    "accent_subtle": "#F3F7FF",
    "background": "#F2F5F9",
    "background_top": "#F8FAFD",
    "surface": "#FFFFFF",
    "surface_subtle": "#F8FAFC",
    "surface_muted": "#EEF3F8",
    "canvas": "#E7ECF3",
    "text": "#172033",
    "text_secondary": "#5F6F82",
    "text_muted": "#5F6F82",
    "border": "#D9E1EA",
    "border_strong": "#BFCBDA",
    "control_border": "#7D8999",
    "success": "#177245",
    "success_soft": "#E8F6EF",
    "warning": "#B66B00",
    "error": "#C83E4D",
    "error_soft": "#FDECEF",
    "disabled": "#98A5B5",
    "disabled_bg": "#F1F4F7",
    "focus": "#2563EB",
}

DARK_COLORS = {
    "primary": "#9CCBFF",
    "primary_hover": "#B7D9FF",
    "primary_pressed": "#76B5F5",
    "accent": "#66A8FF",
    "accent_hover": "#8BBEFF",
    "accent_soft": "#1C3B5F",
    "accent_subtle": "#172C43",
    "background": "#111820",
    "background_top": "#17212B",
    "surface": "#1B2632",
    "surface_subtle": "#22303D",
    "surface_muted": "#2A3947",
    "canvas": "#0B1117",
    "text": "#F2F6FA",
    "text_secondary": "#C4D0DC",
    "text_muted": "#A8B6C5",
    "border": "#3B4C5D",
    "border_strong": "#52677A",
    "control_border": "#708398",
    "success": "#6ED5A3",
    "success_soft": "#173D2D",
    "warning": "#F2B95E",
    "error": "#FF8B98",
    "error_soft": "#4A222B",
    "disabled": "#7F8C99",
    "disabled_bg": "#26313C",
    "focus": "#7DB7FF",
}

COLORS = dict(LIGHT_COLORS)
_dark_theme_enabled = False


def set_dark_theme(enabled: bool) -> None:
    """Select the active palette while preserving imported COLORS references."""

    global _dark_theme_enabled
    _dark_theme_enabled = bool(enabled)
    COLORS.clear()
    COLORS.update(DARK_COLORS if _dark_theme_enabled else LIGHT_COLORS)


def is_dark_theme_enabled() -> bool:
    return _dark_theme_enabled


def light_stylesheet() -> str:
    c = COLORS
    return f"""
    * {{
        font-family: "Segoe UI", "Arial", sans-serif;
        font-size: 9.5pt;
        color: {c["text"]};
        selection-background-color: {c["accent"]};
        selection-color: white;
    }}
    QMainWindow, QWidget#appRoot, QWidget#editorView {{
        background: {c["background"]};
    }}
    QWidget#homeView, QWidget#homeCanvas, QWidget#homeViewport {{
        background: qlineargradient(
            x1: 0, y1: 0, x2: 0, y2: 1,
            stop: 0 {c["background_top"]},
            stop: 1 {c["background"]}
        );
    }}
    QScrollArea#homeScroll {{
        background: transparent;
        border: 0;
    }}
    QScrollArea#homeScroll:focus {{
        border: 2px solid {c["focus"]};
    }}

    /* Tela inicial */
    QFrame#homeCard {{
        background: {c["surface"]};
        border: 1px solid {c["border"]};
        border-radius: 20px;
    }}
    QLabel#brandMark {{
        background: qlineargradient(
            x1: 0, y1: 0, x2: 1, y2: 1,
            stop: 0 {c["primary"]},
            stop: 1 {c["accent"]}
        );
        color: white;
        border-radius: 15px;
        font-size: 20pt;
        font-weight: 700;
    }}
    QLabel#brandLogo {{
        background: transparent;
    }}
    QLabel#homeTitle {{
        color: {c["primary"]};
        font-size: 19pt;
        font-weight: 700;
    }}
    QLabel#homeSubtitle {{
        color: {c["text_secondary"]};
        font-size: 10.5pt;
    }}
    QLabel#localBadge {{
        color: {c["primary"]};
        background: {c["accent_soft"]};
        border: 1px solid {c["border"]};
        border-radius: 10px;
        padding: 5px 10px;
        font-size: 8.5pt;
        font-weight: 700;
    }}
    QLabel#heroHeading {{
        color: {c["text"]};
        font-size: 24pt;
        font-weight: 700;
    }}
    QLabel#heroDescription {{
        color: {c["text_secondary"]};
        font-size: 10.5pt;
    }}
    QLabel#trustLabel {{
        color: {c["success"]};
        font-size: 8.8pt;
        font-weight: 600;
    }}
    QFrame#quickStartPanel {{
        background: {c["accent_subtle"]};
        border: 1px solid {c["border"]};
        border-radius: 16px;
    }}
    QLabel#quickStartTitle {{
        color: {c["primary"]};
        font-size: 14pt;
        font-weight: 700;
    }}
    QLabel#quickStartSubtitle {{
        color: {c["text_secondary"]};
        font-size: 9.2pt;
    }}
    QLabel#stepNumber {{
        color: white;
        background: {c["accent"]};
        border-radius: 14px;
        font-size: 9pt;
        font-weight: 700;
    }}
    QLabel#stepTitle {{
        color: {c["text"]};
        font-size: 9.5pt;
        font-weight: 650;
    }}
    QLabel#stepDescription {{
        color: {c["text_secondary"]};
        font-size: 9pt;
    }}
    QFrame#dropZone {{
        background: {c["surface_subtle"]};
        border: 1px dashed {c["control_border"]};
        border-radius: 11px;
    }}
    QFrame#dropZone:hover {{
        background: {c["accent_subtle"]};
        border-color: {c["accent"]};
    }}
    QLabel#dropZoneText {{
        color: {c["text_secondary"]};
        font-size: 9.2pt;
    }}

    /* Botões */
    QPushButton {{
        min-height: 36px;
        padding: 5px 15px;
        background: {c["surface"]};
        border: 1px solid {c["control_border"]};
        border-radius: 8px;
        font-weight: 600;
    }}
    QPushButton:hover {{
        color: {c["primary"]};
        border-color: {c["accent"]};
        background: {c["accent_subtle"]};
    }}
    QPushButton:pressed {{
        background: {c["accent_soft"]};
        border-color: {c["accent_hover"]};
    }}
    QPushButton:focus {{
        border: 2px solid {c["focus"]};
    }}
    QPushButton#primaryButton {{
        min-height: 42px;
        color: white;
        background: qlineargradient(
            x1: 0, y1: 0, x2: 1, y2: 0,
            stop: 0 {c["primary"]},
            stop: 1 {c["accent"]}
        );
        border: 1px solid {c["primary"]};
        border-radius: 9px;
        font-weight: 700;
    }}
    QPushButton#primaryButton:hover {{
        color: white;
        background: {c["primary_hover"]};
        border-color: {c["primary_hover"]};
    }}
    QPushButton#primaryButton:pressed {{
        background: {c["primary_pressed"]};
    }}
    QPushButton#secondaryButton {{
        min-height: 42px;
        color: {c["primary"]};
        background: {c["surface"]};
        border: 1px solid {c["control_border"]};
        border-radius: 9px;
        font-weight: 700;
    }}
    QPushButton#primaryButton:focus,
    QPushButton#secondaryButton:focus {{
        border: 2px solid {c["focus"]};
    }}
    QPushButton:disabled {{
        color: {c["disabled"]};
        background: {c["disabled_bg"]};
        border-color: {c["border"]};
    }}

    /* Ribbon */
    QTabWidget#ribbonTabs::pane {{
        background: {c["surface"]};
        border: 0;
        border-bottom: 1px solid {c["border"]};
    }}
    QTabWidget#ribbonTabs QTabBar::tab {{
        min-width: 82px;
        padding: 8px 15px;
        margin: 3px 2px 0 2px;
        background: transparent;
        color: {c["text_secondary"]};
        border: 0;
        border-bottom: 3px solid transparent;
        border-top-left-radius: 6px;
        border-top-right-radius: 6px;
    }}
    QTabWidget#ribbonTabs QTabBar::tab:hover {{
        color: {c["primary"]};
        background: {c["accent_subtle"]};
    }}
    QTabWidget#ribbonTabs QTabBar::tab:selected {{
        color: {c["primary"]};
        background: {c["accent_soft"]};
        border-bottom-color: {c["accent"]};
        font-weight: 700;
    }}
    QTabWidget#ribbonTabs QTabBar::tab:selected:focus {{
        border: 1px solid {c["focus"]};
        border-bottom: 3px solid {c["accent"]};
    }}
    QWidget#ribbonPage {{
        background: {c["surface"]};
    }}
    QFrame#ribbonGroup {{
        background: transparent;
        border: 0;
        border-right: 1px solid {c["border"]};
    }}
    QLabel#ribbonGroupCaption {{
        color: {c["text_muted"]};
        font-size: 8.8pt;
        font-weight: 600;
    }}
    QFrame#ribbonHint {{
        background: {c["accent_subtle"]};
        border: 1px solid {c["border"]};
        border-radius: 8px;
    }}
    QLabel#ribbonHintTitle {{
        color: {c["primary"]};
        font-size: 8.8pt;
        font-weight: 700;
    }}
    QLabel#ribbonHintText {{
        color: {c["text_secondary"]};
        font-size: 8.8pt;
    }}
    QToolButton#ribbonButton {{
        min-width: 59px;
        min-height: 49px;
        padding: 4px 7px;
        background: transparent;
        border: 1px solid transparent;
        border-radius: 7px;
        font-size: 8.4pt;
    }}
    QToolButton#ribbonButton[compact="true"] {{
        min-width: 44px;
        min-height: 40px;
        padding: 2px 4px;
        font-size: 8pt;
    }}
    QToolButton#ribbonButton:hover {{
        color: {c["primary"]};
        background: {c["accent_subtle"]};
        border-color: {c["border"]};
    }}
    QToolButton#ribbonButton:pressed {{
        background: {c["accent_soft"]};
        border-color: {c["accent"]};
    }}
    QToolButton#ribbonButton:focus {{
        border: 2px solid {c["focus"]};
    }}
    QToolButton#ribbonButton:checked {{
        color: {c["primary"]};
        background: {c["accent_soft"]};
        border-color: {c["accent"]};
    }}
    QToolButton#ribbonButton:focus,
    QToolButton#ribbonButton:checked:focus {{
        border: 2px solid {c["focus"]};
    }}
    QToolButton#ribbonButton:disabled {{
        color: {c["disabled"]};
    }}

    /* Editor e miniaturas */
    QFrame#thumbnailPanel {{
        background: {c["surface"]};
        border-right: 1px solid {c["border"]};
    }}
    QLabel#sectionTitle {{
        color: {c["primary"]};
        font-size: 11pt;
        font-weight: 700;
    }}
    QLabel#pageCountBadge {{
        color: {c["primary"]};
        background: {c["accent_soft"]};
        border-radius: 8px;
        padding: 3px 7px;
        font-size: 8pt;
        font-weight: 650;
    }}
    QLabel#panelHint {{
        color: {c["text_muted"]};
        font-size: 8.8pt;
        padding-left: 2px;
    }}
    QListWidget#thumbnailList {{
        background: {c["surface"]};
        border: 1px solid transparent;
        border-radius: 8px;
        outline: 0;
        padding: 4px;
    }}
    QListWidget#thumbnailList:focus {{
        border-color: {c["focus"]};
    }}
    QListWidget#thumbnailList::item {{
        color: {c["text_secondary"]};
        padding: 7px;
        margin: 3px;
        border: 2px solid transparent;
        border-radius: 8px;
        font-weight: 600;
    }}
    QListWidget#thumbnailList::item:hover {{
        color: {c["primary"]};
        background: {c["surface_subtle"]};
        border-color: {c["border"]};
    }}
    QListWidget#thumbnailList::item:selected {{
        color: {c["primary"]};
        background: {c["accent_soft"]};
        border-color: {c["accent"]};
        font-weight: 700;
    }}
    QPdfView#pdfView {{
        background: {c["canvas"]};
        border: 0;
    }}
    QSplitter::handle {{
        background: {c["background"]};
        width: 5px;
    }}
    QSplitter::handle:hover {{
        background: {c["border_strong"]};
    }}

    /* Controles e barra inferior */
    QStatusBar {{
        min-height: 32px;
        background: {c["surface"]};
        border-top: 1px solid {c["border"]};
    }}
    QStatusBar::item {{
        border: 0;
    }}
    QLabel#statusMessage {{
        color: {c["text_secondary"]};
        padding-left: 5px;
    }}
    QLabel#pageStatus {{
        color: {c["primary"]};
        background: {c["surface_subtle"]};
        border: 1px solid {c["border"]};
        border-radius: 7px;
        padding: 4px 9px;
        font-size: 8.8pt;
        font-weight: 650;
    }}
    QComboBox, QSpinBox {{
        min-height: 27px;
        padding: 2px 8px;
        background: {c["surface"]};
        border: 1px solid {c["control_border"]};
        border-radius: 6px;
    }}
    QComboBox:hover, QSpinBox:hover {{
        border-color: {c["accent"]};
    }}
    QComboBox:focus, QSpinBox:focus {{
        border: 2px solid {c["focus"]};
    }}
    QComboBox:disabled, QSpinBox:disabled {{
        color: {c["disabled"]};
        background: {c["disabled_bg"]};
        border-color: {c["border"]};
    }}
    QToolButton#spinStepButton {{
        min-width: 18px;
        min-height: 10px;
        padding: 0;
        color: {c["primary"]};
        background: {c["surface_subtle"]};
        border: 1px solid {c["border"]};
        border-radius: 3px;
        font-size: 8.4pt;
        font-weight: 800;
    }}
    QToolButton#spinStepButton:hover {{
        color: {c["accent"]};
        background: {c["accent_subtle"]};
        border-color: {c["accent"]};
    }}
    QToolButton#spinStepButton:pressed {{
        color: {c["surface"]};
        background: {c["accent"]};
        border-color: {c["accent"]};
    }}
    QToolButton#spinStepButton:disabled {{
        color: {c["disabled"]};
        background: {c["disabled_bg"]};
        border-color: {c["border"]};
    }}
    QToolTip {{
        color: {c["text"]};
        background: {c["surface"]};
        border: 1px solid {c["control_border"]};
        border-radius: 5px;
        padding: 5px 7px;
    }}
    QProgressDialog#pdfProgressDialog {{
        background: {c["surface"]};
    }}
    QProgressDialog#pdfProgressDialog QLabel {{
        color: {c["text_secondary"]};
        font-weight: 600;
    }}
    QProgressBar {{
        min-height: 16px;
        color: {c["primary"]};
        background: {c["surface_subtle"]};
        border: 1px solid {c["control_border"]};
        border-radius: 8px;
        text-align: center;
        font-size: 8pt;
        font-weight: 650;
    }}
    QProgressBar::chunk {{
        background: qlineargradient(
            x1: 0, y1: 0, x2: 1, y2: 0,
            stop: 0 {c["primary"]},
            stop: 1 {c["accent"]}
        );
        border-radius: 7px;
    }}

    """
