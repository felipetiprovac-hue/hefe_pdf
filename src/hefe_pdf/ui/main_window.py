from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from PySide6.QtCore import (
    QEvent,
    QPointF,
    QSignalBlocker,
    QSize,
    QSizeF,
    Qt,
    QThreadPool,
    QTimer,
    QUrl,
    Slot,
)
from PySide6.QtGui import (
    QAction,
    QCloseEvent,
    QColor,
    QDesktopServices,
    QDragEnterEvent,
    QDropEvent,
    QIcon,
    QKeySequence,
    QResizeEvent,
)
from PySide6.QtPdf import QPdfDocument
from PySide6.QtPdfWidgets import QPdfView
from PySide6.QtWidgets import (
    QAbstractButton,
    QApplication,
    QColorDialog,
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QProgressBar,
    QProgressDialog,
    QSizePolicy,
    QStackedWidget,
    QTabWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from hefe_pdf.config import APP_NAME, ZOOM_MAX, ZOOM_MIN, ZOOM_STEP
from hefe_pdf.models.document_session import DocumentSession
from hefe_pdf.models.header_footer_config import HeaderFooterConfig
from hefe_pdf.models.page_state import DocumentState, SessionCheckpoint
from hefe_pdf.models.visual_element import FreehandElement, ShapeElement
from hefe_pdf.models.watermark_config import TextWatermarkConfig
from hefe_pdf.resources.icons import action_icon, application_icon
from hefe_pdf.resources.styles.theme import light_stylesheet, set_dark_theme
from hefe_pdf.services.errors import PdfErrorCode, PdfOperationError
from hefe_pdf.services.pdf_conversion_service import PdfConversionService
from hefe_pdf.services.pdf_document_service import PdfDocumentService, PdfMetadata
from hefe_pdf.services.pdf_export_service import (
    CompressionResult,
    PdfExportService,
    parse_page_ranges,
)
from hefe_pdf.services.pdf_page_service import PdfPageService
from hefe_pdf.services.pdf_print_service import PdfPrintService, PrintResult
from hefe_pdf.services.thumbnail_service import ThumbnailService
from hefe_pdf.ui.dialogs import (
    CompressPdfDialog,
    HeaderFooterDialog,
    ImagesToPdfDialog,
    MergePdfDialog,
    PageNumberingDialog,
    PdfToImagesDialog,
    PrintPreviewDialog,
    PropertiesDialog,
    SplitPdfDialog,
    TemporaryRotationDialog,
    TextWatermarkDialog,
)
from hefe_pdf.ui.editor_view import EditorView
from hefe_pdf.ui.error_presenter import ErrorPresenter
from hefe_pdf.ui.home_view import HomeView
from hefe_pdf.ui.widgets import StepSpinBox
from hefe_pdf.ui.widgets.zoom_selector import ZoomSelector
from hefe_pdf.utils.atomic_file import paths_refer_to_same_file
from hefe_pdf.utils.logging_setup import LOGGER_NAME
from hefe_pdf.utils.paths import new_preview_path, remove_private_temp_file
from hefe_pdf.utils.workers import (
    FunctionWorker,
    ProcessFunctionWorker,
    ProgressFunctionWorker,
)


@dataclass(frozen=True, slots=True)
class PendingToolActivation:
    result_path: Path
    display_name: str
    save_destination: Path | None
    save_suggestion: Path
    current_page: int
    title: str
    message: str
    status: str


class MainWindow(QMainWindow):
    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        document_service: PdfDocumentService | None = None,
        page_service: PdfPageService | None = None,
        export_service: PdfExportService | None = None,
        conversion_service: PdfConversionService | None = None,
        print_service: PdfPrintService | None = None,
    ) -> None:
        super().__init__(parent)
        self.session = DocumentSession()
        self.document_service = document_service or PdfDocumentService()
        self.page_service = page_service or PdfPageService(self.document_service)
        self.export_service = export_service or PdfExportService(self.document_service)
        self.conversion_service = conversion_service or PdfConversionService(self.document_service)
        self.print_service = print_service or PdfPrintService(self.page_service)
        self._logger = logging.getLogger(LOGGER_NAME)
        self._thread_pool = QThreadPool.globalInstance()
        self._workers: set[FunctionWorker | ProcessFunctionWorker | ProgressFunctionWorker] = set()
        self._element_ribbon_buttons: list[QToolButton] = []
        self._element_more_options_button: QToolButton | None = None
        self._forms_button: QToolButton | None = None
        self._element_ribbon_compact = False
        self._element_ribbon_compact_threshold = 1400
        self._open_request_id = 0
        self._opening = False
        self._saving = False
        self._editing = False
        self._extracting = False
        self._merging = False
        self._splitting = False
        self._converting_images = False
        self._converting_pdf_images = False
        self._watermarking = False
        self._watermark_config: TextWatermarkConfig | None = None
        self._watermark_base_source: Path | None = None
        self._pending_watermark_config: TextWatermarkConfig | None = None
        self._numbering_pages = False
        self._adding_header_footer = False
        self._header_footer_config: HeaderFooterConfig | None = None
        self._header_footer_base_source: Path | None = None
        self._pending_header_footer_config: HeaderFooterConfig | None = None
        self._updating_metadata = False
        self._compressing_pdf = False
        self._printing = False
        self._print_snapshot_path: Path | None = None
        self._last_result_path: Path | None = None
        self._progress_dialog: QProgressDialog | None = None
        self._progress_worker: ProgressFunctionWorker | None = None
        self._progress_cancelling = False
        self._syncing_page = False
        self._loading_document: QPdfDocument | None = None
        self._pending_metadata: PdfMetadata | None = None
        self._active_metadata: PdfMetadata | None = None
        self._edit_request_id = 0
        self._edit_checkpoint: SessionCheckpoint | None = None
        self._preview_document: QPdfDocument | None = None
        self._pending_preview_path: Path | None = None
        self._active_preview_path: Path | None = None
        self._working_source_path: Path | None = None
        self._working_save_suggestion: Path | None = None
        self._pending_tool_activation: PendingToolActivation | None = None
        self._show_split_dialog_after_open = False
        self._nonblocking_preview = False
        self._preview_preserve_thumbnails = False
        self._active_text_box_id: str | None = None
        self._custom_text_box_color = "#FFFFFF"
        self._custom_annotation_color = "#2F80ED"
        self._was_maximized_before_full_screen = False
        self._navigation_back: list[int] = []
        self._navigation_forward: list[int] = []
        self._last_navigated_page: int | None = None
        self._annotation_target_page = 0
        self._preview_target_page = 0
        self._preview_success_message = ""

        self._document = QPdfDocument(self)
        self.thumbnail_service = ThumbnailService(self)
        self.home_view = HomeView(self)
        self.editor_view = EditorView(self._document, self)

        self._create_actions()
        self._build_interface()
        self._connect_signals()
        self._set_document_active(False)

        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(application_icon())
        self.setAcceptDrops(True)
        self.setMinimumSize(900, 500)
        self.resize(1280, 820)

    def _create_actions(self) -> None:
        self.open_action = self._make_action(
            "Abrir",
            self.choose_pdf,
            icon=action_icon("open"),
            shortcuts=[QKeySequence(QKeySequence.StandardKey.Open)],
            tooltip="Abrir um PDF local (Ctrl+O)",
        )
        self.save_action = self._make_action(
            "Salvar",
            self.save_current,
            icon=action_icon("save"),
            shortcuts=[QKeySequence(QKeySequence.StandardKey.Save)],
            tooltip="Salvar no destino definido (Ctrl+S)",
        )
        self.save_as_action = self._make_action(
            "Salvar como",
            self.save_as,
            icon=action_icon("save-as"),
            shortcuts=[QKeySequence(QKeySequence.StandardKey.SaveAs)],
            tooltip="Salvar uma cópia em novo arquivo (Ctrl+Shift+S)",
        )
        self.close_document_action = self._make_action(
            "Fechar",
            self.close_document,
            icon=action_icon("close"),
            shortcuts=[
                QKeySequence("Ctrl+W"),
                QKeySequence(QKeySequence.StandardKey.Close),
            ],
            tooltip="Fechar o documento atual (Ctrl+W)",
        )
        self.print_action = self._make_action(
            "Imprimir",
            self.print_document,
            icon=action_icon("print"),
            shortcuts=[QKeySequence(QKeySequence.StandardKey.Print)],
            tooltip="Imprimir o documento atual (Ctrl+P)",
        )
        self.full_screen_action = self._make_action(
            "Tela cheia",
            self.toggle_full_screen,
            icon=action_icon("fit-page"),
            shortcuts=[QKeySequence("F11")],
            tooltip="Alternar o modo de tela cheia (F11)",
            checkable=True,
        )
        self.exit_full_screen_action = self._make_action(
            "Sair da tela cheia",
            self.exit_full_screen,
            shortcuts=[QKeySequence("Esc")],
            tooltip="Sair do modo de tela cheia (Esc)",
        )
        self.exit_full_screen_action.setEnabled(False)
        self.dark_theme_action = self._make_action(
            "Tema escuro",
            self.toggle_dark_theme,
            icon=action_icon("pages"),
            tooltip="Alternar entre os temas claro e escuro",
            checkable=True,
        )
        self.temporary_rotation_action = self._make_action(
            "Girar visualização",
            self.show_temporary_rotation_dialog,
            icon=action_icon("rotate-right"),
            tooltip="Girar temporariamente a visualização da página atual",
        )
        self.undo_action = self._make_action(
            "Desfazer",
            self.undo,
            icon=action_icon("undo"),
            shortcuts=[QKeySequence(QKeySequence.StandardKey.Undo)],
            tooltip="Desfazer alteração (Ctrl+Z)",
        )
        self.redo_action = self._make_action(
            "Refazer",
            self.redo,
            icon=action_icon("redo"),
            shortcuts=[
                QKeySequence(QKeySequence.StandardKey.Redo),
                QKeySequence("Ctrl+Shift+Z"),
            ],
            tooltip="Refazer alteração (Ctrl+Shift+Z ou Ctrl+Y)",
        )
        self.rotate_left_action = self._make_action(
            "Esquerda",
            self.rotate_left,
            icon=action_icon("rotate-left"),
            tooltip="Girar as páginas selecionadas 90° para a esquerda",
        )
        self.rotate_right_action = self._make_action(
            "Direita",
            self.rotate_right,
            icon=action_icon("rotate-right"),
            tooltip="Girar as páginas selecionadas 90° para a direita",
        )
        self.rotate_180_action = self._make_action(
            "180°",
            self.rotate_180,
            icon=action_icon("rotate-right"),
            tooltip="Girar as páginas selecionadas em 180°",
        )
        self.delete_pages_action = self._make_action(
            "Excluir",
            self.delete_selected_pages,
            icon=action_icon("delete"),
            shortcuts=[QKeySequence(QKeySequence.StandardKey.Delete)],
            tooltip="Excluir as páginas selecionadas após confirmação",
        )
        self.restore_deleted_pages_action = self._make_action(
            "Restaurar excluídas",
            self.restore_deleted_pages,
            icon=action_icon("pages"),
            tooltip="Restaurar ao final do documento todas as páginas excluídas",
        )
        self.extract_pages_action = self._make_action(
            "Extrair",
            self.extract_selected_pages,
            icon=action_icon("extract"),
            tooltip="Salvar as páginas selecionadas como um novo PDF",
        )
        self.select_all_pages_action = self._make_action(
            "Todas",
            self.select_all_pages,
            icon=action_icon("pages"),
            tooltip="Selecionar todas as páginas",
        )
        self.select_even_pages_action = self._make_action(
            "Pares",
            self.select_even_pages,
            icon=action_icon("pages"),
            tooltip="Selecionar as páginas pares",
        )
        self.select_odd_pages_action = self._make_action(
            "Ímpares",
            self.select_odd_pages,
            icon=action_icon("pages"),
            tooltip="Selecionar as páginas ímpares",
        )
        self.select_page_range_action = self._make_action(
            "Intervalo",
            self.select_page_range,
            icon=action_icon("pages"),
            tooltip="Selecionar páginas e intervalos pela numeração visível",
        )
        self.add_text_box_action = self._make_action(
            "Caixa de texto",
            self.add_text_box,
            icon=action_icon("text-box"),
            tooltip="Adicionar uma caixa de texto sobre a pagina",
        )
        self.add_image_action = self._make_action(
            "Imagem",
            self.add_visual_image,
            icon=action_icon("images-to-pdf"),
            tooltip="Inserir uma imagem PNG ou JPEG sobre a página",
        )
        self.add_signature_action = self._make_action(
            "Assinatura",
            self.add_visual_signature,
            icon=action_icon("signature"),
            tooltip="Inserir assinatura visual por imagem; não é assinatura digital",
        )
        self.add_rectangle_action = self._make_action(
            "Retângulo",
            lambda: self.add_visual_shape("rectangle"),
            icon=action_icon("shape-rectangle"),
            tooltip="Adicionar retângulo sobre a página",
        )
        self.add_ellipse_action = self._make_action(
            "Elipse",
            lambda: self.add_visual_shape("ellipse"),
            icon=action_icon("shape-ellipse"),
            tooltip="Adicionar elipse sobre a página",
        )
        self.add_triangle_action = self._make_action(
            "Triângulo",
            lambda: self.add_visual_shape("triangle"),
            icon=action_icon("shape-triangle"),
            tooltip="Adicionar triângulo sobre a página",
        )
        self.add_diamond_action = self._make_action(
            "Losango",
            lambda: self.add_visual_shape("diamond"),
            icon=action_icon("shape-diamond"),
            tooltip="Adicionar losango sobre a página",
        )
        self.add_line_action = self._make_action(
            "Linha",
            lambda: self.add_visual_shape("line"),
            icon=action_icon("shape-line"),
            tooltip="Adicionar linha sobre a página",
        )
        self.add_arrow_action = self._make_action(
            "Seta",
            lambda: self.add_visual_shape("arrow"),
            icon=action_icon("shape-arrow"),
            tooltip="Adicionar seta sobre a página",
        )
        self.add_highlight_action = self._make_action(
            "Destaque",
            lambda: self.add_visual_shape("highlight"),
            icon=action_icon("shape-highlight"),
            tooltip="Adicionar destaque visual sobre a página",
        )
        self.fill_shape_action = self._make_action(
            "Preencher\nforma",
            self.update_annotation_style,
            icon=action_icon("shape-fill"),
            tooltip="Ativar ou desativar preenchimento nas formas fechadas",
            checkable=True,
        )
        self.freehand_action = self._make_action(
            "Desenho livre",
            self.toggle_freehand_mode,
            icon=action_icon("edit"),
            tooltip="Desenhar livremente arrastando o mouse sobre a página",
            checkable=True,
        )
        self.delete_visual_action = self._make_action(
            "Excluir elemento",
            self.delete_active_visual_element,
            icon=action_icon("delete"),
            tooltip="Excluir o elemento visual selecionado",
        )
        self.copy_visual_action = self._make_action(
            "Copiar",
            self.copy_active_visual_element,
            icon=action_icon("pages"),
            shortcuts=[QKeySequence(QKeySequence.StandardKey.Copy)],
            tooltip="Copiar o elemento selecionado para a memória",
        )
        self.paste_visual_action = self._make_action(
            "Colar",
            self.paste_visual_element,
            icon=action_icon("pages"),
            shortcuts=[QKeySequence(QKeySequence.StandardKey.Paste)],
            tooltip="Colar o elemento na página atual",
        )
        self.duplicate_visual_action = self._make_action(
            "Duplicar",
            self.duplicate_active_visual_element,
            icon=action_icon("pages"),
            shortcuts=[QKeySequence("Ctrl+D")],
            tooltip="Duplicar o elemento selecionado",
        )
        self.bring_front_action = self._make_action(
            "Na frente",
            lambda: self.move_active_visual_layer("front"),
            icon=action_icon("pages"),
        )
        self.send_back_action = self._make_action(
            "No fundo",
            lambda: self.move_active_visual_layer("back"),
            icon=action_icon("pages"),
        )
        self.bring_forward_action = self._make_action(
            "Avançar",
            lambda: self.move_active_visual_layer("forward"),
            icon=action_icon("pages"),
        )
        self.send_backward_action = self._make_action(
            "Recuar",
            lambda: self.move_active_visual_layer("backward"),
            icon=action_icon("pages"),
        )
        self.merge_pdfs_action = self._make_action(
            "Juntar",
            self.show_merge_dialog,
            icon=action_icon("merge"),
            tooltip="Combinar dois ou mais PDFs em um novo arquivo",
        )
        self.split_pdf_action = self._make_action(
            "Separar",
            self.show_split_dialog,
            icon=action_icon("split"),
            tooltip="Separar o documento por página, intervalo ou seleção",
        )
        self.images_to_pdf_action = self._make_action(
            "Imagens → PDF",
            self.show_images_to_pdf_dialog,
            icon=action_icon("images-to-pdf"),
            tooltip="Converter imagens locais em um novo PDF",
        )
        self.pdf_to_images_action = self._make_action(
            "PDF → Imagens",
            self.show_pdf_to_images_dialog,
            icon=action_icon("pdf-to-images"),
            tooltip="Exportar páginas de um PDF para imagens locais",
        )

        self.text_watermark_action = self._make_action(
            "Marca d'agua",
            self.show_text_watermark_dialog,
            icon=action_icon("watermark"),
            tooltip="Adicionar uma marca d'água e continuar editando ou salvar o resultado",
        )
        self.page_numbers_action = self._make_action(
            "Numerar",
            self.show_page_numbering_dialog,
            icon=action_icon("page-numbers"),
            tooltip="Numerar as páginas e continuar editando ou salvar o resultado",
        )
        self.header_footer_action = self._make_action(
            "Cabeçalho / rodapé",
            self.show_header_footer_dialog,
            icon=action_icon("text-box"),
            tooltip="Aplicar cabeçalho e rodapé e escolher quando salvar",
        )
        self.open_result_action = self._make_action(
            "Abrir resultado",
            self.open_last_result,
            icon=action_icon("open"),
            tooltip="Abrir o último arquivo gerado",
        )
        self.open_result_folder_action = self._make_action(
            "Abrir pasta",
            self.open_last_result_folder,
            icon=action_icon("open"),
            tooltip="Abrir a pasta do último arquivo gerado",
        )
        self.properties_action = self._make_action(
            "Propriedades",
            self.show_properties_dialog,
            icon=action_icon("pages"),
            tooltip="Consultar propriedades e editar os metadados do PDF ativo",
        )
        self.compress_pdf_action = self._make_action(
            "Compactar",
            self.show_compress_pdf_dialog,
            icon=action_icon("compress"),
            tooltip="Compactar o PDF e continuar editando ou salvar o resultado",
        )

        self.previous_page_action = self._make_action(
            "Anterior",
            self.previous_page,
            icon=action_icon("previous"),
            tooltip="Ir para a página anterior",
        )
        self.next_page_action = self._make_action(
            "Próxima",
            self.next_page,
            icon=action_icon("next"),
            tooltip="Ir para a próxima página",
        )
        self.navigation_back_action = self._make_action(
            "Voltar",
            self.navigate_back,
            icon=action_icon("previous"),
            shortcuts=[QKeySequence("Alt+Left")],
            tooltip="Voltar à página visitada anteriormente (Alt+Esquerda)",
        )
        self.navigation_forward_action = self._make_action(
            "Avançar",
            self.navigate_forward,
            icon=action_icon("next"),
            shortcuts=[QKeySequence("Alt+Right")],
            tooltip="Avançar no histórico de páginas (Alt+Direita)",
        )
        self.zoom_out_action = self._make_action(
            "Diminuir",
            self.zoom_out,
            icon=action_icon("zoom-out"),
            shortcuts=[
                QKeySequence(QKeySequence.StandardKey.ZoomOut),
                QKeySequence("Ctrl+-"),
            ],
            tooltip="Diminuir zoom (Ctrl+-)",
        )
        self.zoom_in_action = self._make_action(
            "Aumentar",
            self.zoom_in,
            icon=action_icon("zoom-in"),
            shortcuts=[
                QKeySequence(QKeySequence.StandardKey.ZoomIn),
                QKeySequence("Ctrl+="),
            ],
            tooltip="Aumentar zoom (Ctrl++)",
        )
        self.fit_width_action = self._make_action(
            "Largura",
            self.fit_to_width,
            icon=action_icon("fit-width"),
            tooltip="Ajustar a página à largura do visualizador",
        )
        self.fit_page_action = self._make_action(
            "Página inteira",
            self.fit_to_page,
            icon=action_icon("fit-page"),
            tooltip="Mostrar a página inteira",
        )
        self.continuous_action = self._make_action(
            "Contínua",
            self.set_continuous_mode,
            icon=action_icon("continuous"),
            tooltip="Alternar entre rolagem contínua e uma página por vez",
            checkable=True,
        )
        self.continuous_action.setChecked(True)

    def _build_interface(self) -> None:
        root = QWidget(self)
        root.setObjectName("appRoot")
        root_layout = QVBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        self.ribbon_tabs = QTabWidget(root)
        self.ribbon_tabs.setObjectName("ribbonTabs")
        self.ribbon_tabs.setDocumentMode(True)
        self.ribbon_tabs.setMinimumHeight(124)
        self.ribbon_tabs.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Preferred,
        )
        self.ribbon_tabs.addTab(self._build_home_ribbon(), "Início")
        self.ribbon_tabs.addTab(self._build_pages_ribbon(), "Páginas")
        self.ribbon_tabs.addTab(self._build_edit_ribbon(), "Editar")
        self.ribbon_tabs.addTab(self._build_view_ribbon(), "Visualizar")
        self.ribbon_tabs.addTab(self._build_convert_ribbon(), "Converter")
        self.ribbon_tabs.addTab(self._build_tools_ribbon(), "Ferramentas")
        root_layout.addWidget(self.ribbon_tabs)

        self.content_stack = QStackedWidget(root)
        self.content_stack.addWidget(self.home_view)
        self.content_stack.addWidget(self.editor_view)
        root_layout.addWidget(self.content_stack, 1)
        self.setCentralWidget(root)

        status_bar = self.statusBar()
        self.status_message = QLabel("Pronto.", status_bar)
        self.status_message.setObjectName("statusMessage")
        self.page_status = QLabel("Nenhum documento aberto", status_bar)
        self.page_status.setObjectName("pageStatus")
        self.page_status.setMinimumWidth(145)
        self.page_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.zoom_selector = ZoomSelector(status_bar)
        self.zoom_selector.setObjectName("zoomSelector")
        status_bar.setSizeGripEnabled(False)
        status_bar.addWidget(self.status_message, 1)
        status_bar.addPermanentWidget(self.page_status)
        status_bar.addPermanentWidget(self.zoom_selector)

    def _build_home_ribbon(self) -> QWidget:
        page = QWidget(self)
        page.setObjectName("ribbonPage")
        layout = QHBoxLayout(page)
        layout.setContentsMargins(9, 3, 9, 5)
        layout.setSpacing(4)
        layout.addWidget(
            self._ribbon_group(
                "Arquivo",
                [
                    self._tool_button(self.open_action),
                    self._tool_button(self.save_action),
                    self._tool_button(self.save_as_action),
                    self._tool_button(self.close_document_action),
                ],
            )
        )
        layout.addWidget(
            self._ribbon_group(
                "Histórico",
                [
                    self._tool_button(self.undo_action),
                    self._tool_button(self.redo_action),
                ],
            )
        )
        layout.addWidget(
            self._ribbon_group(
                "Documentos",
                [
                    self._tool_button(self.merge_pdfs_action),
                    self._tool_button(self.split_pdf_action),
                ],
            )
        )
        layout.addWidget(
            self._ribbon_group(
                "Impressão",
                [self._tool_button(self.print_action)],
            )
        )
        layout.addStretch(1)
        return page

    def _build_edit_ribbon(self) -> QWidget:
        page = QWidget(self)
        page.setObjectName("ribbonPage")
        layout = QHBoxLayout(page)
        layout.setContentsMargins(9, 3, 9, 5)
        layout.setSpacing(4)
        self.text_box_font_spin = StepSpinBox(page)
        self.text_box_font_spin.setObjectName("ribbonInlineSpin")
        self.text_box_font_spin.setRange(6, 96)
        self.text_box_font_spin.setValue(14)
        self.text_box_font_spin.setPrefix("Tam. ")

        self.text_box_alignment_combo = QComboBox(page)
        self.text_box_alignment_combo.setObjectName("ribbonInlineCombo")
        self.text_box_alignment_combo.addItem("Esquerda", "left")
        self.text_box_alignment_combo.addItem("Centro", "center")
        self.text_box_alignment_combo.addItem("Direita", "right")

        self.text_box_color_combo = QComboBox(page)
        self.text_box_color_combo.setObjectName("ribbonInlineCombo")
        self._populate_color_combo(self.text_box_color_combo)
        self.text_box_color_combo.setCurrentIndex(self.text_box_color_combo.findData("#FFFFFF"))

        self.text_box_position_combo = QComboBox(page)
        self.text_box_position_combo.setObjectName("ribbonInlineCombo")
        self.text_box_position_combo.addItem("Topo", (0.12, 0.12, 0.24, 0.07))
        self.text_box_position_combo.addItem("Centro", (0.38, 0.46, 0.24, 0.07))
        self.text_box_position_combo.addItem("Rodape", (0.12, 0.78, 0.24, 0.07))

        self.annotation_color_combo = QComboBox(page)
        self.annotation_color_combo.setObjectName("ribbonInlineCombo")
        self._populate_color_combo(self.annotation_color_combo)

        self.annotation_stroke_spin = StepSpinBox(page)
        self.annotation_stroke_spin.setObjectName("ribbonInlineSpin")
        self.annotation_stroke_spin.setRange(1, 40)
        self.annotation_stroke_spin.setValue(2)
        self.annotation_stroke_spin.setPrefix("Pincel ")

        forms_menu = QMenu(self)
        forms_menu.addAction(self.freehand_action)
        forms_menu.addSeparator()
        forms_menu.addAction(self.add_rectangle_action)
        forms_menu.addAction(self.add_ellipse_action)
        forms_menu.addAction(self.add_triangle_action)
        forms_menu.addAction(self.add_diamond_action)
        forms_menu.addSeparator()
        forms_menu.addAction(self.add_line_action)
        forms_menu.addAction(self.add_arrow_action)
        forms_menu.addSeparator()
        forms_menu.addAction(self.add_highlight_action)
        self._forms_button = self._menu_button(
            "Formas",
            action_icon("shapes"),
            forms_menu,
        )

        element_menu = QMenu(self)
        element_menu.addAction(self.bring_front_action)
        element_menu.addAction(self.send_back_action)
        element_menu.addAction(self.bring_forward_action)
        element_menu.addAction(self.send_backward_action)
        element_menu.addSeparator()
        element_menu.addAction(self.duplicate_visual_action)
        element_menu.addAction(self.delete_visual_action)
        element_menu.addSeparator()
        element_menu.addAction(self.undo_action)
        element_menu.addAction(self.redo_action)
        self._element_more_options_button = self._menu_button(
            "Mais opções",
            action_icon("more"),
            element_menu,
        )
        fill_shape_button = self._tool_button(self.fill_shape_action)
        fill_shape_button.setMinimumWidth(72)

        layout.addWidget(
            self._ribbon_group(
                "Texto",
                [
                    self._tool_button(self.add_text_box_action),
                    self.text_box_font_spin,
                    self.text_box_alignment_combo,
                    self.text_box_color_combo,
                    self.text_box_position_combo,
                ],
            )
        )
        layout.addWidget(
            self._ribbon_group(
                "Imagens",
                [
                    self._tool_button(self.add_image_action),
                    self._tool_button(self.add_signature_action),
                ],
            )
        )
        layout.addWidget(
            self._ribbon_group(
                "Marcações",
                [
                    self._forms_button,
                    self.annotation_color_combo,
                    self.annotation_stroke_spin,
                    fill_shape_button,
                ],
                controls_spacing=7,
            )
        )
        layout.addWidget(
            self._ribbon_group(
                "Elemento",
                [
                    *self._build_element_ribbon_buttons(),
                    self._element_more_options_button,
                ],
                controls_spacing=7,
            )
        )
        layout.addStretch(1)
        self._update_element_ribbon_compact_mode(self.width())
        self._sync_fill_shape_action_icon()
        return page

    def _build_view_ribbon(self) -> QWidget:
        page = QWidget(self)
        page.setObjectName("ribbonPage")
        layout = QHBoxLayout(page)
        layout.setContentsMargins(9, 3, 9, 5)
        layout.setSpacing(4)

        page_box = QWidget(page)
        page_layout = QVBoxLayout(page_box)
        page_layout.setContentsMargins(6, 0, 6, 0)
        page_layout.setSpacing(2)
        page_caption = QLabel("Página", page_box)
        page_caption.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.page_selector = StepSpinBox(page_box)
        self.page_selector.setAccessibleName("Número da página")
        self.page_selector.setToolTip("Digite o número da página desejada")
        self.page_selector.setMinimum(1)
        self.page_selector.setMaximum(1)
        self.page_selector.setMinimumWidth(80)
        self.page_selector.setMaximumWidth(132)
        self.page_selector.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        page_layout.addWidget(page_caption)
        page_layout.addWidget(self.page_selector)
        layout.addWidget(
            self._ribbon_group(
                "Navegação",
                [
                    self._tool_button(self.navigation_back_action),
                    self._tool_button(self.navigation_forward_action),
                    self._tool_button(self.previous_page_action),
                    page_box,
                    self._tool_button(self.next_page_action),
                ],
            )
        )
        layout.addWidget(
            self._ribbon_group(
                "Zoom",
                [
                    self._tool_button(self.zoom_out_action),
                    self._tool_button(self.zoom_in_action),
                    self._tool_button(self.fit_width_action),
                    self._tool_button(self.fit_page_action),
                ],
            )
        )
        layout.addWidget(
            self._ribbon_group(
                "Exibição",
                [
                    self._tool_button(self.continuous_action),
                    self._tool_button(self.temporary_rotation_action),
                    self._tool_button(self.full_screen_action),
                    self._tool_button(self.dark_theme_action),
                ],
            )
        )
        layout.addStretch(1)
        return page

    def _build_convert_ribbon(self) -> QWidget:
        page = QWidget(self)
        page.setObjectName("ribbonPage")
        layout = QHBoxLayout(page)
        layout.setContentsMargins(9, 3, 9, 5)
        layout.setSpacing(4)
        layout.addWidget(
            self._ribbon_group(
                "Conversão",
                [
                    self._tool_button(self.images_to_pdf_action),
                    self._tool_button(self.pdf_to_images_action),
                ],
            )
        )
        layout.addStretch(1)
        return page

    def _build_tools_ribbon(self) -> QWidget:
        page = QWidget(self)
        page.setObjectName("ribbonPage")
        layout = QHBoxLayout(page)
        layout.setContentsMargins(9, 3, 9, 5)
        layout.setSpacing(4)
        layout.addWidget(
            self._ribbon_group(
                "Ferramentas",
                [
                    self._tool_button(self.text_watermark_action),
                    self._tool_button(self.page_numbers_action),
                    self._tool_button(self.header_footer_action),
                    self._tool_button(self.properties_action),
                    self._tool_button(self.open_result_action),
                    self._tool_button(self.open_result_folder_action),
                    self._tool_button(self.compress_pdf_action),
                ],
            )
        )
        layout.addStretch(1)
        return page

    def _build_pages_ribbon(self) -> QWidget:
        page = QWidget(self)
        page.setObjectName("ribbonPage")
        layout = QHBoxLayout(page)
        layout.setContentsMargins(9, 3, 9, 5)
        layout.setSpacing(4)
        layout.addWidget(
            self._ribbon_group(
                "Rotação",
                [
                    self._tool_button(self.rotate_left_action),
                    self._tool_button(self.rotate_right_action),
                    self._tool_button(self.rotate_180_action),
                ],
            )
        )
        layout.addWidget(
            self._ribbon_group(
                "Organizar",
                [
                    self._tool_button(self.delete_pages_action),
                    self._tool_button(self.restore_deleted_pages_action),
                ],
            )
        )
        layout.addWidget(
            self._ribbon_group(
                "Exportar",
                [self._tool_button(self.extract_pages_action)],
            )
        )
        selection_group = self._ribbon_group(
            "Seleção",
            [
                self._tool_button(self.select_all_pages_action),
                self._tool_button(self.select_even_pages_action),
                self._tool_button(self.select_odd_pages_action),
                self._tool_button(self.select_page_range_action),
            ],
            controls_spacing=7,
        )
        layout.addWidget(selection_group)
        layout.addWidget(
            self._ribbon_group(
                "Documentos",
                [
                    self._tool_button(self.merge_pdfs_action),
                    self._tool_button(self.split_pdf_action),
                ],
            )
        )
        self._pages_hint = self._ribbon_hint()
        layout.addWidget(self._pages_hint)
        layout.addStretch(1)
        return page

    def _ribbon_group(
        self,
        title: str,
        widgets: list[QWidget],
        *,
        controls_spacing: int = 2,
    ) -> QFrame:
        group = QFrame(self)
        group.setObjectName("ribbonGroup")
        group_layout = QVBoxLayout(group)
        group_layout.setContentsMargins(7, 1, 8, 1)
        group_layout.setSpacing(0)

        controls = QHBoxLayout()
        controls.setContentsMargins(0, 0, 0, 0)
        controls.setSpacing(controls_spacing)
        for widget in widgets:
            controls.addWidget(widget)
        group_layout.addLayout(controls, 1)

        caption = QLabel(title, group)
        caption.setObjectName("ribbonGroupCaption")
        caption.setAlignment(Qt.AlignmentFlag.AlignCenter)
        group_layout.addWidget(caption)
        return group

    @staticmethod
    def _populate_color_combo(combo: QComboBox) -> None:
        combo.addItem("Azul", "#2F80ED")
        combo.addItem("Amarelo", "#F2C94C")
        combo.addItem("Vermelho", "#EB5757")
        combo.addItem("Verde", "#27AE60")
        combo.addItem("Preto", "#1B2430")
        combo.addItem("Branco", "#FFFFFF")
        combo.addItem("Personalizada...", "__custom__")

    def _build_element_ribbon_buttons(self) -> list[QToolButton]:
        buttons = [
            self._tool_button(self.copy_visual_action),
            self._tool_button(self.paste_visual_action),
        ]
        self._element_ribbon_buttons = buttons
        return buttons

    def _menu_button(self, text: str, icon: QIcon, menu: QMenu) -> QToolButton:
        button = QToolButton(self)
        button.setObjectName("ribbonButton")
        button.setText(text)
        button.setIcon(icon)
        button.setMenu(menu)
        button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        button.setIconSize(QSize(23, 23))
        button.setAutoRaise(False)
        button.setToolTip(f"Abrir {text.lower()}")
        button.setStatusTip(button.toolTip())
        return button

    def _set_ribbon_button_compact(self, button: QToolButton, compact: bool) -> None:
        if button.property("compact") == compact:
            return
        button.setProperty("compact", compact)
        style = button.style()
        style.unpolish(button)
        style.polish(button)
        button.update()

    def _update_element_ribbon_compact_mode(self, width: int) -> None:
        compact = False
        if compact == self._element_ribbon_compact:
            button_style = Qt.ToolButtonStyle.ToolButtonTextUnderIcon
        else:
            self._element_ribbon_compact = compact
            button_style = Qt.ToolButtonStyle.ToolButtonTextUnderIcon
        for button in self._element_ribbon_buttons:
            button.setToolButtonStyle(button_style)
            self._set_ribbon_button_compact(button, compact)
        if self._element_more_options_button is not None:
            self._element_more_options_button.setToolButtonStyle(
                Qt.ToolButtonStyle.ToolButtonTextUnderIcon
            )
            self._set_ribbon_button_compact(self._element_more_options_button, compact)

    def _ribbon_hint(self) -> QFrame:
        hint = QFrame(self)
        hint.setObjectName("ribbonHint")
        layout = QHBoxLayout(hint)
        layout.setContentsMargins(10, 6, 12, 6)
        layout.setSpacing(9)

        icon = QLabel(hint)
        icon.setPixmap(action_icon("pages").pixmap(22, 22))
        layout.addWidget(icon)
        copy = QVBoxLayout()
        copy.setSpacing(0)
        title = QLabel("Seleção e reordenação", hint)
        title.setObjectName("ribbonHintTitle")
        copy.addWidget(title)
        text = QLabel("Ctrl/Shift seleciona · arraste para mover", hint)
        text.setObjectName("ribbonHintText")
        copy.addWidget(text)
        layout.addLayout(copy)
        return hint

    def changeEvent(self, event: QEvent) -> None:  # noqa: N802 - Qt override
        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange and hasattr(self, "full_screen_action"):
            self._sync_full_screen_actions()

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802 - Qt override
        super().resizeEvent(event)
        self._update_element_ribbon_compact_mode(event.size().width())
        if hasattr(self, "_pages_hint"):
            self._pages_hint.setVisible(event.size().width() >= 1120)

    def _connect_signals(self) -> None:
        self.home_view.open_requested.connect(self.choose_pdf)
        self.home_view.images_to_pdf_requested.connect(self.show_images_to_pdf_dialog)
        self.home_view.pdf_to_images_requested.connect(self.show_pdf_to_images_dialog)
        self.editor_view.thumbnails.page_activated.connect(self.go_to_page)
        self.editor_view.thumbnails.selection_changed.connect(self._on_thumbnail_selection_changed)
        self.editor_view.thumbnails.order_changed.connect(self._on_pages_reordered)
        self.editor_view.thumbnails.visible_pages_changed.connect(
            self.thumbnail_service.request_pages
        )
        self.thumbnail_service.thumbnail_ready.connect(self.editor_view.thumbnails.set_thumbnail)

        navigator = self.editor_view.pdf_view.pageNavigator()
        navigator.currentPageChanged.connect(self._on_current_page_changed)
        self.editor_view.pdf_view.horizontalScrollBar().valueChanged.connect(
            self._refresh_text_box_overlay
        )
        self.editor_view.pdf_view.verticalScrollBar().valueChanged.connect(
            self._refresh_text_box_overlay
        )
        self.page_selector.valueChanged.connect(self._on_page_selector_changed)

        self.editor_view.pdf_view.zoomFactorChanged.connect(self._on_zoom_factor_changed)
        self.editor_view.pdf_view.zoomModeChanged.connect(self._on_zoom_mode_changed)
        self.zoom_selector.zoom_factor_requested.connect(self.set_zoom_factor)
        self.zoom_selector.zoom_mode_requested.connect(self.set_zoom_mode)
        self.editor_view.text_box_overlay.boxMoved.connect(self.move_active_text_box)
        self.editor_view.text_box_overlay.elementMoved.connect(self.move_visual_element)
        self.editor_view.text_box_overlay.elementSelected.connect(self.select_visual_element)
        self.editor_view.text_box_overlay.elementDeselected.connect(self.deselect_visual_element)
        self.editor_view.text_box_overlay.elementDeleted.connect(self.delete_visual_element)
        self.editor_view.text_box_overlay.freehandCreated.connect(self.add_freehand_element)
        self.editor_view.text_box_overlay.textEdited.connect(self.update_active_text_box_text)
        self.editor_view.text_box_overlay.undoRequested.connect(self.undo)
        self.editor_view.text_box_overlay.redoRequested.connect(self.redo)
        self.text_box_font_spin.valueChanged.connect(self.update_active_text_box)
        self.text_box_alignment_combo.currentIndexChanged.connect(self.update_active_text_box)
        self.text_box_color_combo.currentIndexChanged.connect(self._on_text_box_color_changed)
        self.text_box_position_combo.currentIndexChanged.connect(self.update_active_text_box)
        self.annotation_color_combo.currentIndexChanged.connect(self.update_annotation_style)
        self.annotation_color_combo.activated.connect(self.choose_custom_annotation_color)
        self.annotation_stroke_spin.valueChanged.connect(self.update_annotation_style)

    @Slot()
    def choose_pdf(self) -> None:
        if self._is_busy:
            return
        selected, _ = QFileDialog.getOpenFileName(
            self,
            "Abrir PDF",
            str(self._initial_open_directory()),
            "Documentos PDF (*.pdf)",
        )
        if selected:
            self.open_pdf(selected)

    @Slot()
    def show_split_from_home(self) -> None:
        if self._is_busy:
            return
        if self.session.is_active:
            self.show_split_dialog()
            return

        selected, _ = QFileDialog.getOpenFileName(
            self,
            "Separar PDF",
            str(self._initial_open_directory()),
            "Documentos PDF (*.pdf)",
        )
        if selected:
            self._show_split_dialog_after_open = True
            self.open_pdf(selected)

    def open_pdf(self, path: str | Path) -> None:
        self._begin_open_pdf(path, confirm_dirty=True)

    def _begin_open_pdf(self, path: str | Path, *, confirm_dirty: bool) -> None:
        if self._is_busy:
            self._set_status("Aguarde a operação atual terminar.")
            return
        if confirm_dirty and self.session.is_dirty and not self._confirm_close_dirty():
            self._set_status("Abertura cancelada; o documento atual foi mantido.")
            return

        self._open_request_id += 1
        request_id = self._open_request_id
        self._opening = True
        self._pending_metadata = None
        self._set_status("Validando o PDF...")
        self._update_action_state()

        worker = FunctionWorker(self.document_service.inspect, Path(path))
        worker.signals.succeeded.connect(
            lambda metadata, token=request_id: self._on_inspection_succeeded(token, metadata)
        )
        worker.signals.failed.connect(
            lambda error, token=request_id: self._on_inspection_failed(token, error)
        )
        self._start_worker(worker)

    @Slot()
    def save_current(self) -> None:
        if not self.session.is_active or self._is_busy:
            return
        self._commit_active_text_box_editor()
        if self.session.save_destination is None:
            self.save_as()
            return
        destination = self.session.save_destination
        allow_replace = destination.exists() and self._confirm_replace(destination)
        if destination.exists() and not allow_replace:
            return
        self._begin_save(destination, allow_replace=allow_replace)

    @Slot()
    def save_as(self) -> None:
        if not self.session.is_active or self.session.source_path is None:
            return
        if self._is_busy:
            return
        self._commit_active_text_box_editor()

        suggested = (
            self.session.save_destination
            or self._working_save_suggestion
            or self.session.source_path.with_name(f"{self.session.source_path.stem}_copia.pdf")
        )
        selected, _ = QFileDialog.getSaveFileName(
            self,
            "Salvar PDF como",
            str(suggested),
            "Documentos PDF (*.pdf)",
            options=QFileDialog.Option.DontConfirmOverwrite,
        )
        if not selected:
            return

        destination = Path(selected)
        if destination.suffix.lower() != ".pdf":
            destination = destination.with_suffix(".pdf")
        allow_replace = destination.exists() and self._confirm_replace(destination)
        if destination.exists() and not allow_replace:
            return
        self._begin_save(destination, allow_replace=allow_replace)

    @Slot()
    def print_document(self) -> None:
        source = self.session.source_path
        if source is None or not self.session.is_active or self._is_busy:
            return
        self._commit_active_text_box_editor()

        self._printing = True
        self._set_status("Preparando a visualização de impressão...")
        self._update_action_state()
        worker = FunctionWorker(
            self.print_service.create_session_snapshot,
            source,
            tuple(self.session.page_order),
            dict(self.session.rotations),
            text_boxes=tuple(self.session.text_boxes),
            images=tuple(self.session.images),
            shapes=tuple(self.session.shapes),
            freehand=tuple(self.session.freehand),
            visual_order=tuple(self.session.visual_order),
        )
        worker.signals.succeeded.connect(self._on_print_snapshot_ready)
        worker.signals.failed.connect(self._on_print_failed)
        self._start_worker(worker)

    def _on_print_snapshot_ready(self, result: object) -> None:
        snapshot = Path(result) if isinstance(result, (str, Path)) else None
        if snapshot is None or not snapshot.is_file():
            self._on_print_failed(PdfOperationError(PdfErrorCode.PRINT_FAILED, operation="print"))
            return

        self._print_snapshot_path = snapshot
        navigator = self.editor_view.pdf_view.pageNavigator()
        dialog = PrintPreviewDialog(
            snapshot,
            self.print_service,
            page_count=self.session.page_count,
            current_page=navigator.currentPage(),
            selected_pages=tuple(sorted(self.session.selected_pages)),
            parent=self,
        )
        dialog.printer.setCreator(APP_NAME)
        dialog.printer.setDocName(self.session.display_name or snapshot.name)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            self._clear_print_snapshot()
            self._printing = False
            self._set_status("Impressão cancelada.")
            self._update_action_state()
            return

        self._set_status("Enviando o documento para a impressora...")
        worker = FunctionWorker(
            self.print_service.print_pdf_to_printer,
            snapshot,
            dialog.printer,
            page_indexes=dialog.page_indexes,
        )
        worker.signals.succeeded.connect(self._on_print_succeeded)
        worker.signals.failed.connect(self._on_print_failed)
        self._start_worker(worker)

    def _on_print_succeeded(self, result: object) -> None:
        self._clear_print_snapshot()
        self._printing = False
        pages_printed = result.pages_printed if isinstance(result, PrintResult) else 0
        if pages_printed == 1:
            self._set_status("1 página enviada para impressão.")
        else:
            self._set_status(f"{pages_printed} páginas enviadas para impressão.")
        self._update_action_state()

    def _on_print_failed(self, error: object) -> None:
        self._clear_print_snapshot()
        self._printing = False
        normalized = self._normalize_error(error, operation="print")
        self._record_error(normalized)
        self._set_status("Não foi possível imprimir o documento.")
        ErrorPresenter.show(self, normalized)
        self._update_action_state()

    def _clear_print_snapshot(self) -> None:
        snapshot = self._print_snapshot_path
        self._print_snapshot_path = None
        if snapshot is not None:
            self._remove_private_preview(snapshot)

    def _begin_save(self, destination: Path, *, allow_replace: bool) -> None:
        source = self.session.source_path
        if source is None or self._is_busy:
            return
        self._commit_active_text_box_editor()
        self._saving = True
        self._set_status("Salvando uma cópia segura...")
        self._update_action_state()

        if self.session.is_identity:
            worker = FunctionWorker(
                self.document_service.copy_as,
                source,
                destination,
                self.session.source_page_count,
                allow_replace=allow_replace,
            )
        else:
            worker = FunctionWorker(
                self.page_service.write_pages,
                source,
                destination,
                tuple(self.session.page_order),
                dict(self.session.rotations),
                text_boxes=tuple(self.session.text_boxes),
                images=tuple(self.session.images),
                shapes=tuple(self.session.shapes),
                freehand=tuple(self.session.freehand),
                visual_order=tuple(self.session.visual_order),
                allow_replace=allow_replace,
                operation="save",
            )
        worker.signals.succeeded.connect(self._on_save_succeeded)
        worker.signals.failed.connect(self._on_save_failed)
        self._start_worker(worker)

    @Slot()
    def close_document(self) -> None:
        if not self.session.is_active or self._is_busy:
            return
        if self.session.is_dirty and not self._confirm_close_dirty():
            return

        self._open_request_id += 1
        self._opening = False
        self._discard_loading_document()
        self._discard_preview_document()
        self.thumbnail_service.reset()

        old_document = self._document
        old_preview_path = self._active_preview_path
        working_source_path = self._working_source_path
        self._active_preview_path = None
        self._working_source_path = None
        self._working_save_suggestion = None
        self._active_text_box_id = None
        self._document = QPdfDocument(self)
        self.editor_view.pdf_view.setDocument(self._document)
        old_document.close()
        old_document.deleteLater()
        if old_preview_path is not None and not self._is_reeditable_effect_base(old_preview_path):
            self._remove_private_preview(old_preview_path)
        if working_source_path is not None:
            self._remove_private_preview(working_source_path)

        self.session.close_document()
        self._clear_reeditable_effect_state()
        self._active_metadata = None
        self._reset_navigation_history()
        self.editor_view.clear_document()
        self.content_stack.setCurrentWidget(self.home_view)
        self.setWindowTitle(APP_NAME)
        self._set_document_active(False)
        self._set_status("Documento fechado.")
        self.home_view.open_button.setFocus(Qt.FocusReason.OtherFocusReason)

    @Slot(bool)
    def toggle_full_screen(self, checked: bool) -> None:
        if checked:
            if self.isFullScreen():
                self._sync_full_screen_actions()
                return
            self._was_maximized_before_full_screen = self.isMaximized()
            self.showFullScreen()
            self._sync_full_screen_actions()
            self._set_status("Modo de tela cheia ativado. Pressione Esc para sair.")
            return
        self.exit_full_screen()

    @Slot()
    def exit_full_screen(self) -> None:
        if not self.isFullScreen():
            self._sync_full_screen_actions()
            return
        if self._was_maximized_before_full_screen:
            self.showMaximized()
        else:
            self.showNormal()
        self._sync_full_screen_actions()
        self._set_status("Modo de tela cheia encerrado.")

    def _sync_full_screen_actions(self) -> None:
        is_full_screen = self.isFullScreen()
        with QSignalBlocker(self.full_screen_action):
            self.full_screen_action.setChecked(is_full_screen)
        self.exit_full_screen_action.setEnabled(is_full_screen)

    @Slot(bool)
    def toggle_dark_theme(self, checked: bool) -> None:
        set_dark_theme(checked)
        application = QApplication.instance()
        if isinstance(application, QApplication):
            application.setStyleSheet(light_stylesheet())
            application.setWindowIcon(application_icon())
        self.setWindowIcon(application_icon())
        self.update()
        self.home_view.update()
        self.editor_view.update()
        self.editor_view.pdf_view.viewport().update()
        self.editor_view.thumbnails.viewport().update()
        if checked:
            self._set_status("Tema escuro ativado.")
        else:
            self._set_status("Tema claro ativado.")

    @Slot()
    def show_temporary_rotation_dialog(self) -> None:
        if not self.session.is_active or self._is_busy:
            return
        page = self.editor_view.pdf_view.pageNavigator().currentPage()
        dialog = TemporaryRotationDialog(self._document, page, self)
        dialog.exec()

    @Slot()
    def rotate_left(self) -> None:
        self._apply_session_edit(
            lambda: self.session.rotate_selected(-90),
            progress_message="Girando as páginas selecionadas...",
            success_message="Rotação para a esquerda aplicada.",
        )

    @Slot()
    def rotate_right(self) -> None:
        self._apply_session_edit(
            lambda: self.session.rotate_selected(90),
            progress_message="Girando as páginas selecionadas...",
            success_message="Rotação para a direita aplicada.",
        )

    @Slot()
    def rotate_180(self) -> None:
        self._apply_session_edit(
            lambda: self.session.rotate_selected(180),
            progress_message="Girando as páginas selecionadas em 180°...",
            success_message="Rotação de 180° aplicada.",
        )

    @Slot()
    def delete_selected_pages(self) -> None:
        if not self.session.is_active or self._is_busy:
            return
        selected_count = len(self.session.selected_pages)
        if selected_count == 0:
            return
        if selected_count >= self.session.page_count:
            QMessageBox.warning(
                self,
                "Não é possível excluir",
                "O documento deve manter pelo menos uma página.",
            )
            return

        noun = "página selecionada" if selected_count == 1 else "páginas selecionadas"
        answer = self._ask_question(
            "Excluir páginas?",
            f"Excluir {selected_count} {noun}? Você poderá desfazer esta alteração.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self._apply_session_edit(
            self.session.delete_selected,
            progress_message="Excluindo as páginas selecionadas...",
            success_message="Páginas excluídas.",
        )

    @Slot()
    def restore_deleted_pages(self) -> None:
        self._apply_session_edit(
            self.session.restore_deleted_pages,
            progress_message="Restaurando as páginas excluídas...",
            success_message="Páginas excluídas restauradas ao final do documento.",
        )

    @Slot()
    def undo(self) -> None:
        self._commit_active_text_box_editor()
        target = self.session.undo_stack[-1] if self.session.undo_stack else None
        if self._history_target_needs_preview(target):
            self._apply_session_edit(
                self.session.undo,
                progress_message="Desfazendo a última alteração...",
                success_message="Alteração desfeita.",
            )
            return
        self._apply_text_box_edit(
            self.session.undo,
            progress_message="Desfazendo a última alteração...",
            success_message="Alteração desfeita.",
        )

    @Slot()
    def redo(self) -> None:
        self._commit_active_text_box_editor()
        target = self.session.redo_stack[-1] if self.session.redo_stack else None
        if self._history_target_needs_preview(target):
            self._apply_session_edit(
                self.session.redo,
                progress_message="Refazendo a última alteração...",
                success_message="Alteração refeita.",
            )
            return
        self._apply_text_box_edit(
            self.session.redo,
            progress_message="Refazendo a última alteração...",
            success_message="Alteração refeita.",
        )

    @Slot()
    def extract_selected_pages(self) -> None:
        if (
            not self.session.is_active
            or self.session.source_path is None
            or self._is_busy
            or not self.session.selected_pages
        ):
            return

        suggested = self.session.source_path.with_name(
            f"{self.session.source_path.stem}_paginas.pdf"
        )
        selected, _ = QFileDialog.getSaveFileName(
            self,
            "Extrair páginas selecionadas",
            str(suggested),
            "Documentos PDF (*.pdf)",
            options=QFileDialog.Option.DontConfirmOverwrite,
        )
        if not selected:
            return

        destination = Path(selected)
        if destination.suffix.lower() != ".pdf":
            destination = destination.with_suffix(".pdf")
        allow_replace = destination.exists() and self._confirm_replace(destination)
        if destination.exists() and not allow_replace:
            return
        self._begin_extract(destination, allow_replace=allow_replace)

    @Slot()
    def select_all_pages(self) -> None:
        self._apply_page_selection(set(range(self.session.page_count)))

    @Slot()
    def select_even_pages(self) -> None:
        self._apply_page_selection(
            {page for page in range(self.session.page_count) if (page + 1) % 2 == 0}
        )

    @Slot()
    def select_odd_pages(self) -> None:
        self._apply_page_selection(
            {page for page in range(self.session.page_count) if (page + 1) % 2 == 1}
        )

    @Slot()
    def select_page_range(self) -> None:
        if not self.session.is_active or self._is_busy:
            return
        expression, accepted = QInputDialog.getText(
            self,
            "Selecionar páginas",
            "Informe páginas ou intervalos separados por vírgula.\nExemplo: 1-3, 5, 8-10",
        )
        if not accepted:
            return
        try:
            groups = parse_page_ranges(expression, self.session.page_count)
        except ValueError as error:
            QMessageBox.warning(
                self,
                "Intervalo inválido",
                str(error),
            )
            return
        pages = {page for group in groups for page in group}
        self._apply_page_selection(pages)

    def _apply_page_selection(self, pages: set[int]) -> None:
        if not self.session.is_active or self._is_busy:
            return
        current_page = self._target_annotation_page()
        self._annotation_target_page = current_page
        self.editor_view.thumbnails.set_selected_pages(
            pages,
            current_page=current_page,
        )
        self._on_thumbnail_selection_changed(pages)

    def _begin_extract(self, destination: Path, *, allow_replace: bool) -> None:
        source = self.session.source_path
        selected_pages = tuple(self.session.selected_source_pages)
        if source is None or not selected_pages or self._is_busy:
            return

        self._extracting = True
        self._set_status("Extraindo as páginas selecionadas...")
        self._update_action_state()
        worker = FunctionWorker(
            self.page_service.write_pages,
            source,
            destination,
            selected_pages,
            dict(self.session.rotations),
            text_boxes=tuple(self.session.text_boxes),
            images=tuple(self.session.images),
            shapes=tuple(self.session.shapes),
            freehand=tuple(self.session.freehand),
            visual_order=tuple(self.session.visual_order),
            allow_replace=allow_replace,
            operation="extract",
        )
        worker.signals.succeeded.connect(self._on_extract_succeeded)
        worker.signals.failed.connect(self._on_extract_failed)
        self._start_worker(worker)

    @Slot()
    def show_merge_dialog(self) -> None:
        if self._is_busy:
            return
        if self.session.is_active and self.session.selected_pages:
            self._set_status(
                "Juntar combina arquivos PDF inteiros; para usar páginas selecionadas, use Separar."
            )

        initial_paths: tuple[Path, ...] = ()
        if self.session.is_active and not self.session.is_dirty:
            current_path = self.session.save_destination or self.session.source_path
            if current_path is not None:
                initial_paths = (current_path,)

        dialog = MergePdfDialog(self, initial_paths=initial_paths)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        sources = dialog.ordered_paths
        insert_separator_pages = dialog.insert_separator_pages
        if len(sources) < 2:
            return

        suggested = sources[0].with_name(f"{sources[0].stem}_unido.pdf")
        selected, _ = QFileDialog.getSaveFileName(
            self,
            "Salvar PDF unido",
            str(suggested),
            "Documentos PDF (*.pdf)",
            options=QFileDialog.Option.DontConfirmOverwrite,
        )
        if not selected:
            return

        destination = Path(selected)
        if destination.suffix.lower() != ".pdf":
            destination = destination.with_suffix(".pdf")
        allow_replace = destination.exists() and self._confirm_replace(destination)
        if destination.exists() and not allow_replace:
            return
        self._begin_merge(
            sources,
            destination,
            allow_replace=allow_replace,
            insert_separator_pages=insert_separator_pages,
        )

    @Slot()
    def show_split_dialog(self) -> None:
        source_path = self.session.source_path
        if not self.session.is_active or source_path is None or self._is_busy:
            return

        initial_directory = (
            self.session.save_destination.parent
            if self.session.save_destination is not None
            else source_path.parent
        )
        dialog = SplitPdfDialog(
            self,
            page_count=self.session.page_count,
            selected_pages=self.session.selected_pages,
            source_name=self.session.display_name,
            initial_directory=initial_directory,
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        destination_directory = dialog.directory
        groups = dialog.groups
        if destination_directory is None or not groups:
            return

        effective_source = self._active_preview_path or source_path
        self._begin_split(
            effective_source,
            destination_directory,
            groups,
            output_stem=source_path.stem,
            output_prefix=dialog.output_prefix,
            output_suffix=dialog.output_suffix,
        )

    @Slot()
    def show_images_to_pdf_dialog(self) -> None:
        if self._is_busy:
            return

        dialog = ImagesToPdfDialog(self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        sources = dialog.ordered_paths
        destination = dialog.destination
        if destination is None or not sources:
            return

        allow_replace = destination.exists() and self._confirm_replace(destination)
        if destination.exists() and not allow_replace:
            return

        self._begin_images_to_pdf(
            sources,
            destination,
            rotations=dialog.rotations,
            allow_replace=allow_replace,
        )

    @Slot()
    def show_pdf_to_images_dialog(self) -> None:
        if self._is_busy:
            return

        source = self._active_preview_path or self.session.source_path
        initial_directory = (
            str(source.parent) if source is not None else str(self._initial_open_directory())
        )
        dialog = PdfToImagesDialog(
            self,
            initial_source=source,
            initial_directory=initial_directory,
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        source_path = dialog.source_path
        destination_directory = dialog.destination_directory
        if source_path is None or destination_directory is None:
            return

        self._begin_pdf_to_images(
            source_path,
            destination_directory,
            page_numbers=dialog.ordered_pages,
            rotations=dialog.rotations,
            image_format=dialog.image_format,
            output_prefix=dialog.output_prefix,
            output_suffix=dialog.output_suffix,
        )

    @Slot()
    def show_text_watermark_dialog(self) -> None:
        source_path = self.session.source_path
        if not self.session.is_active or source_path is None or self._is_busy:
            return

        initial_destination = self._suggest_tool_destination("marca_dagua")
        dialog = TextWatermarkDialog(
            self,
            source_name=self.session.display_name,
            initial_destination=initial_destination,
            config=self._watermark_config,
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        if dialog.remove_requested:
            self._remove_watermark()
            return

        text = dialog.watermark_text
        target = self._resolve_tool_output(dialog)
        if target is None or not text:
            return
        destination, allow_replace, continue_editing = target

        if self._watermark_base_source is not None and self._watermark_base_source.exists():
            effective_source = self._watermark_base_source
        else:
            effective_source = self._active_preview_path or source_path
            if continue_editing:
                self._watermark_base_source = effective_source

        self._pending_watermark_config = dialog.get_config()
        self._begin_text_watermark(
            effective_source,
            destination,
            text,
            allow_replace=allow_replace,
            continue_editing=continue_editing,
            save_suggestion=initial_destination,
        )

    def _remove_watermark(self) -> None:
        if self._watermark_base_source is not None and self._watermark_base_source.exists():
            clean_source = self._watermark_base_source
            self._watermark_config = None
            self._watermark_base_source = None
            self._adopt_tool_result(
                clean_source,
                save_suggestion=self._suggest_tool_destination("limpo"),
                title="Marca d'água removida",
                message="A marca d'água foi removida do documento.",
                status="Marca d'água removida. Continue editando ou salve quando quiser.",
            )
        else:
            self._watermark_config = None
            self._watermark_base_source = None
            self._set_status("Marca d'água removida.")

    @Slot()
    def show_page_numbering_dialog(self) -> None:
        source_path = self.session.source_path
        if not self.session.is_active or source_path is None or self._is_busy:
            return

        initial_destination = self._suggest_tool_destination("numerado")
        dialog = PageNumberingDialog(
            self,
            source_name=self.session.display_name,
            page_count=self.session.page_count,
            initial_destination=initial_destination,
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        target = self._resolve_tool_output(dialog)
        if target is None:
            return
        destination, allow_replace, continue_editing = target

        effective_source = self._active_preview_path or source_path
        self._begin_page_numbering(
            effective_source,
            destination,
            start_number=dialog.start_number,
            position=dialog.position,
            number_format=dialog.number_format,
            page_numbers=dialog.page_numbers,
            font_size=dialog.font_size,
            color=dialog.color,
            opacity=dialog.opacity,
            allow_replace=allow_replace,
            continue_editing=continue_editing,
            save_suggestion=initial_destination,
        )

    @Slot()
    def show_header_footer_dialog(self) -> None:
        source_path = self.session.source_path
        if not self.session.is_active or source_path is None or self._is_busy:
            return

        initial_destination = self._suggest_tool_destination("cabecalho_rodape")
        dialog = HeaderFooterDialog(
            self,
            source_name=self.session.display_name,
            page_count=self.session.page_count,
            initial_destination=initial_destination,
            config=self._header_footer_config,
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        if dialog.remove_requested:
            self._remove_header_footer()
            return

        target = self._resolve_tool_output(dialog)
        if target is None:
            return
        destination, allow_replace, continue_editing = target

        if self._header_footer_base_source is not None and self._header_footer_base_source.exists():
            effective_source = self._header_footer_base_source
        else:
            effective_source = self._active_preview_path or source_path
            if continue_editing:
                self._header_footer_base_source = effective_source

        self._pending_header_footer_config = dialog.get_config()
        self._begin_header_footer(
            effective_source,
            destination,
            header_text=dialog.header_text,
            footer_text=dialog.footer_text,
            header_alignment=dialog.header_alignment,
            footer_alignment=dialog.footer_alignment,
            page_numbers=dialog.page_numbers,
            font_name=dialog.font_name,
            font_size=dialog.font_size,
            color=dialog.color,
            allow_replace=allow_replace,
            continue_editing=continue_editing,
            save_suggestion=initial_destination,
        )

    def _remove_header_footer(self) -> None:
        if self._header_footer_base_source is not None and self._header_footer_base_source.exists():
            clean_source = self._header_footer_base_source
            self._header_footer_config = None
            self._header_footer_base_source = None
            self._adopt_tool_result(
                clean_source,
                save_suggestion=self._suggest_tool_destination("limpo"),
                title="Cabeçalho e rodapé removidos",
                message="O cabeçalho e o rodapé foram removidos do documento.",
                status="Cabeçalho e rodapé removidos. Continue editando ou salve quando quiser.",
            )
        else:
            self._header_footer_config = None
            self._header_footer_base_source = None
            self._set_status("Cabeçalho e rodapé removidos.")

    @Slot()
    def show_properties_dialog(self) -> None:
        source_path = self.session.source_path
        metadata = self._active_metadata
        if not self.session.is_active or source_path is None or metadata is None or self._is_busy:
            return

        effective_source = self._active_preview_path or source_path
        try:
            file_size = effective_source.stat().st_size
        except OSError:
            file_size = metadata.file_size
        dialog = PropertiesDialog(
            self,
            source_name=self.session.display_name,
            page_count=self.session.page_count,
            file_size=file_size,
            pdf_version=metadata.pdf_version,
            creator=metadata.creator or "",
            producer=metadata.producer or "",
            title=metadata.title or "",
            author=metadata.author or "",
            subject=metadata.subject or "",
            keywords=metadata.keywords or "",
            initial_destination=self._suggest_tool_destination("metadados"),
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        save_suggestion = self._suggest_tool_destination("metadados")
        target = self._resolve_tool_output(dialog)
        if target is None:
            return
        destination, allow_replace, continue_editing = target
        self._begin_metadata_update(
            effective_source,
            destination,
            expected_page_count=self.session.page_count,
            title=dialog.title,
            author=dialog.author,
            subject=dialog.subject,
            keywords=dialog.keywords,
            allow_replace=allow_replace,
            continue_editing=continue_editing,
            save_suggestion=save_suggestion,
        )

    @Slot()
    def show_compress_pdf_dialog(self) -> None:
        source_path = self.session.source_path
        if not self.session.is_active or source_path is None or self._is_busy:
            return

        initial_destination = self._suggest_tool_destination("compactado")
        dialog = CompressPdfDialog(
            self,
            source_name=self.session.display_name,
            initial_destination=initial_destination,
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        target = self._resolve_tool_output(dialog)
        if target is None:
            return
        destination, allow_replace, continue_editing = target

        effective_source = self._active_preview_path or source_path
        self._begin_compress_pdf(
            effective_source,
            destination,
            compression_level=dialog.compression_level,
            allow_replace=allow_replace,
            continue_editing=continue_editing,
            save_suggestion=initial_destination,
        )

    @Slot()
    def add_text_box(self) -> None:
        if not self.session.is_active or self.session.source_path is None or self._is_busy:
            return
        self._disable_freehand_mode()
        self._commit_active_text_box_editor()

        current_page = self._target_annotation_page()
        self._focus_annotation_page(current_page)
        text = "Texto"
        x, y, width, height = self.text_box_position_combo.currentData()
        source_page = self.session.page_order[current_page]
        existing_boxes = [box for box in self.session.text_boxes if box.source_page == source_page]
        offset = min(0.24, len(existing_boxes) * 0.035)
        x = min(0.98 - width, x + offset)
        y = min(0.98 - height, y + offset)

        def add_box() -> bool:
            before_count = len(self.session.text_boxes)
            changed = self.session.add_text_box(
                logical_page=current_page,
                text=text,
                x=x,
                y=y,
                width=width,
                height=height,
                font_size=self.text_box_font_spin.value(),
                color=self._current_text_box_color(),
                alignment=str(self.text_box_alignment_combo.currentData()),
            )
            if changed and len(self.session.text_boxes) > before_count:
                self._active_text_box_id = self.session.text_boxes[-1].element_id
            return changed

        self._apply_text_box_edit(
            add_box,
            progress_message="Adicionando a caixa de texto...",
            success_message="Caixa de texto adicionada.",
        )

    def _target_annotation_page(self) -> int:
        current_row = self.editor_view.thumbnails.currentRow()
        if 0 <= current_row < self.session.page_count:
            return current_row
        selected_pages = self.editor_view.thumbnails.selected_page_indices()
        if len(selected_pages) == 1:
            return selected_pages[0]
        selected_session_pages = sorted(self.session.selected_pages)
        if len(selected_session_pages) == 1:
            return selected_session_pages[0]
        if 0 <= self._annotation_target_page < self.session.page_count:
            return self._annotation_target_page
        current_page = self.editor_view.pdf_view.pageNavigator().currentPage()
        if 0 <= current_page < self.session.page_count:
            return current_page
        return 0

    def _focus_annotation_page(self, page: int) -> None:
        self._annotation_target_page = page
        self.editor_view.thumbnails.set_selected_pages({page}, current_page=page)
        self.session.select_page(page)
        navigator = self.editor_view.pdf_view.pageNavigator()
        if navigator.currentPage() == page:
            return
        self.go_to_page(page)

    @Slot()
    def add_visual_image(self) -> None:
        self._add_visual_image(kind="image")

    @Slot()
    def add_visual_signature(self) -> None:
        self._add_visual_image(kind="signature")

    def _add_visual_image(self, *, kind: str) -> None:
        if not self.session.is_active or self.session.source_path is None or self._is_busy:
            return
        self._disable_freehand_mode()
        selected, _ = QFileDialog.getOpenFileName(
            self,
            "Escolher imagem",
            str(self._initial_open_directory()),
            "Imagens (*.png *.jpg *.jpeg)",
        )
        if not selected:
            return
        image_path = Path(selected)
        try:
            image_width, image_height = self.conversion_service.inspect_editor_image(image_path)
        except PdfOperationError as error:
            self._record_error(error)
            self._set_status("Não foi possível inserir a imagem.")
            ErrorPresenter.show(self, error)
            return
        current_page = self._target_annotation_page()
        self._focus_annotation_page(current_page)
        page_size = self._document.pagePointSize(current_page)
        page_width = max(1.0, page_size.width())
        page_height = max(1.0, page_size.height())
        aspect_ratio = image_width / image_height
        width = 0.3
        height = width * page_width / (aspect_ratio * page_height)
        maximum_height = 0.18 if kind == "signature" else 0.4
        if height > maximum_height:
            height = maximum_height
            width = height * aspect_ratio * page_height / page_width
        width = min(width, 0.8)
        height = min(height, 0.8)

        def add_image() -> bool:
            before_count = len(self.session.images)
            changed = self.session.add_image_element(
                logical_page=current_page,
                path=image_path,
                x=max(0.05, (1.0 - width) / 2),
                y=0.25,
                width=width,
                height=height,
                kind=kind,
                aspect_ratio=aspect_ratio,
            )
            if changed and len(self.session.images) > before_count:
                self._active_text_box_id = self.session.images[-1].element_id
            return changed

        self._apply_text_box_edit(
            add_image,
            progress_message="Inserindo imagem...",
            success_message=(
                "Assinatura visual adicionada. Ela não é uma assinatura digital."
                if kind == "signature"
                else "Imagem adicionada."
            ),
        )

    def add_visual_shape(self, kind: str) -> None:
        if not self.session.is_active or self.session.source_path is None or self._is_busy:
            return
        self._disable_freehand_mode()
        current_page = self._target_annotation_page()
        self._focus_annotation_page(current_page)
        selected_color = self._current_annotation_color()
        selected_stroke_width = self._current_annotation_stroke_width()
        selected_fill = self._current_shape_fill_enabled() and self._shape_kind_can_fill(kind)
        defaults = {
            "rectangle": (0.25, 0.28, 0.32, 0.18),
            "ellipse": (0.28, 0.28, 0.24, 0.18),
            "triangle": (0.28, 0.26, 0.28, 0.2),
            "diamond": (0.3, 0.27, 0.24, 0.2),
            "line": (0.25, 0.4, 0.32, 0.08),
            "arrow": (0.25, 0.4, 0.32, 0.1),
            "highlight": (0.22, 0.34, 0.42, 0.08),
        }
        x, y, width, height = defaults[kind]

        def add_shape() -> bool:
            before_count = len(self.session.shapes)
            changed = self.session.add_shape_element(
                logical_page=current_page,
                kind=kind,
                x=x,
                y=y,
                width=width,
                height=height,
                color=selected_color,
                stroke_width=selected_stroke_width,
                filled=selected_fill,
            )
            if changed and len(self.session.shapes) > before_count:
                self._active_text_box_id = self.session.shapes[-1].element_id
            return changed

        labels = {
            "rectangle": "Retângulo",
            "ellipse": "Elipse",
            "triangle": "Triângulo",
            "diamond": "Losango",
            "line": "Linha",
            "arrow": "Seta",
            "highlight": "Destaque",
        }
        self._apply_text_box_edit(
            add_shape,
            progress_message=f"Adicionando {labels[kind].lower()}...",
            success_message=f"{labels[kind]} adicionado.",
        )

    @Slot()
    def toggle_freehand_mode(self) -> None:
        enabled = self.freehand_action.isChecked()
        self._update_text_box_overlay()
        self.update_annotation_style()
        self.editor_view.text_box_overlay.set_freehand_mode(enabled)
        self._set_status(
            "Desenho livre ativo: arraste sobre a página."
            if enabled
            else "Desenho livre desativado."
        )

    def _disable_freehand_mode(self) -> None:
        if self.freehand_action.isChecked():
            self.freehand_action.setChecked(False)
        self.editor_view.text_box_overlay.set_freehand_mode(False)

    @Slot(int)
    def _on_text_box_color_changed(self, index: int) -> None:
        if self.text_box_color_combo.itemData(index) == "__custom__":
            self.choose_custom_text_box_color(index)
            return
        self.update_active_text_box()

    @Slot(int)
    def choose_custom_text_box_color(self, index: int) -> None:
        if self.text_box_color_combo.itemData(index) != "__custom__":
            return
        initial = QColor(self._custom_text_box_color)
        selected = QColorDialog.getColor(
            initial,
            self,
            "Escolher cor do texto",
            QColorDialog.ColorDialogOption.ShowAlphaChannel,
        )
        if not selected.isValid():
            return
        self._custom_text_box_color = selected.name(QColor.NameFormat.HexRgb).upper()
        self.text_box_color_combo.setItemText(
            index,
            f"Personalizada {self._custom_text_box_color}",
        )
        self.update_active_text_box()

    def _current_text_box_color(self) -> str:
        color = str(self.text_box_color_combo.currentData())
        if color == "__custom__":
            return self._custom_text_box_color
        return color

    @Slot()
    def update_annotation_style(self) -> None:
        color = self._current_annotation_color()
        stroke_width = self._current_annotation_stroke_width()
        fill_enabled = self._current_shape_fill_enabled()
        self._sync_fill_shape_action_icon(color)
        self.editor_view.text_box_overlay.set_freehand_style(
            color=color,
            stroke_width=stroke_width,
        )
        active = self._active_visual_element()
        if (
            not isinstance(active, (ShapeElement, FreehandElement))
            or self._is_busy
            or not self.session.is_active
        ):
            return
        self._apply_text_box_edit(
            lambda: self.session.update_annotation_element(
                active.element_id,
                color=color,
                stroke_width=stroke_width,
                filled=(
                    fill_enabled
                    if isinstance(active, ShapeElement) and self._shape_kind_can_fill(active.kind)
                    else None
                ),
            ),
            progress_message="Atualizando marcacao...",
            success_message="Estilo da marcacao atualizado.",
        )

    @Slot(int)
    def choose_custom_annotation_color(self, index: int) -> None:
        if self.annotation_color_combo.itemData(index) != "__custom__":
            return
        initial = QColor(self._custom_annotation_color)
        selected = QColorDialog.getColor(
            initial,
            self,
            "Escolher cor do desenho",
            QColorDialog.ColorDialogOption.ShowAlphaChannel,
        )
        if not selected.isValid():
            return
        self._custom_annotation_color = selected.name(QColor.NameFormat.HexRgb).upper()
        self.annotation_color_combo.setItemText(
            index,
            f"Personalizada {self._custom_annotation_color}",
        )
        self.update_annotation_style()

    def _current_annotation_color(self) -> str:
        color = str(self.annotation_color_combo.currentData())
        if color == "__custom__":
            return self._custom_annotation_color
        return color

    def _current_annotation_stroke_width(self) -> float:
        return float(self.annotation_stroke_spin.value())

    def _current_shape_fill_enabled(self) -> bool:
        return self.fill_shape_action.isChecked()

    def _sync_fill_shape_action_icon(self, color: str | None = None) -> None:
        selected_color = color or self._current_annotation_color()
        self.fill_shape_action.setIcon(action_icon("shape-fill", color=selected_color))

    @staticmethod
    def _shape_kind_can_fill(kind: str) -> bool:
        return kind in {"rectangle", "ellipse", "triangle", "diamond"}

    @Slot(object)
    def add_freehand_element(self, points: object) -> None:
        if not self.session.is_active or self.session.source_path is None or self._is_busy:
            return
        current_page = self._target_annotation_page()
        self._focus_annotation_page(current_page)
        normalized_points = tuple(points)  # type: ignore[arg-type]
        selected_color = self._current_annotation_color()
        selected_stroke_width = self._current_annotation_stroke_width()

        def add_freehand() -> bool:
            before_count = len(self.session.freehand)
            changed = self.session.add_freehand_element(
                logical_page=current_page,
                points=normalized_points,
                color=selected_color,
                stroke_width=selected_stroke_width,
            )
            if changed and len(self.session.freehand) > before_count:
                self._active_text_box_id = self.session.freehand[-1].element_id
            return changed

        self._apply_text_box_edit(
            add_freehand,
            progress_message="Adicionando desenho livre...",
            success_message="Desenho livre adicionado.",
        )

    @Slot(str)
    def select_visual_element(self, element_id: str) -> None:
        self._commit_active_text_box_editor()
        self._active_text_box_id = element_id
        self._update_text_box_controls()

    @Slot()
    def deselect_visual_element(self) -> None:
        if self._active_text_box_id is None:
            return
        self._commit_active_text_box_editor()
        self._active_text_box_id = None
        self._update_text_box_controls()

    @Slot(str, float, float, float, float)
    def move_visual_element(
        self,
        element_id: str,
        x: float,
        y: float,
        width: float,
        height: float,
    ) -> None:
        if not self.session.is_active or self._is_busy:
            return
        self._active_text_box_id = element_id
        self._apply_text_box_edit(
            lambda: self.session.update_visual_element(
                element_id,
                x=x,
                y=y,
                width=width,
                height=height,
            ),
            progress_message="Atualizando elemento visual...",
            success_message="Elemento visual atualizado.",
        )

    @Slot()
    def delete_active_visual_element(self) -> None:
        if self._active_text_box_id is not None:
            self.delete_visual_element(self._active_text_box_id)

    @Slot(str)
    def delete_visual_element(self, element_id: str) -> None:
        if not self.session.is_active or self._is_busy:
            return
        self._apply_text_box_edit(
            lambda: self.session.remove_visual_element(element_id),
            progress_message="Excluindo elemento visual...",
            success_message="Elemento visual excluído.",
        )
        if self._active_text_box_id == element_id:
            self._active_text_box_id = None
            self._update_text_box_overlay()

    @Slot()
    def copy_active_visual_element(self) -> None:
        if self._active_text_box_id is None or self._is_busy:
            return
        if self.session.copy_visual_element(self._active_text_box_id):
            self._set_status("Elemento copiado para a memória.")
            self._update_action_state()

    @Slot()
    def paste_visual_element(self) -> None:
        if not self.session.is_active or self._is_busy:
            return
        current_page = self.editor_view.pdf_view.pageNavigator().currentPage()

        def paste() -> bool:
            changed = self.session.paste_visual_element(logical_page=current_page)
            if changed:
                self._active_text_box_id = self.session.visual_order[-1]
            return changed

        self._apply_text_box_edit(
            paste,
            progress_message="Colando elemento...",
            success_message="Elemento colado.",
        )

    @Slot()
    def duplicate_active_visual_element(self) -> None:
        element_id = self._active_text_box_id
        if element_id is None or self._is_busy:
            return

        def duplicate() -> bool:
            changed = self.session.duplicate_visual_element(element_id)
            if changed:
                self._active_text_box_id = self.session.visual_order[-1]
            return changed

        self._apply_text_box_edit(
            duplicate,
            progress_message="Duplicando elemento...",
            success_message="Elemento duplicado.",
        )

    def move_active_visual_layer(self, direction: str) -> None:
        element_id = self._active_text_box_id
        if element_id is None or self._is_busy:
            return
        labels = {
            "front": "Elemento trazido para a frente.",
            "back": "Elemento enviado para o fundo.",
            "forward": "Elemento avançado uma camada.",
            "backward": "Elemento recuado uma camada.",
        }
        self._apply_text_box_edit(
            lambda: self.session.move_visual_layer(element_id, direction),
            progress_message="Atualizando camada...",
            success_message=labels[direction],
        )

    @Slot()
    def update_active_text_box(self) -> None:
        element_id = self._active_text_box_id
        if element_id is None or self._is_busy or not self.session.is_active:
            return
        x, y, width, height = self.text_box_position_combo.currentData()
        self._apply_text_box_edit(
            lambda: self.session.update_text_box(
                element_id,
                x=x,
                y=y,
                width=width,
                height=height,
                font_size=self.text_box_font_spin.value(),
                color=self._current_text_box_color(),
                alignment=str(self.text_box_alignment_combo.currentData()),
            ),
            progress_message="Atualizando a caixa de texto...",
            success_message="Caixa de texto atualizada.",
        )

    @Slot(str)
    def update_active_text_box_text(self, text: str) -> None:
        element_id = self._active_text_box_id
        if element_id is None or self._is_busy or not self.session.is_active:
            return
        geometry = self.editor_view.text_box_overlay.current_box()
        x, y, width, height = geometry if geometry is not None else (None, None, None, None)
        self._apply_text_box_edit(
            lambda: self.session.update_text_box(
                element_id,
                text=text.strip() or "Texto",
                x=x,
                y=y,
                width=width,
                height=height,
            ),
            progress_message="Atualizando o texto da caixa...",
            success_message="Texto da caixa atualizado.",
        )

    @Slot(float, float, float, float)
    def move_active_text_box(self, x: float, y: float, width: float, height: float) -> None:
        element_id = self._active_text_box_id
        if element_id is None or self._is_busy or not self.session.is_active:
            return
        self._apply_text_box_edit(
            lambda: self.session.update_text_box(
                element_id,
                x=x,
                y=y,
                width=width,
                height=height,
            ),
            progress_message="Movendo a caixa de texto...",
            success_message="Caixa de texto movida.",
        )

    def _begin_merge(
        self,
        sources: tuple[Path, ...],
        destination: Path,
        *,
        allow_replace: bool,
        insert_separator_pages: bool = False,
    ) -> None:
        if self._is_busy or len(sources) < 2:
            return

        self._merging = True
        self._set_status("Preparando a junção dos documentos...")
        self._update_action_state()
        worker = ProgressFunctionWorker(
            self.export_service.merge_pdfs,
            sources,
            destination,
            allow_replace=allow_replace,
            insert_separator_pages=insert_separator_pages,
        )
        worker.signals.succeeded.connect(self._on_merge_succeeded)
        worker.signals.failed.connect(self._on_merge_failed)
        self._show_progress(
            worker,
            title="Juntando PDFs",
            label="Validando os documentos selecionados...",
        )
        self._start_worker(worker)

    def _begin_split(
        self,
        source: Path,
        destination_directory: Path,
        groups: tuple[tuple[int, ...], ...],
        *,
        output_stem: str,
        output_prefix: str = "",
        output_suffix: str = "",
    ) -> None:
        if self._is_busy or not groups:
            return

        self._splitting = True
        self._set_status("Preparando a separação do documento...")
        self._update_action_state()
        worker = ProgressFunctionWorker(
            self.export_service.split_pdf,
            source,
            destination_directory,
            groups,
            output_stem=output_stem,
            output_prefix=output_prefix,
            output_suffix=output_suffix,
        )
        worker.signals.succeeded.connect(self._on_split_succeeded)
        worker.signals.failed.connect(self._on_split_failed)
        self._show_progress(
            worker,
            title="Separando PDF",
            label="Preparando os arquivos de saída...",
        )
        self._start_worker(worker)

    def _begin_images_to_pdf(
        self,
        sources: tuple[Path, ...],
        destination: Path,
        *,
        rotations: tuple[int, ...],
        allow_replace: bool,
    ) -> None:
        if self._is_busy or not sources:
            return

        self._converting_images = True
        self._set_status("Convertendo imagens em PDF...")
        self._update_action_state()
        worker = ProgressFunctionWorker(
            self.conversion_service.images_to_pdf,
            sources,
            destination,
            rotations=rotations,
            allow_replace=allow_replace,
        )
        worker.signals.succeeded.connect(self._on_images_to_pdf_succeeded)
        worker.signals.failed.connect(self._on_images_to_pdf_failed)
        self._show_progress(
            worker,
            title="Imagens para PDF",
            label="Preparando a conversão...",
        )
        self._start_worker(worker)

    def _begin_pdf_to_images(
        self,
        source: Path,
        destination_directory: Path,
        *,
        page_numbers: tuple[int, ...],
        rotations: tuple[int, ...],
        image_format: str,
        output_prefix: str = "",
        output_suffix: str = "",
    ) -> None:
        if self._is_busy:
            return

        self._converting_pdf_images = True
        self._set_status("Exportando páginas como imagens...")
        self._update_action_state()
        worker = ProgressFunctionWorker(
            self.conversion_service.pdf_to_images,
            source,
            destination_directory,
            image_format=image_format,
            page_numbers=page_numbers,
            rotations=rotations,
            output_prefix=output_prefix,
            output_suffix=output_suffix,
        )
        worker.signals.succeeded.connect(self._on_pdf_to_images_succeeded)
        worker.signals.failed.connect(self._on_pdf_to_images_failed)
        self._show_progress(
            worker,
            title="PDF para imagens",
            label="Preparando a exportação...",
        )
        self._start_worker(worker)

    def _begin_text_watermark(
        self,
        source: Path,
        destination: Path,
        text: str,
        *,
        allow_replace: bool,
        continue_editing: bool = False,
        save_suggestion: Path | None = None,
    ) -> None:
        if self._is_busy:
            return

        self._watermarking = True
        self._set_status("Aplicando marca d'agua...")
        self._update_action_state()
        worker = ProgressFunctionWorker(
            self.export_service.add_text_watermark,
            source,
            destination,
            text,
            allow_replace=allow_replace,
        )
        worker.signals.succeeded.connect(
            lambda result, keep_editing=continue_editing, suggestion=save_suggestion: (
                self._on_text_watermark_succeeded(
                    result,
                    continue_editing=keep_editing,
                    save_suggestion=suggestion,
                )
            )
        )
        worker.signals.failed.connect(self._on_text_watermark_failed)
        self._show_progress(
            worker,
            title="Marca d'agua",
            label="Preparando a marca d'agua...",
        )
        self._start_worker(worker)

    def _begin_page_numbering(
        self,
        source: Path,
        destination: Path,
        *,
        start_number: int,
        position: str,
        number_format: str,
        page_numbers: tuple[int, ...],
        font_size: int,
        color: str,
        opacity: float,
        allow_replace: bool,
        continue_editing: bool = False,
        save_suggestion: Path | None = None,
    ) -> None:
        if self._is_busy:
            return

        self._numbering_pages = True
        self._set_status("Aplicando numeracao de paginas...")
        self._update_action_state()
        worker = ProgressFunctionWorker(
            self.export_service.add_page_numbers,
            source,
            destination,
            start_number=start_number,
            position=position,
            number_format=number_format,
            page_numbers=page_numbers,
            font_size=font_size,
            color=color,
            opacity=opacity,
            allow_replace=allow_replace,
        )
        worker.signals.succeeded.connect(
            lambda result, keep_editing=continue_editing, suggestion=save_suggestion: (
                self._on_page_numbering_succeeded(
                    result,
                    continue_editing=keep_editing,
                    save_suggestion=suggestion,
                )
            )
        )
        worker.signals.failed.connect(self._on_page_numbering_failed)
        self._show_progress(
            worker,
            title="Numeracao de paginas",
            label="Preparando a numeracao...",
        )
        self._start_worker(worker)

    def _begin_header_footer(
        self,
        source: Path,
        destination: Path,
        *,
        header_text: str,
        footer_text: str,
        header_alignment: str,
        footer_alignment: str,
        page_numbers: tuple[int, ...],
        font_name: str,
        font_size: int,
        color: str,
        allow_replace: bool,
        continue_editing: bool = False,
        save_suggestion: Path | None = None,
    ) -> None:
        if self._is_busy:
            return

        self._adding_header_footer = True
        self._set_status("Aplicando cabeçalho e rodapé...")
        self._update_action_state()
        worker = ProgressFunctionWorker(
            self.export_service.add_header_footer,
            source,
            destination,
            header_text=header_text,
            footer_text=footer_text,
            header_alignment=header_alignment,
            footer_alignment=footer_alignment,
            page_numbers=page_numbers,
            font_name=font_name,
            font_size=font_size,
            color=color,
            allow_replace=allow_replace,
        )
        worker.signals.succeeded.connect(
            lambda result, keep_editing=continue_editing, suggestion=save_suggestion: (
                self._on_header_footer_succeeded(
                    result,
                    continue_editing=keep_editing,
                    save_suggestion=suggestion,
                )
            )
        )
        worker.signals.failed.connect(self._on_header_footer_failed)
        self._show_progress(
            worker,
            title="Cabeçalho e rodapé",
            label="Preparando os textos...",
        )
        self._start_worker(worker)

    def _begin_metadata_update(
        self,
        source: Path,
        destination: Path,
        *,
        expected_page_count: int,
        title: str,
        author: str,
        subject: str,
        keywords: str,
        allow_replace: bool,
        continue_editing: bool = False,
        save_suggestion: Path | None = None,
    ) -> None:
        if self._is_busy:
            return
        self._updating_metadata = True
        self._set_status("Aplicando as alterações de metadados...")
        self._update_action_state()
        worker = FunctionWorker(
            self.document_service.update_metadata,
            source,
            destination,
            expected_page_count,
            title=title,
            author=author,
            subject=subject,
            keywords=keywords,
            allow_replace=allow_replace,
        )
        worker.signals.succeeded.connect(
            lambda result, keep_editing=continue_editing, suggestion=save_suggestion: (
                self._on_metadata_update_succeeded(
                    result,
                    continue_editing=keep_editing,
                    save_suggestion=suggestion,
                )
            )
        )
        worker.signals.failed.connect(self._on_metadata_update_failed)
        self._start_worker(worker)

    def _begin_compress_pdf(
        self,
        source: Path,
        destination: Path,
        *,
        compression_level: str,
        allow_replace: bool,
        continue_editing: bool = False,
        save_suggestion: Path | None = None,
    ) -> None:
        if self._is_busy:
            return

        self._compressing_pdf = True
        self._set_status("Compactando PDF...")
        self._update_action_state()
        worker = ProgressFunctionWorker(
            self.export_service.compress_pdf,
            source,
            destination,
            compression_level=compression_level,
            allow_replace=allow_replace,
        )
        worker.signals.succeeded.connect(
            lambda result, keep_editing=continue_editing, suggestion=save_suggestion: (
                self._on_compress_pdf_succeeded(
                    result,
                    continue_editing=keep_editing,
                    save_suggestion=suggestion,
                )
            )
        )
        worker.signals.failed.connect(self._on_compress_pdf_failed)
        self._show_progress(
            worker,
            title="Compactar PDF",
            label="Preparando a compactacao...",
        )
        self._start_worker(worker)

    def _show_progress(
        self,
        worker: ProgressFunctionWorker,
        *,
        title: str,
        label: str,
    ) -> None:
        dialog = QProgressDialog(label, "Cancelar", 0, 0, self)
        dialog.setObjectName("pdfProgressDialog")
        dialog.setAccessibleName(title)
        dialog.setWindowTitle(title)
        dialog.setWindowModality(Qt.WindowModality.WindowModal)
        dialog.setMinimumDuration(0)
        dialog.setAutoClose(False)
        dialog.setAutoReset(False)
        dialog.setMinimumWidth(420)
        progress_bar = dialog.findChild(QProgressBar)
        if progress_bar is not None:
            progress_bar.setAccessibleName("Progresso da operação com PDF")
        dialog.canceled.connect(self._request_progress_cancel)
        worker.signals.progress.connect(self._on_operation_progress)
        self._progress_dialog = dialog
        self._progress_worker = worker
        self._progress_cancelling = False
        dialog.show()

    @Slot()
    def _request_progress_cancel(self) -> None:
        worker = self._progress_worker
        if worker is None:
            return
        worker.cancel()
        self._progress_cancelling = True
        self._set_status("Cancelamento solicitado; removendo arquivos temporários...")
        dialog = self._progress_dialog
        if dialog is not None:
            dialog.setWindowTitle("Cancelando operação")
            dialog.setLabelText("Cancelando com segurança e removendo temporários...")
            dialog.setCancelButton(None)
            dialog.setRange(0, 0)
            dialog.show()

    @Slot(int, int)
    def _on_operation_progress(self, completed: int, total: int) -> None:
        dialog = self._progress_dialog
        if dialog is None or total < 1 or self._progress_cancelling:
            return
        dialog.setRange(0, total)
        dialog.setValue(max(0, min(completed, total)))
        if completed >= total - 1:
            dialog.setLabelText("Concluindo e publicando os arquivos validados...")
            dialog.setCancelButton(None)
        else:
            page_total = max(1, total - 2)
            dialog.setLabelText(
                f"Processando páginas... {min(completed, page_total)} de {page_total}"
            )

    def _close_progress(self) -> None:
        dialog = self._progress_dialog
        self._progress_dialog = None
        self._progress_worker = None
        self._progress_cancelling = False
        if dialog is None:
            return
        dialog.blockSignals(True)
        dialog.close()
        dialog.deleteLater()

    @Slot()
    def previous_page(self) -> None:
        navigator = self.editor_view.pdf_view.pageNavigator()
        self.go_to_page(navigator.currentPage() - 1)

    @Slot()
    def next_page(self) -> None:
        navigator = self.editor_view.pdf_view.pageNavigator()
        self.go_to_page(navigator.currentPage() + 1)

    @Slot(int)
    def go_to_page(self, page: int) -> None:
        if not self.session.is_active or self.session.page_count == 0:
            return
        page = max(0, min(page, self.session.page_count - 1))
        self._annotation_target_page = page
        navigator = self.editor_view.pdf_view.pageNavigator()
        navigator.jump(page, QPointF(), 0.0)

    @Slot()
    def navigate_back(self) -> None:
        if not self.session.is_active or self._is_busy:
            return
        current = self.editor_view.pdf_view.pageNavigator().currentPage()
        while self._navigation_back:
            target = self._navigation_back.pop()
            if 0 <= target < self.session.page_count and target != current:
                self._navigation_forward.append(current)
                self._last_navigated_page = target
                self.go_to_page(target)
                self._update_action_state()
                return
        self._update_action_state()

    @Slot()
    def navigate_forward(self) -> None:
        if not self.session.is_active or self._is_busy:
            return
        current = self.editor_view.pdf_view.pageNavigator().currentPage()
        while self._navigation_forward:
            target = self._navigation_forward.pop()
            if 0 <= target < self.session.page_count and target != current:
                self._navigation_back.append(current)
                self._last_navigated_page = target
                self.go_to_page(target)
                self._update_action_state()
                return
        self._update_action_state()

    def _reset_navigation_history(self, current_page: int | None = None) -> None:
        self._navigation_back.clear()
        self._navigation_forward.clear()
        self._last_navigated_page = current_page

    @Slot()
    def zoom_in(self) -> None:
        self.set_zoom_factor(self.editor_view.pdf_view.zoomFactor() * ZOOM_STEP)

    @Slot()
    def zoom_out(self) -> None:
        self.set_zoom_factor(self.editor_view.pdf_view.zoomFactor() / ZOOM_STEP)

    @Slot(float)
    def set_zoom_factor(self, factor: float) -> None:
        if not self.session.is_active:
            return
        factor = max(ZOOM_MIN, min(ZOOM_MAX, factor))
        self.editor_view.pdf_view.setZoomMode(QPdfView.ZoomMode.Custom)
        self.editor_view.pdf_view.setZoomFactor(factor)

    @Slot(str)
    def set_zoom_mode(self, mode: str) -> None:
        if mode == "fit-width":
            self.fit_to_width()
        elif mode == "fit-page":
            self.fit_to_page()

    @Slot()
    def fit_to_width(self) -> None:
        if self.session.is_active:
            self.editor_view.pdf_view.setZoomMode(QPdfView.ZoomMode.FitToWidth)

    @Slot()
    def fit_to_page(self) -> None:
        if self.session.is_active:
            self.editor_view.pdf_view.setZoomMode(QPdfView.ZoomMode.FitInView)

    @Slot(bool)
    def set_continuous_mode(self, enabled: bool) -> None:
        mode = QPdfView.PageMode.MultiPage if enabled else QPdfView.PageMode.SinglePage
        self.editor_view.pdf_view.setPageMode(mode)

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:  # noqa: N802 - Qt override
        can_open = not self._is_busy and len(self.pdf_paths_from_mime(event.mimeData())) == 1
        if can_open:
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event: QDropEvent) -> None:  # noqa: N802 - Qt override
        paths = self.pdf_paths_from_mime(event.mimeData())
        if len(paths) == 1 and not self._is_busy:
            event.acceptProposedAction()
            self.open_pdf(paths[0])
        else:
            event.ignore()

    @staticmethod
    def pdf_paths_from_mime(mime_data: Any) -> list[Path]:
        paths: list[Path] = []
        if not mime_data.hasUrls():
            return paths
        for url in mime_data.urls():
            if not url.isLocalFile():
                continue
            path = Path(url.toLocalFile())
            if path.suffix.lower() == ".pdf":
                paths.append(path)
        return paths

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 - Qt override
        if self._is_busy:
            QMessageBox.information(
                self,
                "Operação em andamento",
                "Aguarde a operação atual terminar antes de fechar o aplicativo.",
            )
            event.ignore()
            return
        if self.session.is_dirty and not self._confirm_close_dirty():
            event.ignore()
            return

        self._open_request_id += 1
        self._discard_loading_document()
        self._discard_preview_document()
        self.thumbnail_service.reset()
        active_preview_path = self._active_preview_path
        working_source_path = self._working_source_path
        self._active_preview_path = None
        self._working_source_path = None
        self._working_save_suggestion = None
        self.editor_view.pdf_view.setDocument(None)
        self._document.close()
        self._document.deleteLater()
        if active_preview_path is not None:
            self._remove_private_preview(active_preview_path)
        if working_source_path is not None:
            self._remove_private_preview(working_source_path)
        self._clear_reeditable_effect_state()
        event.accept()

    def _on_inspection_succeeded(self, request_id: int, result: object) -> None:
        if request_id != self._open_request_id:
            return
        if not isinstance(result, PdfMetadata):
            self._finish_open_error(PdfOperationError(PdfErrorCode.UNEXPECTED, operation="open"))
            return

        self._pending_metadata = result
        self._set_status("Carregando o documento...")
        candidate = QPdfDocument(self)
        self._loading_document = candidate
        candidate.statusChanged.connect(
            lambda status, document=candidate: self._on_candidate_status(document, status)
        )
        load_error = candidate.load(str(result.path))
        if not self._qt_error_is_none(load_error):
            self._finish_candidate_error(candidate, load_error)
        elif (
            self._loading_document is candidate and candidate.status() == QPdfDocument.Status.Ready
        ):
            self._activate_candidate(candidate)
        elif (
            self._loading_document is candidate and candidate.status() == QPdfDocument.Status.Error
        ):
            self._finish_candidate_error(candidate, candidate.error())

    def _on_inspection_failed(self, request_id: int, error: object) -> None:
        if request_id != self._open_request_id:
            return
        self._finish_open_error(self._normalize_error(error, operation="open"))

    def _on_candidate_status(self, candidate: QPdfDocument, status: QPdfDocument.Status) -> None:
        if candidate is not self._loading_document:
            return
        if status == QPdfDocument.Status.Ready:
            self._activate_candidate(candidate)
        elif status == QPdfDocument.Status.Error:
            self._finish_candidate_error(candidate, candidate.error())

    def _activate_candidate(self, candidate: QPdfDocument) -> None:
        metadata = self._pending_metadata
        if candidate is not self._loading_document or metadata is None:
            return
        page_count = candidate.pageCount()
        if page_count < 1:
            self._finish_candidate_error(candidate, candidate.error())
            return

        old_document = self._document
        old_preview_path = self._active_preview_path
        old_working_source = self._working_source_path
        pending_tool = self._pending_tool_activation
        activating_tool = pending_tool is not None and paths_refer_to_same_file(
            pending_tool.result_path,
            metadata.path,
        )
        self._active_preview_path = None
        self.thumbnail_service.reset()
        self._document = candidate
        self._loading_document = None
        self._pending_metadata = None
        self.editor_view.pdf_view.setDocument(candidate)
        old_document.close()
        old_document.deleteLater()
        if old_preview_path is not None and not self._is_reeditable_effect_base(old_preview_path):
            self._remove_private_preview(old_preview_path)

        current_page = pending_tool.current_page if activating_tool else 0
        current_page = max(0, min(current_page, page_count - 1))
        self._reset_navigation_history(current_page)
        self.session.open_document(metadata.path, page_count)
        if activating_tool and pending_tool is not None:
            self.session.display_name = pending_tool.display_name
            self.session.save_destination = pending_tool.save_destination
            self.session.mark_dirty()
            self._working_source_path = metadata.path
            self._working_save_suggestion = pending_tool.save_suggestion
        else:
            self._working_source_path = None
            self._working_save_suggestion = None
        self._active_metadata = metadata
        self._active_text_box_id = None
        labels = [
            str(candidate.pageLabel(page)).strip() or str(page + 1) for page in range(page_count)
        ]
        self.editor_view.set_pages(
            labels,
            self.session.page_order,
            selected_pages=self.session.selected_pages,
            current_page=current_page,
        )
        self.thumbnail_service.set_document(candidate)
        self.content_stack.setCurrentWidget(self.editor_view)

        navigator = self.editor_view.pdf_view.pageNavigator()
        navigator.clear()
        navigator.jump(current_page, QPointF(), 0.0)
        self.editor_view.pdf_view.setPageMode(QPdfView.PageMode.MultiPage)
        self.editor_view.pdf_view.setZoomMode(QPdfView.ZoomMode.FitToWidth)
        self.continuous_action.setChecked(True)

        self._opening = False
        self._update_window_title()
        self._set_document_active(True)
        self._on_current_page_changed(current_page)
        self.thumbnail_service.request_pages(self.editor_view.thumbnails.visible_pages())
        show_split_after_open = self._show_split_dialog_after_open and not activating_tool
        self._show_split_dialog_after_open = False
        if activating_tool and pending_tool is not None:
            self._pending_tool_activation = None
            self._set_status(pending_tool.status)
            QTimer.singleShot(
                0,
                lambda title=pending_tool.title, message=pending_tool.message: (
                    self._show_pdf_operation_success(title, message)
                ),
            )
        else:
            self._pending_tool_activation = None
            self._clear_reeditable_effect_state()
            self._set_status("Documento aberto com sucesso.")
        self.editor_view.thumbnails.setFocus(Qt.FocusReason.OtherFocusReason)
        if show_split_after_open:
            QTimer.singleShot(0, self.show_split_dialog)
        if (
            old_working_source is not None
            and (
                self._working_source_path is None
                or not paths_refer_to_same_file(old_working_source, self._working_source_path)
            )
            and not self._is_reeditable_effect_base(old_working_source)
        ):
            self._remove_private_preview(old_working_source)

        if metadata.page_count != page_count:
            self._logger.warning(
                "operation=open code=page_count_mismatch",
            )

    def _finish_candidate_error(self, candidate: QPdfDocument, qt_error: object) -> None:
        if candidate is not self._loading_document:
            return
        file_name = self._pending_metadata.path.name if self._pending_metadata else ""
        error = self._map_qt_error(qt_error, file_name=file_name)
        candidate.close()
        candidate.deleteLater()
        self._loading_document = None
        self._pending_metadata = None
        self._finish_open_error(error)

    def _finish_open_error(self, error: PdfOperationError) -> None:
        pending_tool = self._pending_tool_activation
        self._pending_tool_activation = None
        if pending_tool is not None:
            self._remove_private_preview(pending_tool.result_path)
        self._show_split_dialog_after_open = False
        self._opening = False
        self._pending_metadata = None
        self._set_status("Não foi possível abrir o documento.")
        self._record_error(error)
        ErrorPresenter.show(self, error)
        self._update_action_state()

    def _on_save_succeeded(self, result: object) -> None:
        self._saving = False
        if isinstance(result, Path):
            self.session.mark_saved(result)
            if self._working_source_path is not None:
                self._working_save_suggestion = result
            self._remember_result(result)
            self._set_status(f"Cópia salva: {result.name}")
            self._show_pdf_operation_success(
                "PDF salvo",
                f"PDF salvo com sucesso.\n\nArquivo: {result.name}",
            )
        else:
            self._on_save_failed(PdfOperationError(PdfErrorCode.UNEXPECTED, operation="save"))
            return
        self._update_window_title()
        self._update_action_state()

    def _on_save_failed(self, error: object) -> None:
        self._saving = False
        normalized = self._normalize_error(error, operation="save")
        self._record_error(normalized)
        self._set_status("Não foi possível salvar a cópia.")
        ErrorPresenter.show(self, normalized)
        self._update_action_state()

    def _on_extract_succeeded(self, result: object) -> None:
        self._extracting = False
        if isinstance(result, Path):
            self._remember_result(result)
            self._set_status(f"Páginas extraídas: {result.name}")
            self._show_pdf_operation_success(
                "Extração concluída",
                f"Páginas extraídas com sucesso.\n\nArquivo: {result.name}",
            )
        else:
            self._on_extract_failed(PdfOperationError(PdfErrorCode.UNEXPECTED, operation="extract"))
            return
        self._update_action_state()

    def _on_extract_failed(self, error: object) -> None:
        self._extracting = False
        normalized = self._normalize_error(error, operation="extract")
        self._record_error(normalized)
        self._set_status("Não foi possível extrair as páginas.")
        ErrorPresenter.show(self, normalized)
        self._update_action_state()

    def _on_merge_succeeded(self, result: object) -> None:
        self._merging = False
        self._close_progress()
        if not isinstance(result, Path):
            self._on_merge_failed(PdfOperationError(PdfErrorCode.UNEXPECTED, operation="merge"))
            return
        self._remember_result(result)
        self._set_status(f"PDF unido criado: {result.name}")
        self._show_pdf_operation_success(
            "Junção concluída",
            f"PDF unido criado com sucesso.\n\nArquivo: {result.name}",
        )
        self._update_action_state()

    def _on_merge_failed(self, error: object) -> None:
        self._merging = False
        self._close_progress()
        normalized = self._normalize_error(error, operation="merge")
        if normalized.code == PdfErrorCode.USER_CANCELLED:
            self._set_status("Junção cancelada; nenhum arquivo foi criado.")
        else:
            self._record_error(normalized)
            self._set_status("Não foi possível juntar os PDFs.")
            ErrorPresenter.show(self, normalized)
        self._update_action_state()

    def _on_split_succeeded(self, result: object) -> None:
        self._splitting = False
        self._close_progress()
        if (
            not isinstance(result, tuple)
            or not result
            or not all(isinstance(path, Path) for path in result)
        ):
            self._on_split_failed(PdfOperationError(PdfErrorCode.UNEXPECTED, operation="split"))
            return
        self._remember_result(result[0])
        noun = "arquivo criado" if len(result) == 1 else "arquivos criados"
        self._set_status(f"Separação concluída: {len(result)} {noun}.")
        self._show_pdf_operation_success(
            "Separação concluída",
            f"PDF separado com sucesso.\n\n{len(result)} {noun}.",
        )
        self._update_action_state()

    def _on_split_failed(self, error: object) -> None:
        self._splitting = False
        self._close_progress()
        normalized = self._normalize_error(error, operation="split")
        if normalized.code == PdfErrorCode.USER_CANCELLED:
            self._set_status("Separação cancelada; nenhum arquivo foi criado.")
        else:
            self._record_error(normalized)
            self._set_status("Não foi possível separar o PDF.")
            ErrorPresenter.show(self, normalized)
        self._update_action_state()

    def _on_images_to_pdf_succeeded(self, result: object) -> None:
        self._converting_images = False
        self._close_progress()
        if isinstance(result, Path):
            self._remember_result(result)
            self._set_status(f"PDF convertido: {result.name}")
            self._show_pdf_operation_success(
                "Conversão concluída",
                f"PDF criado com sucesso.\n\nArquivo: {result.name}",
            )
        else:
            self._set_status("Conversão concluída.")
            self._show_pdf_operation_success(
                "Conversão concluída",
                "Conversão concluída com sucesso.",
            )
        self._update_action_state()

    def _on_images_to_pdf_failed(self, error: object) -> None:
        self._converting_images = False
        self._close_progress()
        normalized = self._normalize_error(error, operation="images_to_pdf")
        if normalized.code == PdfErrorCode.USER_CANCELLED:
            self._set_status("Conversão cancelada.")
            return
        self._record_error(normalized)
        self._set_status("Não foi possível converter as imagens.")
        ErrorPresenter.show(self, normalized)
        self._update_action_state()

    def _on_pdf_to_images_succeeded(self, result: object) -> None:
        self._converting_pdf_images = False
        self._close_progress()
        if isinstance(result, tuple):
            if result and isinstance(result[0], Path):
                self._remember_result(result[0])
            count = len(result)
            noun = "imagem exportada" if count == 1 else "imagens exportadas"
            self._set_status(f"{count} {noun}.")
            self._show_pdf_operation_success(
                "Exportação concluída",
                f"Exportação concluída com sucesso.\n\n{count} {noun}.",
            )
        else:
            self._set_status("Exportação concluída.")
            self._show_pdf_operation_success(
                "Exportação concluída",
                "Exportação concluída com sucesso.",
            )
        self._update_action_state()

    def _on_pdf_to_images_failed(self, error: object) -> None:
        self._converting_pdf_images = False
        self._close_progress()
        normalized = self._normalize_error(error, operation="pdf_to_images")
        if normalized.code == PdfErrorCode.USER_CANCELLED:
            self._set_status("Exportação cancelada.")
            return
        self._record_error(normalized)
        self._set_status("Não foi possível exportar as páginas como imagens.")
        ErrorPresenter.show(self, normalized)
        self._update_action_state()

    def _on_text_watermark_succeeded(
        self,
        result: object,
        *,
        continue_editing: bool = False,
        save_suggestion: Path | None = None,
    ) -> None:
        self._watermarking = False
        self._close_progress()
        if not isinstance(result, Path):
            self._on_text_watermark_failed(
                PdfOperationError(PdfErrorCode.UNEXPECTED, operation="watermark")
            )
            return
        if self._pending_watermark_config is not None:
            self._watermark_config = self._pending_watermark_config
            self._pending_watermark_config = None
        if continue_editing:
            self._adopt_tool_result(
                result,
                save_suggestion=save_suggestion or self._suggest_tool_destination("marca_dagua"),
                title="Marca d'água aplicada",
                message=(
                    "A marca d'água foi aplicada. Você pode continuar editando "
                    "e salvar o documento quando terminar."
                ),
                status="Marca d'água aplicada. Continue editando ou salve quando quiser.",
            )
            return
        self._remember_result(result)
        self._set_status(f"PDF com marca d'agua criado: {result.name}")
        self._show_pdf_operation_success(
            "Marca d'água concluída",
            f"Marca d'água aplicada com sucesso.\n\nArquivo: {result.name}",
        )
        self._update_action_state()

    def _on_text_watermark_failed(self, error: object) -> None:
        self._watermarking = False
        self._close_progress()
        normalized = self._normalize_error(error, operation="watermark")
        if normalized.code == PdfErrorCode.USER_CANCELLED:
            self._set_status("Marca d'agua cancelada; nenhum arquivo foi criado.")
        else:
            self._record_error(normalized)
            self._set_status("Nao foi possivel aplicar a marca d'agua.")
            ErrorPresenter.show(self, normalized)
        self._update_action_state()

    def _on_page_numbering_succeeded(
        self,
        result: object,
        *,
        continue_editing: bool = False,
        save_suggestion: Path | None = None,
    ) -> None:
        self._numbering_pages = False
        self._close_progress()
        if not isinstance(result, Path):
            self._on_page_numbering_failed(
                PdfOperationError(PdfErrorCode.UNEXPECTED, operation="page_numbers")
            )
            return
        if continue_editing:
            self._adopt_tool_result(
                result,
                save_suggestion=save_suggestion or self._suggest_tool_destination("numerado"),
                title="Numeração aplicada",
                message=(
                    "A numeração foi aplicada. Você pode continuar editando "
                    "e salvar o documento quando terminar."
                ),
                status="Numeração aplicada. Continue editando ou salve quando quiser.",
            )
            return
        self._remember_result(result)
        self._set_status(f"PDF numerado criado: {result.name}")
        self._show_pdf_operation_success(
            "Numeração concluída",
            f"Numeração aplicada com sucesso.\n\nArquivo: {result.name}",
        )
        self._update_action_state()

    def _on_page_numbering_failed(self, error: object) -> None:
        self._numbering_pages = False
        self._close_progress()
        normalized = self._normalize_error(error, operation="page_numbers")
        if normalized.code == PdfErrorCode.USER_CANCELLED:
            self._set_status("Numeracao cancelada; nenhum arquivo foi criado.")
        else:
            self._record_error(normalized)
            self._set_status("Nao foi possivel aplicar a numeracao.")
            ErrorPresenter.show(self, normalized)
        self._update_action_state()

    def _on_header_footer_succeeded(
        self,
        result: object,
        *,
        continue_editing: bool = False,
        save_suggestion: Path | None = None,
    ) -> None:
        self._adding_header_footer = False
        self._close_progress()
        if not isinstance(result, Path):
            self._on_header_footer_failed(
                PdfOperationError(PdfErrorCode.UNEXPECTED, operation="header_footer")
            )
            return
        if self._pending_header_footer_config is not None:
            self._header_footer_config = self._pending_header_footer_config
            self._pending_header_footer_config = None
        if continue_editing:
            self._adopt_tool_result(
                result,
                save_suggestion=save_suggestion
                or self._suggest_tool_destination("cabecalho_rodape"),
                title="Cabeçalho e rodapé aplicados",
                message=(
                    "O cabeçalho e o rodapé foram aplicados. Você pode continuar "
                    "editando e salvar o documento quando terminar."
                ),
                status="Cabeçalho e rodapé aplicados. Continue editando ou salve quando quiser.",
            )
            return
        self._remember_result(result)
        self._set_status(f"PDF com cabeçalho e rodapé criado: {result.name}")
        self._show_pdf_operation_success(
            "Cabeçalho e rodapé concluídos",
            f"Cabeçalho e rodapé aplicados com sucesso.\n\nArquivo: {result.name}",
        )
        self._update_action_state()

    def _on_header_footer_failed(self, error: object) -> None:
        self._adding_header_footer = False
        self._close_progress()
        normalized = self._normalize_error(error, operation="header_footer")
        if normalized.code == PdfErrorCode.USER_CANCELLED:
            self._set_status("Cabeçalho e rodapé cancelados; nenhum arquivo foi criado.")
        else:
            self._record_error(normalized)
            self._set_status("Não foi possível aplicar o cabeçalho e rodapé.")
            ErrorPresenter.show(self, normalized)
        self._update_action_state()

    def _on_metadata_update_succeeded(
        self,
        result: object,
        *,
        continue_editing: bool = False,
        save_suggestion: Path | None = None,
    ) -> None:
        self._updating_metadata = False
        if not isinstance(result, Path):
            self._on_metadata_update_failed(
                PdfOperationError(PdfErrorCode.UNEXPECTED, operation="metadata")
            )
            return
        if continue_editing:
            self._adopt_tool_result(
                result,
                save_suggestion=save_suggestion or self._suggest_tool_destination("metadados"),
                title="Metadados atualizados",
                message=(
                    "Os metadados foram atualizados. Você pode continuar editando "
                    "e salvar o documento quando terminar."
                ),
                status="Metadados atualizados. Continue editando ou salve quando quiser.",
            )
            return
        self._remember_result(result)
        self._set_status(f"PDF com metadados atualizado: {result.name}")
        self._show_pdf_operation_success(
            "Metadados atualizados",
            f"Metadados atualizados com sucesso.\n\nArquivo: {result.name}",
        )
        self._update_action_state()

    def _on_metadata_update_failed(self, error: object) -> None:
        self._updating_metadata = False
        normalized = self._normalize_error(error, operation="metadata")
        if normalized.code == PdfErrorCode.USER_CANCELLED:
            self._set_status("Atualização de metadados cancelada.")
        else:
            self._record_error(normalized)
            self._set_status("Não foi possível atualizar os metadados.")
            ErrorPresenter.show(self, normalized)
        self._update_action_state()

    def _on_compress_pdf_succeeded(
        self,
        result: object,
        *,
        continue_editing: bool = False,
        save_suggestion: Path | None = None,
    ) -> None:
        self._compressing_pdf = False
        self._close_progress()
        if not isinstance(result, CompressionResult):
            self._on_compress_pdf_failed(
                PdfOperationError(PdfErrorCode.UNEXPECTED, operation="compress")
            )
            return
        source_size = self._format_file_size(result.source_size)
        candidate_size = self._format_file_size(result.candidate_size)
        if result.published and result.path is not None:
            if continue_editing:
                percent = self._format_percentage(result.reduction_percent)
                self._adopt_tool_result(
                    result.path,
                    save_suggestion=save_suggestion or self._suggest_tool_destination("compactado"),
                    title="Compactação aplicada",
                    message=(
                        "O PDF foi compactado "
                        f"de {source_size} para {candidate_size} ({percent}% menor). "
                        "Você pode continuar editando e salvar quando terminar."
                    ),
                    status=(
                        f"PDF compactado: {source_size} → {candidate_size}. "
                        "Continue editando ou salve quando quiser."
                    ),
                )
                return
            self._remember_result(result.path)
            percent = self._format_percentage(result.reduction_percent)
            self._set_status(
                f"PDF compactado: {source_size} → {candidate_size} ({percent}% menor)."
            )
            self._show_pdf_operation_success(
                "Compactação concluída",
                "PDF compactado com sucesso.\n\n"
                f"Arquivo: {result.path.name}\n"
                f"Tamanho: {source_size} → {candidate_size} ({percent}% menor).",
            )
        else:
            if continue_editing:
                self._remove_private_preview(result.destination)
            self._set_status(
                f"Sem redução: original {source_size}, resultado estimado {candidate_size}."
            )
            QMessageBox.information(
                self,
                "Arquivo já otimizado",
                "A compactação não reduziria o tamanho do documento. "
                "Nenhum arquivo novo foi criado.",
            )
        self._update_action_state()

    def _show_pdf_operation_success(self, title: str, message: str) -> None:
        application = QApplication.instance()
        if isinstance(application, QApplication) and application.platformName() == "offscreen":
            return
        QMessageBox.information(self, title, message)

    @staticmethod
    def _format_file_size(size: int) -> str:
        value = max(0, int(size))
        if value >= 1024 * 1024:
            return f"{value / (1024 * 1024):.1f} MB".replace(".", ",")
        if value >= 1024:
            return f"{value / 1024:.1f} KB".replace(".", ",")
        return f"{value} bytes"

    @staticmethod
    def _format_percentage(value: float) -> str:
        return f"{max(0.0, value):.1f}".replace(".", ",")

    def _on_compress_pdf_failed(self, error: object) -> None:
        self._compressing_pdf = False
        self._close_progress()
        normalized = self._normalize_error(error, operation="compress")
        if normalized.code == PdfErrorCode.USER_CANCELLED:
            self._set_status("Compactacao cancelada; nenhum arquivo foi criado.")
        else:
            self._record_error(normalized)
            self._set_status("Nao foi possivel compactar o PDF.")
            ErrorPresenter.show(self, normalized)
        self._update_action_state()

    def _on_current_page_changed(self, page: int) -> None:
        if not self.session.is_active or not 0 <= page < self.session.page_count:
            return
        previous = self._last_navigated_page
        if previous is not None and previous != page:
            self._navigation_back.append(previous)
            del self._navigation_back[:-100]
            self._navigation_forward.clear()
        self._last_navigated_page = page

        self._syncing_page = True
        with QSignalBlocker(self.page_selector):
            self.page_selector.setValue(page + 1)
        self._syncing_page = False
        self.editor_view.thumbnails.set_current_page(page)
        self._annotation_target_page = page
        if len(self.session.selected_pages) <= 1:
            self.editor_view.thumbnails.set_selected_pages({page}, current_page=page)
            self.session.select_page(page)
        self.page_status.setText(f"Página {page + 1} de {self.session.page_count}")
        self.thumbnail_service.request_pages(
            range(max(0, page - 1), min(self.session.page_count, page + 2))
        )
        self._update_action_state()
        self._update_text_box_overlay()

    def _on_thumbnail_selection_changed(self, pages: object) -> None:
        if not self.session.is_active or (self._editing and not self._nonblocking_preview):
            return
        try:
            selected_pages = {int(page) for page in pages}  # type: ignore[union-attr]
            self.session.select_pages(selected_pages)
        except (TypeError, ValueError, IndexError):
            return

        if len(selected_pages) == 1:
            self._annotation_target_page = next(iter(selected_pages))
        elif selected_pages:
            self._annotation_target_page = min(selected_pages)

        count = len(selected_pages)
        if count == 1:
            self._set_status("1 página selecionada.")
        else:
            self._set_status(f"{count} páginas selecionadas.")
        self._update_action_state()

    def _on_pages_reordered(self, order: object, selected_ids: object) -> None:
        if not self.session.is_active or self._is_busy:
            self._rebuild_thumbnails()
            return
        try:
            normalized_order = [int(page) for page in order]  # type: ignore[union-attr]
            normalized_selected = {int(page) for page in selected_ids}  # type: ignore[union-attr]
        except (TypeError, ValueError):
            self._rebuild_thumbnails()
            return

        if self.editor_view.thumbnails.page_ids_in_order() != normalized_order:
            with QSignalBlocker(self.editor_view.thumbnails):
                self.editor_view.thumbnails.apply_page_id_order(
                    normalized_order,
                    normalized_selected,
                )

        self._apply_session_edit(
            lambda: self.session.reorder_pages(
                normalized_order,
                selected_source_pages=normalized_selected,
            ),
            progress_message="Reorganizando as páginas...",
            success_message="Ordem das páginas atualizada.",
            nonblocking_preview=True,
            preserve_thumbnails=True,
        )

    def _apply_session_edit(
        self,
        mutation: Callable[[], bool],
        *,
        progress_message: str,
        success_message: str,
        nonblocking_preview: bool = False,
        preserve_thumbnails: bool = False,
    ) -> None:
        if not self.session.is_active or self.session.source_path is None or self._is_busy:
            return
        if self._editing and self._nonblocking_preview:
            self._edit_request_id += 1
            self._discard_preview_document()

        checkpoint = self.session.create_checkpoint()
        try:
            changed = mutation()
        except (RuntimeError, ValueError, IndexError, TypeError) as error:
            self.session.restore_checkpoint(checkpoint)
            self._rebuild_thumbnails()
            normalized = self._normalize_error(error, operation="preview")
            self._record_error(normalized)
            self._set_status("Não foi possível aplicar a alteração.")
            ErrorPresenter.show(self, normalized)
            self._update_action_state()
            return

        if not changed:
            self._rebuild_thumbnails()
            self._update_action_state()
            return

        self._edit_request_id += 1
        request_id = self._edit_request_id
        self._edit_checkpoint = checkpoint
        self._editing = True
        self._nonblocking_preview = nonblocking_preview
        self._preview_preserve_thumbnails = preserve_thumbnails
        self._preview_target_page = min(self.session.selected_pages, default=0)
        self._preview_success_message = success_message
        self._update_window_title()
        self._set_status(
            "Ordem alterada. Atualizando pré-visualização em segundo plano..."
            if nonblocking_preview
            else progress_message
        )
        if not nonblocking_preview:
            self._update_action_state()

        try:
            destination = new_preview_path()
        except OSError as error:
            self._finish_edit_failure(
                request_id,
                self._normalize_error(error, operation="preview"),
            )
            return

        self._pending_preview_path = destination
        worker_type = ProcessFunctionWorker if nonblocking_preview else FunctionWorker
        worker = worker_type(
            self.page_service.write_pages,
            self.session.source_path,
            destination,
            tuple(self.session.page_order),
            dict(self.session.rotations),
            text_boxes=tuple(self.session.text_boxes),
            images=tuple(self.session.images),
            shapes=tuple(self.session.shapes),
            freehand=tuple(self.session.freehand),
            visual_order=tuple(self.session.visual_order),
            operation="preview",
        )
        worker.signals.succeeded.connect(
            lambda result, token=request_id: self._on_preview_written(token, result)
        )
        worker.signals.failed.connect(
            lambda error, token=request_id: self._finish_edit_failure(token, error)
        )
        self._start_worker(worker)

    def _apply_text_box_edit(
        self,
        mutation: Callable[[], bool],
        *,
        progress_message: str,
        success_message: str,
    ) -> None:
        if not self.session.is_active or self.session.source_path is None or self._is_busy:
            return

        checkpoint = self.session.create_checkpoint()
        try:
            changed = mutation()
        except (RuntimeError, ValueError, IndexError, TypeError) as error:
            self.session.restore_checkpoint(checkpoint)
            normalized = self._normalize_error(error, operation="preview")
            self._record_error(normalized)
            self._set_status("Não foi possível aplicar a alteração.")
            ErrorPresenter.show(self, normalized)
            self._update_action_state()
            return

        if not changed:
            return

        self._update_window_title()
        self._set_status(success_message or progress_message)
        self._update_action_state()

    def _history_target_needs_preview(self, target: DocumentState | None) -> bool:
        if target is None:
            return False
        return (
            tuple(self.session.page_order) != target.page_order
            or tuple(sorted(self.session.rotations.items())) != target.rotations
        )

    def _commit_active_text_box_editor(self) -> None:
        element_id = self._active_text_box_id
        if element_id is None or not self.session.is_active:
            return
        if self._active_text_box() is None:
            return
        overlay = self.editor_view.text_box_overlay
        geometry = overlay.current_box()
        if geometry is None:
            return
        x, y, width, height = geometry
        try:
            changed = self.session.update_text_box(
                element_id,
                text=overlay.current_text() or "Texto",
                x=x,
                y=y,
                width=width,
                height=height,
            )
        except (RuntimeError, ValueError, IndexError, TypeError):
            return
        if changed:
            self._update_window_title()

    def _on_preview_written(self, request_id: int, result: object) -> None:
        if request_id != self._edit_request_id or not self._editing:
            if isinstance(result, Path):
                self._remove_private_preview(result)
            return

        expected_path = self._pending_preview_path
        if not isinstance(result, Path) or expected_path is None or result != expected_path:
            self._finish_edit_failure(
                request_id,
                PdfOperationError(PdfErrorCode.UNEXPECTED, operation="preview"),
            )
            return

        candidate = QPdfDocument(self)
        self._preview_document = candidate
        candidate.statusChanged.connect(
            lambda status, document=candidate, token=request_id: self._on_preview_status(
                token, document, status
            )
        )
        load_error = candidate.load(str(result))
        if not self._qt_error_is_none(load_error):
            self._finish_preview_candidate_error(request_id, candidate, load_error)
        elif (
            candidate is self._preview_document and candidate.status() == QPdfDocument.Status.Ready
        ):
            self._activate_preview_candidate(request_id, candidate)
        elif (
            candidate is self._preview_document and candidate.status() == QPdfDocument.Status.Error
        ):
            self._finish_preview_candidate_error(request_id, candidate, candidate.error())

    def _on_preview_status(
        self,
        request_id: int,
        candidate: QPdfDocument,
        status: QPdfDocument.Status,
    ) -> None:
        if request_id != self._edit_request_id or candidate is not self._preview_document:
            return
        if status == QPdfDocument.Status.Ready:
            self._activate_preview_candidate(request_id, candidate)
        elif status == QPdfDocument.Status.Error:
            self._finish_preview_candidate_error(request_id, candidate, candidate.error())

    def _activate_preview_candidate(
        self,
        request_id: int,
        candidate: QPdfDocument,
    ) -> None:
        if (
            request_id != self._edit_request_id
            or candidate is not self._preview_document
            or self._pending_preview_path is None
        ):
            return
        if candidate.pageCount() != self.session.page_count:
            self._finish_preview_candidate_error(
                request_id,
                candidate,
                candidate.error(),
                code=PdfErrorCode.INVALID_PDF,
            )
            return

        view = self.editor_view.pdf_view
        page_mode = view.pageMode()
        zoom_mode = view.zoomMode()
        zoom_factor = view.zoomFactor()
        old_document = self._document
        old_preview_path = self._active_preview_path

        self.thumbnail_service.reset()
        self._document = candidate
        self._preview_document = None
        self._active_preview_path = self._pending_preview_path
        self._pending_preview_path = None
        view.setDocument(candidate)
        old_document.close()
        old_document.deleteLater()
        if old_preview_path is not None:
            self._remove_private_preview(old_preview_path)

        if self._preview_preserve_thumbnails:
            self.editor_view.thumbnails.set_current_page(self._preview_target_page)
        else:
            self._rebuild_thumbnails(current_page=self._preview_target_page)
        self.thumbnail_service.set_document(candidate)
        self._navigation_back = [
            page for page in self._navigation_back if page < self.session.page_count
        ]
        self._navigation_forward = [
            page for page in self._navigation_forward if page < self.session.page_count
        ]
        self._last_navigated_page = self._preview_target_page
        navigator = view.pageNavigator()
        navigator.clear()
        navigator.jump(self._preview_target_page, QPointF(), 0.0)
        view.setPageMode(page_mode)
        view.setZoomMode(zoom_mode)
        if zoom_mode == QPdfView.ZoomMode.Custom:
            view.setZoomFactor(zoom_factor)

        self._editing = False
        self._nonblocking_preview = False
        self._preview_preserve_thumbnails = False
        self._edit_checkpoint = None
        message = self._preview_success_message or "Alteração aplicada."
        self._preview_success_message = ""
        self._update_window_title()
        self._set_document_active(True, current_page=self._preview_target_page)
        self._on_current_page_changed(self._preview_target_page)
        self.thumbnail_service.request_pages(self.editor_view.thumbnails.visible_pages())
        self._set_status(message)

    def _finish_preview_candidate_error(
        self,
        request_id: int,
        candidate: QPdfDocument,
        qt_error: object,
        *,
        code: PdfErrorCode | None = None,
    ) -> None:
        if request_id != self._edit_request_id or candidate is not self._preview_document:
            return
        file_name = self._pending_preview_path.name if self._pending_preview_path else ""
        error = (
            PdfOperationError(code, file_name=file_name, operation="preview")
            if code is not None
            else self._map_qt_error(
                qt_error,
                file_name=file_name,
                operation="preview",
            )
        )
        self._finish_edit_failure(request_id, error)

    def _finish_edit_failure(self, request_id: int, error: object) -> None:
        if request_id != self._edit_request_id or not self._editing:
            return
        normalized = self._normalize_error(error, operation="preview")
        checkpoint = self._edit_checkpoint
        if checkpoint is not None:
            self.session.restore_checkpoint(checkpoint)

        self._discard_preview_document()
        self._editing = False
        self._nonblocking_preview = False
        self._preview_preserve_thumbnails = False
        self._edit_checkpoint = None
        self._preview_success_message = ""
        self._preview_target_page = min(self.session.selected_pages, default=0)
        self._rebuild_thumbnails(current_page=self._preview_target_page)
        self._update_window_title()
        self._record_error(normalized)
        self._set_status("Não foi possível aplicar a alteração.")
        ErrorPresenter.show(self, normalized)
        self._update_action_state()
        self.thumbnail_service.request_pages(self.editor_view.thumbnails.visible_pages())

    def _rebuild_thumbnails(self, *, current_page: int | None = None) -> None:
        if not self.session.is_active:
            self.editor_view.clear_document()
            return
        if current_page is None:
            current_page = self.editor_view.pdf_view.pageNavigator().currentPage()
        current_page = max(0, min(current_page, self.session.page_count - 1))
        labels = [
            str(self._document.pageLabel(page)).strip() or str(page + 1)
            for page in range(self.session.page_count)
        ]
        self.editor_view.set_pages(
            labels,
            list(self.session.page_order),
            selected_pages=set(self.session.selected_pages),
            current_page=current_page,
        )

    def _on_page_selector_changed(self, page_number: int) -> None:
        if not self._syncing_page:
            self.go_to_page(page_number - 1)

    def _on_zoom_factor_changed(self, factor: float) -> None:
        if self.editor_view.pdf_view.zoomMode() == QPdfView.ZoomMode.Custom:
            self.zoom_selector.show_custom_factor(factor)
        self._update_text_box_overlay()

    def _on_zoom_mode_changed(self, mode: QPdfView.ZoomMode) -> None:
        if mode == QPdfView.ZoomMode.FitToWidth:
            self.zoom_selector.show_mode("fit-width")
        elif mode == QPdfView.ZoomMode.FitInView:
            self.zoom_selector.show_mode("fit-page")
        else:
            self.zoom_selector.show_custom_factor(self.editor_view.pdf_view.zoomFactor())
        self._update_text_box_overlay()

    def _refresh_text_box_overlay(self, *_args: object) -> None:
        self._update_text_box_overlay()

    def _set_document_active(self, active: bool, *, current_page: int = 0) -> None:
        self.content_stack.setCurrentWidget(self.editor_view if active else self.home_view)
        self.page_selector.setEnabled(active)
        current_page = max(0, min(current_page, max(0, self.session.page_count - 1)))
        with QSignalBlocker(self.page_selector):
            self.page_selector.setMaximum(max(1, self.session.page_count))
        self.page_selector.setValue(current_page + 1)
        self.zoom_selector.setEnabled(active)
        self.page_status.setText(
            f"Página {current_page + 1} de {self.session.page_count}"
            if active
            else "Nenhum documento aberto"
        )
        self._update_action_state()

    @property
    def _is_busy(self) -> bool:
        return (
            self._opening
            or self._saving
            or (self._editing and not self._nonblocking_preview)
            or self._extracting
            or self._merging
            or self._splitting
            or self._converting_images
            or self._converting_pdf_images
            or self._watermarking
            or self._numbering_pages
            or self._adding_header_footer
            or self._updating_metadata
            or self._compressing_pdf
            or self._printing
        )

    def _update_action_state(self) -> None:
        active = self.session.is_active
        idle = not self._is_busy
        page = self.editor_view.pdf_view.pageNavigator().currentPage() if active else 0
        has_selection = active and bool(self.session.selected_pages)

        self.open_action.setEnabled(idle)
        self.home_view.open_button.setEnabled(idle)
        self.home_view.organize_button.setEnabled(idle)
        self.home_view.merge_button.setEnabled(idle)
        self.home_view.split_button.setEnabled(idle)
        self.home_view.images_to_pdf_button.setEnabled(idle)
        self.home_view.pdf_to_images_button.setEnabled(idle)
        self.merge_pdfs_action.setEnabled(idle)
        self.split_pdf_action.setEnabled(active and idle)
        self.images_to_pdf_action.setEnabled(idle)
        self.pdf_to_images_action.setEnabled(idle)
        self.text_watermark_action.setEnabled(active and idle)
        self.page_numbers_action.setEnabled(active and idle)
        self.header_footer_action.setEnabled(active and idle)
        self.properties_action.setEnabled(active and idle)
        self.temporary_rotation_action.setEnabled(active and idle)
        result = self._last_result_path
        result_directory = self._last_result_directory()
        self.open_result_action.setEnabled(idle and result is not None and result.is_file())
        self.open_result_folder_action.setEnabled(
            idle and result_directory is not None and result_directory.is_dir()
        )
        self.compress_pdf_action.setEnabled(active and idle)
        self.save_action.setEnabled(active and idle)
        self.save_as_action.setEnabled(active and idle)
        self.close_document_action.setEnabled(active and idle)
        self.print_action.setEnabled(active and idle)
        self.add_text_box_action.setEnabled(active and idle)
        self.add_image_action.setEnabled(active and idle)
        self.add_signature_action.setEnabled(active and idle)
        self.add_rectangle_action.setEnabled(active and idle)
        self.add_ellipse_action.setEnabled(active and idle)
        self.add_triangle_action.setEnabled(active and idle)
        self.add_diamond_action.setEnabled(active and idle)
        self.add_line_action.setEnabled(active and idle)
        self.add_arrow_action.setEnabled(active and idle)
        self.add_highlight_action.setEnabled(active and idle)
        self.freehand_action.setEnabled(active and idle)
        if self._forms_button is not None:
            self._forms_button.setEnabled(active and idle)
        self.annotation_color_combo.setEnabled(active and idle)
        self.annotation_stroke_spin.setEnabled(active and idle)
        self.fill_shape_action.setEnabled(active and idle)
        active_visual = self._active_visual_element()
        has_visual = active_visual is not None
        self.copy_visual_action.setEnabled(idle and has_visual)
        self.duplicate_visual_action.setEnabled(idle and has_visual)
        self.paste_visual_action.setEnabled(
            active and idle and self.session.visual_clipboard is not None
        )
        for action in (
            self.bring_front_action,
            self.send_back_action,
            self.bring_forward_action,
            self.send_backward_action,
        ):
            action.setEnabled(idle and has_visual)
        self.undo_action.setEnabled(active and idle and bool(self.session.undo_stack))
        self.redo_action.setEnabled(active and idle and bool(self.session.redo_stack))
        if self._element_more_options_button is not None:
            self._element_more_options_button.setEnabled(active and idle)
        self.previous_page_action.setEnabled(active and idle and page > 0)
        self.next_page_action.setEnabled(
            active and idle and page < max(0, self.session.page_count - 1)
        )
        self.navigation_back_action.setEnabled(active and idle and bool(self._navigation_back))
        self.navigation_forward_action.setEnabled(
            active and idle and bool(self._navigation_forward)
        )
        for action in (
            self.rotate_left_action,
            self.rotate_right_action,
            self.rotate_180_action,
            self.delete_pages_action,
            self.extract_pages_action,
        ):
            action.setEnabled(has_selection and idle)
        self.restore_deleted_pages_action.setEnabled(
            active and idle and self.session.page_count < self.session.source_page_count
        )
        self.select_all_pages_action.setEnabled(active and idle)
        self.select_even_pages_action.setEnabled(active and idle and self.session.page_count >= 2)
        self.select_odd_pages_action.setEnabled(active and idle)
        self.select_page_range_action.setEnabled(active and idle)
        for action in (
            self.zoom_out_action,
            self.zoom_in_action,
            self.fit_width_action,
            self.fit_page_action,
            self.continuous_action,
        ):
            action.setEnabled(active and idle)
        self.page_selector.setEnabled(active and idle)
        self.zoom_selector.setEnabled(active and idle)
        self.editor_view.thumbnails.set_reordering_enabled(
            active and idle and self.session.page_count > 1
        )
        self._update_text_box_controls()

    def _active_text_box(self):
        element_id = self._active_text_box_id
        if element_id is None:
            return None
        for element in self.session.text_boxes:
            if element.element_id == element_id:
                return element
        return None

    def _active_visual_element(self):
        element_id = self._active_text_box_id
        if element_id is None:
            return None
        for collection in (
            self.session.text_boxes,
            self.session.images,
            self.session.shapes,
            self.session.freehand,
        ):
            for element in collection:
                if element.element_id == element_id:
                    return element
        self._active_text_box_id = None
        return None

    def _update_text_box_controls(self) -> None:
        active_box = self._active_text_box()
        active_visual = self._active_visual_element()
        active_annotation = (
            active_visual if isinstance(active_visual, (ShapeElement, FreehandElement)) else None
        )
        enabled = active_box is not None and not self._is_busy
        for widget in (
            self.text_box_font_spin,
            self.text_box_alignment_combo,
            self.text_box_color_combo,
            self.text_box_position_combo,
        ):
            widget.setEnabled(enabled)
        self.delete_visual_action.setEnabled(active_visual is not None and not self._is_busy)
        if active_annotation is not None:
            annotation_blockers = (
                QSignalBlocker(self.annotation_color_combo),
                QSignalBlocker(self.annotation_stroke_spin),
                QSignalBlocker(self.fill_shape_action),
            )
            color_index = self.annotation_color_combo.findData(active_annotation.color)
            if color_index < 0:
                self._custom_annotation_color = active_annotation.color
                color_index = self.annotation_color_combo.findData("__custom__")
                self.annotation_color_combo.setItemText(
                    color_index,
                    f"Personalizada {self._custom_annotation_color}",
                )
            self.annotation_color_combo.setCurrentIndex(color_index)
            self.annotation_stroke_spin.setValue(round(active_annotation.stroke_width))
            if isinstance(active_annotation, ShapeElement) and self._shape_kind_can_fill(
                active_annotation.kind
            ):
                self.fill_shape_action.setChecked(active_annotation.filled)
            self.editor_view.text_box_overlay.set_freehand_style(
                color=active_annotation.color,
                stroke_width=active_annotation.stroke_width,
            )
            self._sync_fill_shape_action_icon(active_annotation.color)
            del annotation_blockers
        if active_box is None:
            self._update_text_box_overlay()
            return
        blockers = (
            QSignalBlocker(self.text_box_font_spin),
            QSignalBlocker(self.text_box_alignment_combo),
            QSignalBlocker(self.text_box_color_combo),
            QSignalBlocker(self.text_box_position_combo),
        )
        self.text_box_font_spin.setValue(active_box.font_size)
        alignment_index = self.text_box_alignment_combo.findData(active_box.alignment)
        if alignment_index >= 0:
            self.text_box_alignment_combo.setCurrentIndex(alignment_index)
        color_index = self.text_box_color_combo.findData(active_box.color)
        if color_index < 0:
            self._custom_text_box_color = active_box.color
            color_index = self.text_box_color_combo.findData("__custom__")
            self.text_box_color_combo.setItemText(
                color_index,
                f"Personalizada {self._custom_text_box_color}",
            )
        self.text_box_color_combo.setCurrentIndex(color_index)
        position_index = self._text_box_position_index(active_box.x, active_box.y)
        self.text_box_position_combo.setCurrentIndex(position_index)
        del blockers
        self._update_text_box_overlay()

    def _update_text_box_overlay(self) -> None:
        overlay = self.editor_view.text_box_overlay
        active_visual = self._active_visual_element()
        if self._is_busy or not self.session.is_active:
            overlay.show_elements(QSizeF(), (), None)
            return
        current_page = self.editor_view.pdf_view.pageNavigator().currentPage()
        if not 0 <= current_page < self.session.page_count:
            overlay.show_elements(QSizeF(), (), None)
            return
        source_page = self.session.page_order[current_page]
        page_elements = tuple(
            element
            for collection in (
                self.session.images,
                self.session.shapes,
                self.session.freehand,
                self.session.text_boxes,
            )
            for element in collection
            if element.source_page == source_page
        )
        order = {element_id: index for index, element_id in enumerate(self.session.visual_order)}
        page_elements = tuple(
            sorted(page_elements, key=lambda item: order.get(item.element_id, -1))
        )
        active_id = (
            active_visual.element_id
            if active_visual is not None and active_visual.source_page == source_page
            else None
        )
        page_size = self._document.pagePointSize(current_page)
        overlay.setGeometry(self.editor_view.pdf_view.viewport().rect())
        overlay.show_elements(
            page_size,
            page_elements,
            active_id,
            page_index=current_page,
        )

    @staticmethod
    def _text_box_position_index(x: float, y: float) -> int:
        if y < 0.28:
            return 0
        if y > 0.58:
            return 2
        return 1

    def _start_worker(
        self,
        worker: FunctionWorker | ProcessFunctionWorker | ProgressFunctionWorker,
    ) -> None:
        self._workers.add(worker)
        worker.signals.finished.connect(lambda current=worker: self._workers.discard(current))
        self._thread_pool.start(worker)

    def _discard_loading_document(self) -> None:
        if self._loading_document is not None:
            self._loading_document.close()
            self._loading_document.deleteLater()
        self._loading_document = None
        self._pending_metadata = None

    def _discard_preview_document(self) -> None:
        if self._preview_document is not None:
            self._preview_document.close()
            self._preview_document.deleteLater()
        self._preview_document = None
        pending_path = self._pending_preview_path
        self._pending_preview_path = None
        if pending_path is not None:
            self._remove_private_preview(pending_path)

    def _reeditable_effect_bases(self) -> tuple[Path, ...]:
        return tuple(
            path
            for path in (self._watermark_base_source, self._header_footer_base_source)
            if path is not None
        )

    def _is_reeditable_effect_base(self, path: Path) -> bool:
        candidate = Path(path)
        return any(
            paths_refer_to_same_file(candidate, base) for base in self._reeditable_effect_bases()
        )

    def _clear_reeditable_effect_state(self) -> None:
        base_sources = self._reeditable_effect_bases()
        self._watermark_config = None
        self._watermark_base_source = None
        self._pending_watermark_config = None
        self._header_footer_config = None
        self._header_footer_base_source = None
        self._pending_header_footer_config = None
        for base_source in base_sources:
            self._remove_private_preview(base_source)

    def _remove_private_preview(
        self,
        path: Path,
        *,
        attempts_remaining: int = 8,
    ) -> None:
        if remove_private_temp_file(path) or attempts_remaining <= 1:
            return
        QTimer.singleShot(
            50,
            lambda candidate=path, attempts=attempts_remaining - 1: self._remove_private_preview(
                candidate,
                attempts_remaining=attempts,
            ),
        )

    def _confirm_replace(self, destination: Path) -> bool:
        answer = self._ask_question(
            "Substituir arquivo?",
            f"Já existe um arquivo chamado {destination.name}. Deseja substituí-lo?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        return answer == QMessageBox.StandardButton.Yes

    def _resolve_tool_output(
        self,
        dialog: object,
    ) -> tuple[Path, bool, bool] | None:
        continue_editing = bool(getattr(dialog, "continue_editing", False))
        if continue_editing:
            try:
                return new_preview_path(), False, True
            except OSError as error:
                normalized = self._normalize_error(error, operation="preview")
                self._record_error(normalized)
                self._set_status("Não foi possível preparar a alteração.")
                ErrorPresenter.show(self, normalized)
                return None

        destination_value = getattr(dialog, "destination", None)
        if destination_value is None:
            return None
        destination = Path(destination_value)
        allow_replace = destination.exists() and self._confirm_replace(destination)
        if destination.exists() and not allow_replace:
            return None
        return destination, allow_replace, False

    def _suggest_tool_destination(self, suffix: str) -> Path:
        source = (
            self.session.save_destination
            or self._working_save_suggestion
            or self.session.source_path
        )
        if source is None:
            return self._initial_open_directory() / f"documento_{suffix}.pdf"
        return source.with_name(f"{source.stem}_{suffix}.pdf")

    def _adopt_tool_result(
        self,
        result_path: Path,
        *,
        save_suggestion: Path,
        title: str,
        message: str,
        status: str,
    ) -> None:
        if not self.session.is_active:
            self._remove_private_preview(result_path)
            return
        current_page = self.editor_view.pdf_view.pageNavigator().currentPage()
        self._pending_tool_activation = PendingToolActivation(
            result_path=result_path,
            display_name=self.session.display_name,
            save_destination=self.session.save_destination,
            save_suggestion=save_suggestion,
            current_page=max(0, current_page),
            title=title,
            message=message,
            status=status,
        )
        self._begin_open_pdf(result_path, confirm_dirty=False)

    def _confirm_close_dirty(self) -> bool:
        answer = self._ask_question(
            "Alterações não salvas",
            "Fechar o documento e descartar as alterações não salvas?",
            QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        return answer == QMessageBox.StandardButton.Discard

    def _ask_question(
        self,
        title: str,
        message: str,
        buttons: QMessageBox.StandardButton,
        default_button: QMessageBox.StandardButton,
    ) -> QMessageBox.StandardButton:
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Question)
        box.setWindowTitle(title)
        box.setText(message)
        box.setStandardButtons(buttons)
        box.setDefaultButton(default_button)
        self._localize_question_buttons(box)
        return QMessageBox.StandardButton(box.exec())

    @staticmethod
    def _localize_question_buttons(box: QMessageBox) -> None:
        labels = {
            QMessageBox.StandardButton.Yes: "Sim",
            QMessageBox.StandardButton.No: "Não",
            QMessageBox.StandardButton.Discard: "Sim",
            QMessageBox.StandardButton.Cancel: "Cancelar",
        }
        for standard_button, label in labels.items():
            button = box.button(standard_button)
            if button is not None:
                button.setText(label)

    def _initial_open_directory(self) -> Path:
        if self._working_save_suggestion is not None:
            return self._working_save_suggestion.parent
        if self.session.source_path is not None:
            return self.session.source_path.parent
        return Path.home() / "Documents"

    def _remember_result(self, path: Path) -> None:
        self._last_result_path = Path(path)
        self._update_action_state()

    def _last_result_directory(self) -> Path | None:
        result = self._last_result_path
        if result is None:
            return None
        return result if result.is_dir() else result.parent

    @Slot()
    def open_last_result(self) -> None:
        result = self._last_result_path
        if result is None:
            self._set_status("Nenhum resultado foi gerado nesta sessão.")
            self._update_action_state()
            return
        if not result.is_file():
            self._set_status("O último resultado não está mais disponível.")
            self._update_action_state()
            return
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(result))):
            self._set_status("Não foi encontrado um aplicativo associado para abrir o resultado.")
            return
        self._set_status(f"Resultado aberto: {result.name}")

    @Slot()
    def open_last_result_folder(self) -> None:
        directory = self._last_result_directory()
        if directory is None:
            self._set_status("Nenhum resultado foi gerado nesta sessão.")
            self._update_action_state()
            return
        if not directory.is_dir():
            self._set_status("A pasta do último resultado não está mais disponível.")
            self._update_action_state()
            return
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(directory))):
            self._set_status("O sistema não conseguiu abrir a pasta do resultado.")
            return
        self._set_status(f"Pasta do resultado aberta: {directory.name}")

    def _set_status(self, message: str) -> None:
        self.status_message.setText(message)

    def _update_window_title(self) -> None:
        if not self.session.is_active:
            self.setWindowTitle(APP_NAME)
            return
        dirty_marker = "* " if self.session.is_dirty else ""
        self.setWindowTitle(f"{dirty_marker}{self.session.display_name} - {APP_NAME}")

    def _record_error(self, error: PdfOperationError) -> None:
        self._logger.warning(
            "operation=%s code=%s",
            error.operation,
            error.code.value,
        )

    @staticmethod
    def _normalize_error(error: object, *, operation: str) -> PdfOperationError:
        if isinstance(error, PdfOperationError):
            return error
        return PdfOperationError(PdfErrorCode.UNEXPECTED, operation=operation)

    @staticmethod
    def _map_qt_error(
        error: object,
        *,
        file_name: str,
        operation: str = "open",
    ) -> PdfOperationError:
        name = getattr(error, "name", str(error).rsplit(".", 1)[-1])
        code_by_name = {
            "FileNotFound": PdfErrorCode.FILE_NOT_FOUND,
            "InvalidFileFormat": PdfErrorCode.INVALID_PDF,
            "IncorrectPassword": PdfErrorCode.PASSWORD_REQUIRED,
            "UnsupportedSecurityScheme": PdfErrorCode.UNSUPPORTED_SECURITY,
        }
        return PdfOperationError(
            code_by_name.get(name, PdfErrorCode.UNEXPECTED),
            file_name=file_name,
            operation=operation,
        )

    @staticmethod
    def _qt_error_is_none(error: object) -> bool:
        name = getattr(error, "name", str(error).rsplit(".", 1)[-1])
        return name in {"None_", "None", "NoError"}

    def _make_action(
        self,
        text: str,
        callback: Any,
        *,
        icon: QIcon | None = None,
        shortcuts: list[QKeySequence] | None = None,
        tooltip: str = "",
        checkable: bool = False,
    ) -> QAction:
        action = QAction(icon or QIcon(), text, self)
        if shortcuts:
            action.setShortcuts(shortcuts)
            action.setShortcutContext(Qt.ShortcutContext.ApplicationShortcut)
        action.setToolTip(tooltip)
        action.setStatusTip(tooltip)
        action.setCheckable(checkable)
        action.triggered.connect(callback)
        self.addAction(action)
        return action

    def _tool_button(self, action: QAction) -> QAbstractButton:
        button = QToolButton(self)
        button.setObjectName("ribbonButton")
        button.setDefaultAction(action)
        button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        button.setIconSize(QSize(23, 23))
        button.setAutoRaise(False)
        return button

    def _separator(self) -> QFrame:
        separator = QFrame(self)
        separator.setFrameShape(QFrame.Shape.VLine)
        separator.setFrameShadow(QFrame.Shadow.Sunken)
        separator.setContentsMargins(5, 0, 5, 0)
        return separator
