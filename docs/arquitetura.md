# Arquitetura do HEFE PDF

## Limites dos componentes

`DocumentSession` mantém somente o estado lógico da sessão. Ele não conhece widgets,
diálogos nem objetos de bibliotecas de PDF.

`PdfDocumentService` valida documentos e publica cópias. `PdfPageService` materializa
ordem, rotações, exclusões e extrações com pypdf. `PdfExportService` junta documentos
e prepara lotes de separação. Os serviços devolvem caminhos, metadados ou exceções
sanitizadas e nunca apresentam diálogos.

`QPdfDocument` e `QPdfView` pertencem à camada de interface. A janela principal troca
um documento somente depois que a validação estrutural e o carregamento do Qt foram
concluídos, preservando o documento já aberto em caso de falha.

`ThumbnailService` usa `QPdfPageRenderer` em modo multithread. A lista solicita apenas
as páginas visíveis e algumas vizinhas. Um cache LRU é limitado tanto por quantidade
de itens quanto por bytes aproximados.

`FunctionWorker` executa serviços bloqueantes no `QThreadPool`.
`ProgressFunctionWorker` acrescenta progresso e um pedido de cancelamento cooperativo
por `threading.Event`. Os resultados voltam à interface por sinais Qt, mantendo
alterações de widgets na thread principal.

## Fluxo de abertura

1. A interface recebe um caminho local.
2. Um worker chama `PdfDocumentService.inspect` sem bloquear a janela.
3. Depois da validação, um `QPdfDocument` candidato é carregado.
4. Somente no estado `Ready` o candidato substitui o documento ativo.
5. A sessão, o visualizador e as miniaturas são atualizados na thread da interface.

## Fluxo de edição estrutural

1. `DocumentSession` registra IDs estáveis, ordem lógica, rotações, seleção e histórico.
2. A alteração é aplicada ao estado e um checkpoint permite rollback integral.
3. Um worker materializa esse estado em uma pré-visualização privada.
4. O Qt carrega um `QPdfDocument` candidato sem substituir imediatamente a visualização.
5. Somente no estado `Ready` o candidato assume a tela; uma falha restaura o checkpoint
   e mantém a pré-visualização anterior.
6. Miniaturas usam uma geração para ignorar renderizações atrasadas do documento antigo.

## Fluxo de salvamento e extração

1. A interface exige um destino diferente do original e confirma substituições.
2. Um worker escreve as páginas escolhidas em um temporário irmão do destino.
3. O conteúdo é sincronizado e reaberto para validar a quantidade de páginas.
4. O temporário completo é publicado atomicamente no destino.
5. Qualquer falha remove o temporário e preserva tanto a origem quanto um destino
   anterior.

O salvamento materializa todo o estado corrente. A extração usa somente os IDs
selecionados, na ordem lógica, e não altera a sessão nem seu indicador de modificações.

## Fluxo de junção e separação

1. A interface coleta ordem, intervalos e destino, mas toda validação estrutural ocorre
   no serviço em um worker.
2. A junção escreve um único temporário irmão, reabre o resultado e o publica
   atomicamente somente depois da validação.
3. A separação escreve e valida todas as saídas em temporários irmãos antes do commit.
4. Saídas existentes são recusadas; se uma publicação do lote falhar, somente as novas
   saídas já publicadas por aquela operação são removidas.
5. O cancelamento é observado entre páginas e antes do commit. Depois que o commit
   começa, a publicação termina para não informar cancelamento com saída já criada.

Quando a sessão possui alterações, a separação usa a pré-visualização materializada,
portanto reflete exatamente a ordem, as rotações e as exclusões exibidas.

## Fluxo da impressora virtual

1. O instalador habilita o recurso nativo **Microsoft Print to PDF**, quando
   necessário, e cria a fila **HEFE PDF** com uma porta local cujo nome é um
   `named pipe`.
2. Uma tarefa agendada no logon inicia `run_virtual_printer_receiver.ps1`. Esse
   supervisor mantém o receptor ativo e o relança em aproximadamente meio segundo se
   o processo parar. O receptor cria o canal IPC com acesso local e aguarda os
   trabalhos; cada conexão da porta corresponde a um trabalho independente.
3. O driver nativo renderiza a impressão como PDF e o monitor de porta local entrega
   os bytes ao receptor sem diálogo de escolha de arquivo.
4. `VirtualPrinterPipeServer`, fora da interface, grava primeiro
   `hefe-print-*.partial`, sincroniza o arquivo e somente então o renomeia para
   `*.pdf`. `VirtualPrinterOutputWatcher` exige estabilidade, abertura exclusiva,
   cabeçalho e trailer válidos antes de mover o trabalho para a área temporária
   privada do HEFE PDF.
5. O trabalho é encaminhado a uma nova instância do HEFE PDF por argumento interno.
6. A abertura percorre o fluxo normal de `PdfDocumentService.inspect`; falhas são
   apresentadas sem traceback e sem registrar caminhos completos.
7. A instância que recebeu o trabalho remove esse temporário ao terminar. A limpeza de
   inicialização também remove trabalhos antigos.

O receptor usa um `QTimer` e movimentação atômica, e um `QLockFile` impede dois
receptores simultâneos. O supervisor também usa um bloqueio exclusivo, acompanha
receptores iniciados fora dele e evita ciclos de processos concorrentes. A ação
**Reiniciar receptor** inicia um substituto com espera limitada pelo `QLockFile` antes
de encerrar o processo atual. O supervisor e a tarefa são executados com o usuário
interativo, sem elevação, e são removidos antes da fila durante a desinstalação. A
leitura bloqueante do canal ocorre em uma thread própria, fora da thread do Qt. Nenhum
driver de terceiros, diálogo automatizado, serviço de rede ou upload é usado.

## Impressão do documento aberto

1. `PdfPrintService`, em uma thread de trabalho, materializa a sessão em um PDF
   temporário privado, incluindo reorganização, rotações e elementos visuais.
2. A interface abre `PrintPreviewDialog`, uma tela própria baseada em
   `QPrintPreviewWidget`, e renderiza o PDF materializado com a impressora, orientação,
   cor, frente e verso e páginas configuradas pelo usuário.
3. Se a fila escolhida for **HEFE PDF**, `PdfPrintService` usa `WaitNamedPipeW` para
   confirmar que o canal está ouvindo. Quando necessário, inicia um receptor com espera
   pelo bloqueio e aguarda até cinco segundos pela disponibilidade real do canal.
4. Somente após essa validação, as páginas escolhidas são renderizadas sequencialmente
   para o `QPrinter` em uma thread de trabalho, limitando a imagem intermediária a
   300 dpi para controlar o uso de memória.
5. O temporário é removido ao cancelar, concluir ou falhar; o documento original nunca
   é alterado. O fluxo não depende do contrato de visualização do diálogo moderno do
   Windows.

## Privacidade

Não há chamadas de rede. Logs registram somente operação, categoria de erro e nome do
arquivo, nunca o caminho completo nem conteúdo do documento. Pré-visualizações usam
nomes aleatórios em um diretório temporário privado. Os objetos de documento,
miniaturas, arquivos temporários e histórico são liberados ao fechar a sessão.
