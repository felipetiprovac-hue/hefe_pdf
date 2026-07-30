from __future__ import annotations

from hefe_pdf.resources.styles.theme import COLORS


def operation_dialog_stylesheet() -> str:
    """Return a compact stylesheet shared by the Marco 3 configuration dialogs."""

    c = COLORS
    return f"""
    QDialog#mergePdfDialog, QDialog#splitPdfDialog, QDialog#imagesToPdfDialog,
    QDialog#pdfToImagesDialog, QDialog#textWatermarkDialog,
    QDialog#pageNumberingDialog, QDialog#headerFooterDialog,
    QDialog#propertiesDialog, QDialog#temporaryRotationDialog,
    QDialog#compressPdfDialog, QDialog#textBoxDialog,
    QDialog#printPreviewDialog {{
        background: {c["background"]};
    }}
    QLabel#dialogTitle {{
        color: {c["primary"]};
        font-size: 18pt;
        font-weight: 700;
    }}
    QLabel#dialogDescription {{
        color: {c["text_secondary"]};
        font-size: 9.5pt;
    }}
    QLabel#dialogSectionTitle {{
        color: {c["text"]};
        font-size: 10.5pt;
        font-weight: 700;
    }}
    QLabel#dialogHint {{
        color: {c["text_secondary"]};
        font-size: 9pt;
    }}
    QFrame#dialogCard {{
        background: {c["surface"]};
        border: 1px solid {c["border"]};
        border-radius: 12px;
    }}
    QWidget#printPreviewHeader, QWidget#printPreviewFooter {{
        background: {c["surface"]};
        border: 0;
    }}
    QWidget#printPreviewHeader {{
        border-bottom: 1px solid {c["border"]};
    }}
    QWidget#printPreviewFooter {{
        border-top: 1px solid {c["border"]};
    }}
    QFrame#printOptionsPanel {{
        background: {c["surface"]};
        border: 0;
        border-right: 1px solid {c["border"]};
    }}
    QWidget#printPreviewPanel {{
        background: {c["surface_subtle"]};
    }}
    QPrintPreviewWidget#printPreview {{
        background: {c["canvas"]};
        border: 1px solid {c["border"]};
    }}
    QLabel#printPreviewPageLabel {{
        color: {c["text"]};
        font-weight: 600;
    }}
    QToolButton#printPreviewToolButton {{
        background: {c["surface"]};
        border: 1px solid {c["control_border"]};
        border-radius: 6px;
    }}
    QToolButton#printPreviewToolButton:hover {{
        background: {c["accent_subtle"]};
        border-color: {c["accent"]};
    }}
    QScrollArea#dialogScroll,
    QScrollArea#dialogScroll > QWidget > QWidget {{
        background: transparent;
        border: 0;
    }}
    QListWidget#mergeFileList, QListWidget#imagesFileList, QListWidget#pdfPagesList {{
        background: {c["surface_subtle"]};
        border: 1px solid {c["control_border"]};
        border-radius: 8px;
        outline: 0;
        padding: 4px;
    }}
    QListWidget#mergeFileList:focus, QListWidget#imagesFileList:focus,
    QListWidget#pdfPagesList:focus {{
        border: 2px solid {c["focus"]};
    }}
    QListWidget#mergeFileList::item, QListWidget#imagesFileList::item,
    QListWidget#pdfPagesList::item {{
        min-height: 38px;
        padding: 5px 8px;
        margin: 2px;
        border: 1px solid transparent;
        border-radius: 7px;
    }}
    QListWidget#mergeFileList::item:hover, QListWidget#imagesFileList::item:hover,
    QListWidget#pdfPagesList::item:hover {{
        background: {c["accent_subtle"]};
        border-color: {c["border"]};
    }}
    QListWidget#mergeFileList::item:selected, QListWidget#imagesFileList::item:selected,
    QListWidget#pdfPagesList::item:selected {{
        color: {c["primary"]};
        background: {c["accent_soft"]};
        border-color: {c["accent"]};
        font-weight: 650;
    }}
    QLineEdit#rangeField, QLineEdit#destinationField, QLineEdit#watermarkTextField,
    QLabel#destinationField {{
        min-height: 34px;
        padding: 3px 9px;
        color: {c["text"]};
        background: {c["surface"]};
        border: 1px solid {c["control_border"]};
        border-radius: 7px;
    }}
    QLineEdit#rangeField:focus, QLineEdit#destinationField:focus,
    QLineEdit#watermarkTextField:focus {{
        border: 2px solid {c["focus"]};
    }}
    QLineEdit#rangeField:disabled, QLineEdit#destinationField:disabled,
    QLineEdit#watermarkTextField:disabled {{
        color: {c["disabled"]};
        background: {c["disabled_bg"]};
        border-color: {c["border"]};
    }}
    QPlainTextEdit#visualTextField {{
        padding: 8px;
        color: {c["text"]};
        background: {c["surface"]};
        border: 1px solid {c["control_border"]};
        border-radius: 7px;
    }}
    QPlainTextEdit#visualTextField:focus {{
        border: 2px solid {c["focus"]};
    }}
    QRadioButton {{
        min-height: 28px;
        spacing: 8px;
    }}
    QRadioButton:focus {{
        color: {c["primary"]};
    }}
    QComboBox, QSpinBox#numberField {{
        min-height: 34px;
        padding: 3px 9px;
        color: {c["text"]};
        background: {c["surface"]};
        border: 1px solid {c["control_border"]};
        border-radius: 7px;
    }}
    QComboBox:focus, QSpinBox#numberField:focus {{
        border: 2px solid {c["focus"]};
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
    QLabel#dialogValidation {{
        min-height: 20px;
        padding: 4px 7px;
        border-radius: 6px;
    }}
    QLabel#dialogValidation[state="neutral"] {{
        color: {c["text_secondary"]};
        background: {c["surface_subtle"]};
    }}
    QLabel#dialogValidation[state="ready"] {{
        color: {c["success"]};
        background: {c["success_soft"]};
        font-weight: 600;
    }}
    QLabel#dialogValidation[state="error"] {{
        color: {c["error"]};
        background: {c["error_soft"]};
        font-weight: 600;
    }}
    QPushButton#dialogPrimaryButton {{
        min-height: 38px;
        padding: 4px 18px;
        color: white;
        background: {c["accent"]};
        border: 1px solid {c["accent"]};
        border-radius: 8px;
        font-weight: 700;
    }}
    QPushButton#dialogPrimaryButton:hover {{
        color: white;
        background: {c["accent_hover"]};
        border-color: {c["accent_hover"]};
    }}
    QPushButton#dialogPrimaryButton:focus {{
        border: 2px solid {c["primary"]};
    }}
    QPushButton#dialogPrimaryButton:disabled {{
        color: {c["disabled"]};
        background: {c["disabled_bg"]};
        border-color: {c["border"]};
    }}
    QPushButton#dialogSecondaryButton {{
        min-height: 34px;
    }}
    """
