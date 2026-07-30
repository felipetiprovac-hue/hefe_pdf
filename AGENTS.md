# HEFE PDF - orientacoes para agentes

## Fonte de verdade

- Siga `ESPECIFICACAO_HEFE_PDF.md` quando ele estiver presente no workspace.
- Implemente um marco por vez e nao antecipe recursos de fases posteriores, exceto a
  estrutura minima necessaria para evolucao.

## Estrutura importante

- `src/hefe_pdf/models/`: estado da sessao, sem dependencias de widgets.
- `src/hefe_pdf/services/`: validacao, leitura e operacoes com PDF, sem dialogos de UI.
- `src/hefe_pdf/ui/`: widgets, janelas e apresentacao de erros.
- `src/hefe_pdf/utils/`: caminhos, logs e gravacao atomica.
- `tests/`: testes unitarios, de integracao e de interface; fixtures devem ser sinteticas.
- `scripts/`: comandos reproduziveis para executar, testar e gerar o build.

## Comandos

- Executar: `powershell -ExecutionPolicy Bypass -File scripts/run.ps1`
- Testar: `powershell -ExecutionPolicy Bypass -File scripts/test.ps1`
- Build: `powershell -ExecutionPolicy Bypass -File scripts/build.ps1`
- Lint: `.\.venv\Scripts\python.exe -m ruff check .`
- Formato: `.\.venv\Scripts\python.exe -m ruff format --check .`

## Regras duraveis

- O aplicativo deve funcionar localmente e offline. Nao adicione chamadas de rede,
  upload, telemetria, anuncios, login ou integracoes em nuvem.
- Nunca sobrescreva o PDF de origem. A primeira gravacao deve usar um novo destino e
  ser publicada de forma atomica somente depois de validada.
- Nao use PyMuPDF/MuPDF nem dependencias AGPL sem autorizacao expressa e revisao de
  licenca.
- Mantenha UI, estado da sessao e servicos de PDF desacoplados.
- Tarefas demoradas nao podem bloquear a thread da interface. Widgets so podem ser
  atualizados na thread principal do Qt.
- Converta falhas tecnicas em mensagens simples em portugues; nao exponha tracebacks.
- Logs nao podem conter conteudo de documentos, texto extraido, senhas, dados pessoais
  ou caminhos completos.
- Preserve arquivos e alteracoes fora do escopo da tarefa.
- Use anotacoes de tipo, `pathlib.Path` e codigo compativel com Python 3.10 ou superior.
- Execute os testes relevantes antes de considerar uma tarefa pronta.
- Ao adicionar ou atualizar uma dependencia, fixe a versao e atualize
  `THIRD_PARTY_NOTICES.md` e os arquivos de lock.
