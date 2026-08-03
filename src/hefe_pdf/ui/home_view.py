from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QColor, QResizeEvent
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsDropShadowEffect,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpacerItem,
    QVBoxLayout,
    QWidget,
)

from hefe_pdf.resources.icons import action_icon, brand_logo_pixmap


class HomeView(QWidget):
    open_requested = Signal()
    images_to_pdf_requested = Signal()
    pdf_to_images_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("homeView")

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        scroll = QScrollArea(self)
        scroll.setObjectName("homeScroll")
        scroll.setAccessibleName("Conteúdo da tela inicial")
        scroll.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll.viewport().setObjectName("homeViewport")

        canvas = QWidget(scroll)
        canvas.setObjectName("homeCanvas")
        root = QVBoxLayout(canvas)
        root.setContentsMargins(34, 22, 34, 30)
        root.addItem(QSpacerItem(0, 8, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding))

        card = QFrame(self)
        card.setObjectName("homeCard")
        card.setMaximumWidth(1040)
        card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        shadow = QGraphicsDropShadowEffect(card)
        shadow.setBlurRadius(38)
        shadow.setOffset(0, 12)
        shadow.setColor(QColor(15, 35, 58, 38))
        card.setGraphicsEffect(shadow)

        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(0, 0, 0, 0)
        card_layout.setSpacing(0)

        main_section = QWidget(card)
        main_layout = QHBoxLayout(main_section)
        main_layout.setContentsMargins(42, 28, 36, 14)
        main_layout.setSpacing(36)

        hero = QWidget(main_section)
        hero_layout = QVBoxLayout(hero)
        hero_layout.setContentsMargins(0, 0, 0, 0)
        hero_layout.setSpacing(10)

        brand_row = QHBoxLayout()
        brand_row.setSpacing(14)
        logo = QLabel(hero)
        logo.setObjectName("brandLogo")
        logo.setAccessibleName("Logo HAF PDF")
        logo.setFixedSize(314, 138)
        logo.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        logo.setPixmap(brand_logo_pixmap(314, 138))
        brand_row.addWidget(logo)

        brand_copy = QVBoxLayout()
        brand_copy.setSpacing(1)
        subtitle = QLabel("Seus documentos, do seu jeito.", hero)
        subtitle.setObjectName("homeSubtitle")
        brand_copy.addStretch(1)
        brand_copy.addWidget(subtitle)
        brand_copy.addStretch(1)
        brand_row.addLayout(brand_copy, 1)
        hero_layout.addLayout(brand_row)

        badge = QLabel("●  100% LOCAL  •  SEM UPLOAD", hero)
        badge.setObjectName("localBadge")
        badge.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        hero_layout.addWidget(badge)

        heading = QLabel("PDFs organizados com\nclareza e segurança.", hero)
        heading.setObjectName("heroHeading")
        heading.setWordWrap(True)
        heading.setMinimumHeight(68)
        hero_layout.addWidget(heading)

        actions = QGridLayout()
        actions.setHorizontalSpacing(10)
        actions.setVerticalSpacing(10)
        self.open_button = QPushButton("Abrir PDF", hero)
        self.open_button.setObjectName("primaryButton")
        self.open_button.setIcon(action_icon("open", color="#FFFFFF"))
        self.open_button.setIconSize(QSize(20, 20))
        self.open_button.setMinimumWidth(176)
        self.open_button.setToolTip("Escolher um arquivo PDF neste computador (Ctrl+O)")
        self.open_button.setAccessibleDescription("Abre a caixa para escolher um PDF local")
        self.open_button.clicked.connect(self.open_requested)
        actions.addWidget(self.open_button, 0, 0)

        self.organize_button = QPushButton("Organizar páginas", hero)
        self.organize_button.setObjectName("secondaryButton")
        self.organize_button.setIcon(action_icon("pages"))
        self.organize_button.setIconSize(QSize(20, 20))
        self.organize_button.setMinimumWidth(176)
        self.organize_button.setToolTip("Abrir um PDF para reorganizar, girar ou extrair páginas")
        self.organize_button.hide()
        actions.addWidget(self.organize_button, 0, 1)

        self.merge_button = QPushButton("Juntar PDFs", hero)
        self.merge_button.setObjectName("secondaryButton")
        self.merge_button.setIcon(action_icon("merge"))
        self.merge_button.setIconSize(QSize(20, 20))
        self.merge_button.setMinimumWidth(176)
        self.merge_button.setToolTip("Combinar dois ou mais PDFs em um novo arquivo")
        self.merge_button.setAccessibleDescription(
            "Abre a ferramenta para escolher e ordenar PDFs antes da junção"
        )
        self.merge_button.hide()
        actions.addWidget(self.merge_button, 1, 0)

        self.split_button = QPushButton("Separar PDF", hero)
        self.split_button.setObjectName("secondaryButton")
        self.split_button.setIcon(action_icon("split"))
        self.split_button.setIconSize(QSize(20, 20))
        self.split_button.setMinimumWidth(176)
        self.split_button.setToolTip("Escolher um PDF e separar por pagina, intervalo ou selecao")
        self.split_button.setAccessibleDescription(
            "Abre a ferramenta para separar um PDF em novos arquivos"
        )
        self.split_button.hide()
        actions.addWidget(self.split_button, 1, 1)
        self.images_to_pdf_button = QPushButton("Imagens -> PDF", hero)
        self.images_to_pdf_button.setObjectName("secondaryButton")
        self.images_to_pdf_button.setIcon(action_icon("images-to-pdf"))
        self.images_to_pdf_button.setIconSize(QSize(20, 20))
        self.images_to_pdf_button.setMinimumWidth(176)
        self.images_to_pdf_button.setToolTip("Converter imagens locais em um novo PDF")
        self.images_to_pdf_button.setAccessibleDescription(
            "Abre a ferramenta para transformar imagens em PDF"
        )
        self.images_to_pdf_button.clicked.connect(self.images_to_pdf_requested)
        actions.addWidget(self.images_to_pdf_button, 0, 1)

        self.pdf_to_images_button = QPushButton("PDF -> Imagens", hero)
        self.pdf_to_images_button.setObjectName("secondaryButton")
        self.pdf_to_images_button.setIcon(action_icon("pdf-to-images"))
        self.pdf_to_images_button.setIconSize(QSize(20, 20))
        self.pdf_to_images_button.setMinimumWidth(176)
        self.pdf_to_images_button.setToolTip("Exportar paginas de um PDF para imagens locais")
        self.pdf_to_images_button.setAccessibleDescription(
            "Abre a ferramenta para transformar paginas de PDF em imagens"
        )
        self.pdf_to_images_button.clicked.connect(self.pdf_to_images_requested)
        actions.addWidget(self.pdf_to_images_button, 0, 2)
        actions.setColumnStretch(0, 1)
        actions.setColumnStretch(1, 1)
        actions.setColumnStretch(2, 1)
        hero_layout.addLayout(actions)

        description = QLabel(
            "Visualize, reorganize, junte, separe e salve páginas em uma experiência "
            "simples. Seus arquivos permanecem neste computador do início ao fim.",
            hero,
        )
        description.setObjectName("heroDescription")
        description.setWordWrap(True)
        description.setMaximumWidth(540)
        hero_layout.addWidget(description)

        trust = QLabel("✓ Original protegido   ·   ✓ Trabalho offline   ·   ✓ Sem cadastro", hero)
        trust.setObjectName("trustLabel")
        trust.setWordWrap(True)
        hero_layout.addWidget(trust)
        hero_layout.addStretch(1)
        main_layout.addWidget(hero, 3)

        quick_start = QFrame(main_section)
        self.quick_start_panel = quick_start
        quick_start.setObjectName("quickStartPanel")
        quick_start.setMinimumWidth(300)
        quick_start.setMaximumWidth(340)
        quick_layout = QVBoxLayout(quick_start)
        quick_layout.setContentsMargins(22, 20, 22, 20)
        quick_layout.setSpacing(5)

        quick_title = QLabel("Comece em segundos", quick_start)
        quick_title.setObjectName("quickStartTitle")
        quick_layout.addWidget(quick_title)
        quick_subtitle = QLabel(
            "Um fluxo direto para cuidar do documento sem sair da tela.",
            quick_start,
        )
        quick_subtitle.setObjectName("quickStartSubtitle")
        quick_subtitle.setWordWrap(True)
        quick_layout.addWidget(quick_subtitle)
        quick_layout.addSpacing(8)
        quick_layout.addWidget(
            self._build_step(
                "1",
                "Abra seu PDF",
                "Escolha um arquivo local ou arraste-o para a janela.",
                quick_start,
            )
        )
        quick_layout.addWidget(
            self._build_step(
                "2",
                "Organize as páginas",
                "Selecione, gire, exclua ou mude a ordem das miniaturas.",
                quick_start,
            )
        )
        quick_layout.addWidget(
            self._build_step(
                "3",
                "Salve com segurança",
                "O resultado vai para um novo arquivo; o original fica intacto.",
                quick_start,
            )
        )
        quick_layout.addStretch(1)
        main_layout.addWidget(quick_start, 2)
        card_layout.addWidget(main_section)

        footer = QWidget(card)
        footer_layout = QVBoxLayout(footer)
        footer_layout.setContentsMargins(38, 0, 38, 22)
        drop_zone = QFrame(footer)
        drop_zone.setObjectName("dropZone")
        drop_layout = QHBoxLayout(drop_zone)
        drop_layout.setContentsMargins(18, 11, 18, 11)
        drop_layout.setSpacing(10)
        drop_icon = QLabel(drop_zone)
        drop_icon.setPixmap(action_icon("open").pixmap(22, 22))
        drop_layout.addWidget(drop_icon)
        drop_text = QLabel(
            "<b>Arraste um PDF para cá</b> &nbsp; ou use <b>Ctrl+O</b> para abrir.",
            drop_zone,
        )
        drop_text.setObjectName("dropZoneText")
        drop_layout.addWidget(drop_text, 1)
        footer_layout.addWidget(drop_zone)
        card_layout.addWidget(footer)

        center = QHBoxLayout()
        center.addStretch(1)
        center.addWidget(card, 1)
        center.addStretch(1)
        root.addLayout(center)
        root.addItem(QSpacerItem(0, 8, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding))
        scroll.setWidget(canvas)
        outer.addWidget(scroll)

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802 - Qt override
        super().resizeEvent(event)
        if hasattr(self, "quick_start_panel"):
            self.quick_start_panel.setVisible(event.size().width() >= 960)

    @staticmethod
    def _build_step(
        number: str,
        title: str,
        description: str,
        parent: QWidget,
    ) -> QWidget:
        step = QWidget(parent)
        layout = QHBoxLayout(step)
        layout.setContentsMargins(0, 5, 0, 5)
        layout.setSpacing(11)
        number_label = QLabel(number, step)
        number_label.setObjectName("stepNumber")
        number_label.setFixedSize(28, 28)
        number_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(number_label, 0, Qt.AlignmentFlag.AlignTop)

        copy = QVBoxLayout()
        copy.setSpacing(1)
        title_label = QLabel(title, step)
        title_label.setObjectName("stepTitle")
        copy.addWidget(title_label)
        description_label = QLabel(description, step)
        description_label.setObjectName("stepDescription")
        description_label.setWordWrap(True)
        copy.addWidget(description_label)
        layout.addLayout(copy, 1)
        return step
