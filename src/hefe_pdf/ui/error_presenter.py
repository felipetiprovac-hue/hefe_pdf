from __future__ import annotations

from PySide6.QtWidgets import QMessageBox, QWidget

from hefe_pdf.services.errors import PdfErrorCode, PdfOperationError

ERROR_MESSAGES: dict[PdfErrorCode, tuple[str, str]] = {
    PdfErrorCode.FILE_NOT_FOUND: (
        "Arquivo não encontrado",
        "O arquivo não está mais disponível. Verifique se ele foi movido ou removido.",
    ),
    PdfErrorCode.UNSUPPORTED_EXTENSION: (
        "Formato não suportado",
        "Escolha um arquivo com a extensão .pdf.",
    ),
    PdfErrorCode.UNSUPPORTED_MEDIA: (
        "Formato não suportado",
        "Escolha um arquivo compatível com a operação selecionada.",
    ),
    PdfErrorCode.INVALID_PDF: (
        "Não foi possível abrir o PDF",
        "O arquivo parece estar inválido ou corrompido. O documento original não foi alterado.",
    ),
    PdfErrorCode.PASSWORD_REQUIRED: (
        "PDF protegido por senha",
        "Esta versão ainda não abre PDFs protegidos. Remova a senha em uma ferramenta autorizada "
        "e tente novamente.",
    ),
    PdfErrorCode.WRONG_PASSWORD: (
        "Senha incorreta",
        "Não foi possível desbloquear o documento com a senha informada.",
    ),
    PdfErrorCode.UNSUPPORTED_SECURITY: (
        "Proteção não suportada",
        "O método de proteção usado por este PDF ainda não é compatível com o aplicativo.",
    ),
    PdfErrorCode.READ_PERMISSION: (
        "Sem permissão para ler",
        "Verifique suas permissões ou copie o PDF para uma pasta à qual você tenha acesso.",
    ),
    PdfErrorCode.WRITE_PERMISSION: (
        "Sem permissão para salvar",
        "Escolha outra pasta ou verifique se o arquivo está aberto em outro programa.",
    ),
    PdfErrorCode.DISK_FULL: (
        "Espaço insuficiente",
        "Libere espaço em disco ou escolha outra unidade antes de tentar novamente.",
    ),
    PdfErrorCode.DESTINATION_EXISTS: (
        "Arquivo já existente",
        "Escolha outro nome ou confirme a substituição do arquivo de destino.",
    ),
    PdfErrorCode.ORIGINAL_OVERWRITE: (
        "Original protegido",
        "Escolha outro nome. O HEFE PDF não sobrescreve o documento original.",
    ),
    PdfErrorCode.PARTIAL_OUTPUT: (
        "Verifique a pasta de destino",
        "A operação falhou e o Windows impediu a remoção de pelo menos um arquivo "
        "já criado. Verifique a pasta antes de tentar novamente.",
    ),
    PdfErrorCode.VIRTUAL_PRINTER_UNAVAILABLE: (
        "Receptor de impressão indisponível",
        "O HEFE PDF tentou iniciar o receptor, mas ele não ficou disponível. "
        "Reinstale ou repare a impressora virtual e tente novamente.",
    ),
    PdfErrorCode.PRINT_FAILED: (
        "Não foi possível imprimir",
        "Verifique se a impressora está disponível e tente novamente.",
    ),
    PdfErrorCode.UNEXPECTED: (
        "Falha inesperada",
        "A operação não pôde ser concluída. O documento original foi preservado.",
    ),
}


class ErrorPresenter:
    @staticmethod
    def message_for(error: PdfOperationError) -> tuple[str, str]:
        return ERROR_MESSAGES.get(error.code, ERROR_MESSAGES[PdfErrorCode.UNEXPECTED])

    @classmethod
    def show(cls, parent: QWidget, error: PdfOperationError) -> None:
        if error.code == PdfErrorCode.USER_CANCELLED:
            return

        title, message = cls.message_for(error)
        box = QMessageBox(parent)
        box.setWindowTitle(title)
        box.setIcon(
            QMessageBox.Icon.Critical
            if error.code == PdfErrorCode.UNEXPECTED
            else QMessageBox.Icon.Warning
        )
        box.setText(message)
        if error.file_name:
            box.setInformativeText(f"Arquivo: {error.file_name}")
        box.setStandardButtons(QMessageBox.StandardButton.Ok)
        box.exec()
