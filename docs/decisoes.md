# Decisões arquiteturais

## ADR-001 — Qt PDF para visualização

**Decisão:** usar `QPdfDocument`, `QPdfView` e `QPdfPageRenderer` fornecidos pelo
PySide6.

**Motivo:** integração direta com Qt Widgets, renderização local e ausência de uma
dependência AGPL. A interface continua separada dos serviços estruturais para permitir
troca futura do mecanismo.

**Alternativa rejeitada:** PyMuPDF/MuPDF, devido ao licenciamento AGPL/comercial não
autorizado para este projeto.

## ADR-002 — pypdf para validação estrutural

**Decisão:** usar pypdf sob BSD-3-Clause para validar e manipular páginas.

**Motivo:** licença permissiva, API independente de widgets e suporte às operações
estruturais previstas.

## ADR-003 — Troca tardia do documento ativo

**Decisão:** manter o documento atual até que o novo arquivo seja validado pelo pypdf
e carregado pelo Qt.

**Motivo:** uma falha de abertura não deve apagar a sessão utilizável nem derrubar a
interface.

## ADR-004 — Cópia temporária no mesmo volume

**Decisão:** salvar primeiro em arquivo temporário irmão do destino, validar e só então
publicar.

**Motivo:** a troca final pode ser atômica no sistema de arquivos e uma falha não deixa
um PDF parcial no destino. A origem é sempre recusada como destino.

## ADR-005 — Sem botões simulados

**Decisão:** manter ações futuras ausentes ou claramente indisponíveis até que seus
fluxos e serviços estejam implementados e testados.

**Motivo:** comunicar o roadmap sem sugerir que uma operação inexistente será executada.

## ADR-006 — Estado por IDs estáveis e pré-visualização transacional

**Decisão:** representar cada página pelo índice da origem, mantendo ordem, rotação e
seleção separadas dos widgets. Toda alteração estrutural é materializada em uma
pré-visualização privada antes de substituir o documento visível.

**Motivo:** IDs estáveis preservam a identidade das páginas durante reordenação e
desfazer/refazer. O checkpoint e a troca tardia impedem que uma falha de escrita ou
carregamento deixe a sessão e a tela em estados divergentes.

## ADR-007 — Exportação estrutural atômica

**Decisão:** salvar e extrair por meio de um temporário no mesmo volume, validar o PDF
gerado e somente então publicá-lo no destino.

**Motivo:** o original nunca é destino e uma falha não deixa saída parcial nem destrói
um arquivo anterior confirmado para substituição.

## ADR-008 — Commit tardio para separação em lote

**Decisão:** gerar e validar todas as saídas da separação em temporários irmãos antes
de publicar qualquer arquivo. O lote não substitui destinos existentes e remove as
novas saídas que já publicou caso uma publicação posterior falhe.

**Motivo:** não existe uma troca atômica única para vários arquivos. O preparo completo,
a recusa de substituições e o rollback das novas saídas reduzem o risco de entregar um
conjunto parcial sem colocar arquivos anteriores em risco.

## ADR-009 — Cancelamento cooperativo antes do commit

**Decisão:** operações longas verificam um `threading.Event` entre páginas e antes do
commit. Depois de iniciada a publicação, o cancelamento deixa de ser aceito.

**Motivo:** interromper threads ou cancelar no meio da publicação poderia deixar o
estado do disco diferente do estado informado pela interface.

## ADR-010 — Conversão local com Qt

**Decisão:** implementar as conversões iniciais de imagem para PDF e de PDF para imagem
com `QPdfWriter`, `QPdfDocument` e `QImageReader` do PySide6.

**Motivo:** o fluxo continua local e offline, sem adicionar dependências extras para
esta primeira etapa da conversão. O produto atual não inclui tradução nem recursos de
IA, por decisão de escopo.

## ADR-011 — Camadas textuais com ReportLab

**Decisão:** gerar camadas simples de texto, como marca d'água e numeração de páginas,
com `reportlab`, e mesclar essas camadas ao PDF final pelo serviço de exportação.

**Motivo:** a operação permanece local, testável e independente de widgets. A interface
apenas coleta opções e dispara o serviço, preservando a separação entre UI e PDF.

## ADR-012 — Compactação simples com pypdf

**Decisão:** implementar a compactação com `pypdf`, recomprimindo streams de conteúdo
e, nos níveis fortes, usando Pillow pela API de imagens do pypdf para reduzir imagens
grandes e salvá-las novamente em JPEG.

**Motivo:** atende ao escopo de níveis simples sem adicionar binários externos. A
otimização via qpdf fica para uma etapa posterior, após validação de distribuição e
licenças. A interface informa que a recompressão de imagens pode reduzir nitidez.

