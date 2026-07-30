# Avisos de componentes de terceiros

Este documento registra as dependências diretas fixadas e usadas no desenvolvimento
do HEFE PDF 0.3.0. Os textos integrais das licenças acompanham os próprios pacotes e
devem ser preservados na distribuição.

## Dependências de execução

| Componente | Versão | Uso | Licença declarada pelo pacote |
| --- | ---: | --- | --- |
| PySide6 | 6.11.1 | Interface Qt para Python | LGPL-3.0-only ou GPL-2.0-only ou GPL-3.0-only |
| PySide6 Essentials | 6.11.1 | Qt Core, GUI e Widgets | LGPL-3.0-only ou GPL-2.0-only ou GPL-3.0-only |
| PySide6 Addons | 6.11.1 | Qt PDF e Qt PDF Widgets | LGPL-3.0-only ou GPL-2.0-only ou GPL-3.0-only |
| shiboken6 | 6.11.1 | Runtime de bindings do PySide6 | LGPL-3.0-only ou GPL-2.0-only ou GPL-3.0-only |
| pypdf | 6.14.2 | Validação e operações estruturais com PDFs | BSD-3-Clause |
| Pillow | 12.3.0 | Recompressão de imagens em PDFs | HPND |
| ReportLab | 5.0.0 | Camadas textuais para marca d'água e numeração | BSD |
| charset-normalizer | 3.4.9 | Dependência transitiva do ReportLab | MIT |
| .NET Runtime | 8.0 | Hospedagem do componente WinRT da impressora virtual | MIT |
| Microsoft.Windows.CsWinRT | 2.2.0 | Host e projeções WinRT da impressora virtual | MIT |
| Microsoft.Windows.SDK.NET | 10.0.26100.55 | APIs Windows usadas pela impressora virtual | MIT |

PySide6 e Qt também podem ser usados sob uma licença comercial válida. Um aplicativo
interno de código fechado não elimina as obrigações da LGPL. A forma de distribuição
deve manter a possibilidade de substituição das bibliotecas cobertas, disponibilizar
os avisos e textos exigidos e passar por revisão jurídica da empresa antes da
implantação ampla.

## Dependências de desenvolvimento e build

| Componente | Versão | Uso | Licença declarada pelo pacote |
| --- | ---: | --- | --- |
| PyInstaller | 6.21.0 | Geração do executável | GPL-2.0-or-later com exceção para o bootloader |
| pytest | 9.1.1 | Testes automatizados | MIT |
| pytest-qt | 4.5.0 | Testes da interface Qt | MIT |
| Ruff | 0.15.22 | Lint e formatação | MIT |
| .NET SDK | 8.0.423 | Compilação do componente WinRT | MIT |
| Windows App Development CLI | 0.5.0 | Execução reproduzível do MakePRI | Microsoft |
| Microsoft.Windows.SDK.BuildTools | 10.0.28000.2526 | Empacotamento e assinatura MSIX | Microsoft |

PyInstaller inclui uma exceção própria que permite distribuir programas não livres
gerados por ele. A exceção e a licença integral do pacote continuam aplicáveis.

## Referências dos projetos

- PySide6: <https://pyside.org/>
- Qt licensing: <https://www.qt.io/licensing/>
- pypdf: <https://pypdf.readthedocs.io/>
- Pillow: <https://python-pillow.org/>
- charset-normalizer: <https://github.com/jawah/charset_normalizer>
- PyInstaller: <https://pyinstaller.org/>
- pytest: <https://pytest.org/>
- pytest-qt: <https://pytest-qt.readthedocs.io/>
- ReportLab: <https://www.reportlab.com/>
- Ruff: <https://docs.astral.sh/ruff/>
- .NET: <https://github.com/dotnet/runtime>
- C#/WinRT: <https://github.com/microsoft/CsWinRT>
- Windows App Development CLI: <https://learn.microsoft.com/windows/apps/>

Este inventário é uma orientação de engenharia e não substitui aconselhamento
jurídico.
