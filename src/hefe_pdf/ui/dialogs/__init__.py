"""Dialogos de configuracao das operacoes estruturais do HEFE PDF."""

from hefe_pdf.ui.dialogs.compress_pdf_dialog import CompressPdfDialog
from hefe_pdf.ui.dialogs.header_footer_dialog import HeaderFooterDialog
from hefe_pdf.ui.dialogs.images_to_pdf_dialog import ImagesToPdfDialog
from hefe_pdf.ui.dialogs.merge_pdf_dialog import MergePdfDialog
from hefe_pdf.ui.dialogs.page_numbering_dialog import PageNumberingDialog
from hefe_pdf.ui.dialogs.pdf_to_images_dialog import PdfToImagesDialog
from hefe_pdf.ui.dialogs.print_preview_dialog import PrintPreviewDialog
from hefe_pdf.ui.dialogs.properties_dialog import PropertiesDialog
from hefe_pdf.ui.dialogs.split_pdf_dialog import SplitPdfDialog
from hefe_pdf.ui.dialogs.temporary_rotation_dialog import TemporaryRotationDialog
from hefe_pdf.ui.dialogs.text_box_dialog import TextBoxDialog
from hefe_pdf.ui.dialogs.text_watermark_dialog import TextWatermarkDialog

__all__ = [
    "CompressPdfDialog",
    "HeaderFooterDialog",
    "ImagesToPdfDialog",
    "MergePdfDialog",
    "PageNumberingDialog",
    "PdfToImagesDialog",
    "PropertiesDialog",
    "PrintPreviewDialog",
    "SplitPdfDialog",
    "TextBoxDialog",
    "TemporaryRotationDialog",
    "TextWatermarkDialog",
]