## ADR-013 — Edição visual como estado de sessão

**Decisão:** representar elementos visuais em modelos independentes de widgets e
materializá-los no mesmo pipeline de preview/salvamento das alterações estruturais.

**Motivo:** a caixa de texto precisa participar de desfazer/refazer, estado sujo,
preview validado e publicação atômica. O modelo normalizado por página permite evoluir
para imagem, assinatura e formas sem acoplar a sessão ao tamanho físico do PDF.

## ADR-014 — Impressora virtual com Print Support App v4

**Status:** substituída pela ADR-015 para suportar o Windows 11 21H2.

**Decisão:** registrar a fila **HEFE PDF** por um pacote Print Support App v4 no
Windows 11 24H2 ou superior. O pacote usa o
**Microsoft Virtual Print Class Driver**, recebe OXPS em uma tarefa WinRT e chama o
conversor XPS→PDF fornecido pelo Windows. A saída concluída é publicada na `LocalState`
do pacote e um receptor iniciado no logon a move para uma área privada antes de abrir
uma instância normal do HEFE PDF.

O pacote inclui as extensões `windows.printSupportVirtualPrinterWorkflow` e
`windows.printSupportExtension`, registra as classes gerenciadas no `WinRT.Host.dll` e
não declara `OutputFileTypes`; por isso a fila não apresenta uma caixa **Salvar como**.
O MSIX é assinado, mas somente o certificado público acompanha a distribuição.

**Motivo:** entrega o fluxo de imprimir e abrir localmente usando a arquitetura atual
do Windows, compatível com o Windows Protected Print Mode, sem driver de terceiros,
automação de janelas ou rede. A conversão ocorre fora da interface e a publicação
`*.partial`→`*.pdf` impede o receptor de abrir um arquivo incompleto.

**Alternativas rejeitadas:** uma fila baseada em **Microsoft Print To PDF** e
`PORTPROMPT:` abre o diálogo antes de o trabalho ser identificável na fila, o que
impede automatização segura e pode interferir na impressora nativa do usuário. A porta
local fixa foi rejeitada porque o driver atual cancela esses trabalhos. Um monitor de
porta ou driver próprio exigiria WDK, assinatura de driver e manutenção de código
privilegiado; uma porta TCP local violaria a regra de não adicionar comunicação de
rede.

## ADR-015 — Impressora 21H2 com driver nativo e named pipe

**Decisão:** criar a fila **HEFE PDF** com o driver nativo
**Microsoft Print to PDF** e associá-la ao monitor de porta local já incluído no
Windows. O nome da porta é um `named pipe` do Windows. Uma tarefa agendada no logon
executa um supervisor local, que mantém o receptor ativo e o relança após encerramento
ou falha. O receptor mantém o lado servidor do canal e grava cada conexão em um
arquivo temporário independente antes de abrir o resultado no aplicativo.

O canal rejeita clientes remotos, não escuta TCP/UDP e não envia dados para outra
máquina. O arquivo só é publicado após o fechamento do trabalho, sincronização em
disco e validação básica do PDF. A fila, a porta, a configuração, a tarefa e o
supervisor são removidos pelo desinstalador.

**Motivo:** essa composição usa somente componentes presentes no Windows 11 21H2,
dispensa o Print Support App v4 do 24H2, o Runtime .NET e um driver próprio. O limite
entre conexões do pipe também evita a sobrescrita que existiria com uma porta local
apontando sempre para o mesmo arquivo.

O supervisor reduz a janela sem receptor para aproximadamente meio segundo. A própria
tarefa também possui política de reinício caso o processo supervisor falhe e volta a
ser iniciada no próximo logon do usuário.

Antes de enviar um trabalho criado pelo próprio HEFE PDF à fila virtual, o serviço
consulta a disponibilidade real do `named pipe` sem abrir uma conexão. Se o canal não
estiver ouvindo, inicia um receptor que aguarda a liberação do bloqueio anterior e
confirma o canal por até cinco segundos. A fila só recebe o trabalho depois dessa
validação; falhas são apresentadas como indisponibilidade do receptor.

## ADR-016 — Visualização de impressão própria

**Decisão:** substituir o diálogo nativo de impressão do Windows por uma tela do HEFE
PDF baseada em `QPrintPreviewWidget`. A sessão é materializada antes da abertura da
tela, e a mesma rotina de renderização usada na impressão alimenta a visualização.

**Motivo:** o diálogo moderno do Windows informa que aplicativos Qt não oferecem
visualização porque o contrato específico desse diálogo não é implementado por
`QPrintDialog`. A tela própria mantém seleção de impressora, orientação, cópias,
intervalos, cor e frente e verso, além de mostrar o resultado real sem exigir APIs do
Windows 11 24H2.
