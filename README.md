# HEFE PDF

Central interna para visualizar documentos PDF localmente, sem upload, conta de
usuário, telemetria ou dependência de internet. O aplicativo usa Python, PySide6 e os
módulos Qt PDF para oferecer uma interface desktop em português do Brasil.

## Estado do projeto

Os Marcos 0, 1, 2 e 3 cobrem a fundação, o visualizador, a organização de páginas e
as operações entre documentos.
Nesta entrega estão disponíveis:

- tela inicial e janela principal do HEFE PDF;
- interface renovada e responsiva, com ribbon agrupado, ícones próprios, foco visível
  e estados de seleção acessíveis;
- abertura pela caixa de diálogo, por `Ctrl+O`, por argumento de linha de comando e
  por arrastar e soltar;
- impressora virtual **HEFE PDF** opcional no Windows, com recepção local da impressão
  e abertura automática do PDF no aplicativo;
- impressão do documento aberto por `Ctrl+P` ou pela aba **Início**, com visualização
  própria para conferir o resultado e escolher impressora, orientação, cópias, cor,
  frente e verso, intervalo, página atual ou páginas selecionadas;
- validação prévia de PDFs com mensagens simples para arquivo ausente, formato
  incorreto, corrupção, falta de permissão e proteção por senha;
- visualização contínua ou por página, navegação, número da página, zoom, ajuste à
  largura e ajuste à página;
- miniaturas geradas de forma assíncrona, carregadas conforme a área visível e
  mantidas em cache limitado;
- seleção de uma ou várias páginas pelas miniaturas, com `Ctrl` e `Shift`;
- reordenação por arrastar e soltar, rotação de 90° para ambos os lados e exclusão
  confirmada, sem permitir um documento vazio;
- histórico de desfazer/refazer para alterações estruturais, com `Ctrl+Z` e `Ctrl+Y`;
- primeira camada de edição visual com caixa de texto sobre páginas, preview real,
  desfazer/refazer e salvamento no PDF;
- extração das páginas selecionadas para um novo PDF, mantendo a sessão aberta;
- junção de dois ou mais PDFs, com ordenação dos arquivos antes de gerar o resultado;
- separação em arquivos individuais, por intervalos ou apenas pelas páginas
  selecionadas, usando nomes previsíveis;
- conversão local de imagens em PDF e de páginas de PDF em imagens PNG/JPEG;
- marca d'água, numeração, cabeçalho/rodapé e metadados com escolha entre continuar
  editando o documento ativo ou salvar imediatamente uma nova cópia;
- compactação de PDF com a mesma escolha de fluxo e recompressão opcional de imagens
  nos modos fortes;
- progresso e cancelamento cooperativo nas operações entre documentos;
- fechamento do documento com `Ctrl+W`;
- salvamento da ordem, rotações e exclusões com `Ctrl+S` ou `Ctrl+Shift+S`, sem
  sobrescrever o original e com publicação atômica após validação;
- logs rotativos sem conteúdo de documentos nem caminhos completos.

## Requisitos de desenvolvimento

- Windows 10 ou Windows 11, 64 bits;
- Python 3.10 a 3.14, 64 bits;
- PowerShell;
- aproximadamente 1 GB livre para o ambiente e o build;
- para instalar o aplicativo via instalador: Windows 11 21H2 ou superior;
- para instalar a impressora virtual: Windows 11 21H2 ou superior.

As versões validadas ficam fixadas em `requirements.lock` e
`requirements-dev.lock`. O programa não usa PyMuPDF/MuPDF nem dependências AGPL.

## Preparação

No PowerShell, a partir da raiz do projeto:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.lock
```

Outra versão suportada de Python pode substituir `3.14`.

## Executar

```powershell
powershell -ExecutionPolicy Bypass -File scripts/run.ps1
```

Para abrir diretamente um documento:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/run.ps1 -Pdf "C:\Documentos\arquivo.pdf"
```

### Executável sempre sincronizado

Para uso diário, abra `INICIAR_HEFE_PDF.cmd` na raiz do projeto. O iniciador:

1. calcula uma assinatura SHA-256 dos códigos, recursos, dependências fixadas e
   configurações do build;
2. compara essa assinatura com a versão registrada junto ao executável;
3. quando houver mudanças, executa lint, formato e todos os testes;
4. somente após a validação, reconstrói e abre `dist\HefePDF\HefePDF.exe`;
5. quando não houver mudanças, abre imediatamente o executável existente.

O mesmo fluxo pode ser iniciado pelo PowerShell:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/auto_run.ps1
```

Para verificar o estado sem testar, compilar ou abrir o programa:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/auto_run.ps1 -CheckOnly
```

O resultado será `ATUALIZADO` ou `DESATUALIZADO`. O processo é inteiramente local e
não baixa atualizações da internet. Feche o HEFE PDF antes de reconstruir uma versão
desatualizada.

## Instalar a impressora virtual HEFE PDF

Primeiro gere e valide o executável em `dist\HefePDF`. Depois execute:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/install_virtual_printer.ps1
```

O Windows solicitará permissão de administrador. O instalador:

1. habilita o componente nativo **Microsoft Print to PDF**, caso necessário;
2. cria a fila **HEFE PDF** com esse driver e uma porta local exclusiva;
3. configura um canal IPC local e uma área temporária privada para receber os PDFs;
4. registra uma tarefa local no logon para supervisionar o receptor;
5. inicia o receptor em segundo plano e o relança automaticamente se ele parar.

Depois disso, escolha **HEFE PDF** na janela de impressão de qualquer programa. O
driver do Windows produz o PDF e o envia por um `named pipe` restrito ao computador,
sem mostrar a janela **Salvar como** e sem abrir uma porta de rede. O receptor publica
o arquivo concluído em uma pasta temporária privada e abre uma nova janela do HEFE PDF.
Use **Salvar como** no aplicativo para escolher o arquivo definitivo; o trabalho
recebido é temporário e é excluído quando essa janela termina.

O receptor aparece na área de notificação do Windows. Pelo ícone é possível abrir o
aplicativo ou reiniciar o receptor. A ação de reinício abre o substituto, aguarda a
liberação segura do receptor anterior e só então assume o canal. Se o processo for
encerrado por outro programa ou falhar, o supervisor o inicia novamente em
aproximadamente meio segundo. Depois de reiniciar o Windows, a tarefa volta a
funcionar no próximo logon.

Para iniciar manualmente sem usar a tarefa:

```powershell
.\dist\HefePDF\HefePDF.exe --print-receiver
```

Para remover somente a fila e o receptor, preservando o aplicativo:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/uninstall_virtual_printer.ps1
```

Os mesmos scripts são copiados para junto de `HefePDF.exe` em cada novo build e podem
ser executados a partir daquela pasta.

## Organizar páginas

1. Abra um PDF e selecione miniaturas; use `Ctrl` para alternar páginas isoladas ou
   `Shift` para selecionar um intervalo.
2. Arraste as miniaturas para mudar a ordem.
3. Na aba **Páginas**, use os comandos de giro, exclusão ou extração.
4. Use `Ctrl+Z` e `Ctrl+Y` para desfazer ou refazer alterações.
5. Use `Ctrl+S` para salvar no destino já escolhido ou `Ctrl+Shift+S` para escolher
   outro arquivo.

Um asterisco no título indica alterações não salvas. **Extrair** cria um PDF separado
com a seleção atual e não altera nem fecha o documento em edição.

## Juntar e separar PDFs

- Use **Juntar PDFs** na tela inicial ou **Juntar** na ribbon, adicione dois ou mais
  arquivos e ajuste a ordem antes de escolher o novo PDF de destino.
- Com um documento aberto, use **Separar** para criar um arquivo por página, um arquivo
  por intervalo informado ou arquivos somente para as páginas selecionadas.
- A separação respeita a ordem, as rotações e as exclusões que estão visíveis na tela,
  mesmo antes de salvar a sessão.

Os arquivos de origem nunca são sobrescritos. Na separação, se um dos nomes previstos
já existir, a operação pede outra pasta para preservar o conjunto anterior.

## Testar e verificar qualidade

```powershell
powershell -ExecutionPolicy Bypass -File scripts/test.ps1
```

O script executa lint, verificação de formato e testes automatizados. Os PDFs de teste
são sintéticos e criados em diretórios temporários.

## Gerar o build de desenvolvimento

```powershell
powershell -ExecutionPolicy Bypass -File scripts/build.ps1
```

O executável sem console será criado em `dist\HefePDF\HefePDF.exe`. Este é um build
em modo de pasta, apropriado para diagnóstico. O conteúdo completo da pasta
`dist\HefePDF` deve permanecer junto do executável. Ao final, o script grava
`.build-fingerprint` na mesma pasta; esse arquivo permite que o iniciador automático
detecte qualquer diferença em relação aos arquivos usados pelo build.

Antes de distribuir, a empresa deve validar o atendimento à LGPL aplicável ao Qt e ao
PySide6. Consulte `THIRD_PARTY_NOTICES.md`.

## Gerar o instalador completo

Depois de gerar o build em `dist\HefePDF`, crie o instalador:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/build_installer.ps1
```

O instalador será criado em `dist\installer\HefePDF-Setup-<versao>.exe`. Ele instala
o aplicativo em `Arquivos de Programas`, cria atalhos no menu Iniciar e oferece atalho
na área de trabalho como opção. A partir do Windows 11 21H2, ele também instala por
padrão a impressora virtual **HEFE PDF**, usando apenas componentes nativos do Windows,
e deixa o receptor supervisionado para iniciar com o usuário e se recuperar de
encerramentos durante a sessão.

O script requer o Inno Setup 6 instalado e usa `ISCC.exe`. Ele procura também a
instalação por usuário em `%LOCALAPPDATA%\Programs\Inno Setup 6`. Se ainda não
encontrar, informe o caminho explicitamente:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/build_installer.ps1 -InnoSetupCompilerPath "C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
```

Durante a desinstalação, o instalador chama `uninstall_virtual_printer.ps1` antes de
remover os arquivos do aplicativo, preservando impressoras com o mesmo nome que não
pertençam ao HEFE PDF.

## Arquitetura

- `src/hefe_pdf/models`: estado independente de widgets e do mecanismo de PDF;
- `src/hefe_pdf/services`: validação, operações estruturais, salvamento seguro e
  geração de miniaturas;
- `src/hefe_pdf/ui`: widgets, janela principal e apresentação de erros;
- `src/hefe_pdf/utils`: caminhos, logs, workers e publicação atômica;
- `tests`: testes unitários, de integração e de interface;
- `scripts`: execução, validação e build reproduzíveis.

Detalhes adicionais estão em `docs/arquitetura.md` e decisões relevantes em
`docs/decisoes.md`.

## Limitações conhecidas e premissas

- PDFs protegidos por senha são identificados, mas ainda não são abertos.
- Ao reorganizar, girar ou excluir páginas, recursos avançados do PDF que não fazem
  parte das páginas — por exemplo, marcadores, anexos, formulários complexos e
  assinaturas digitais — podem não ser preservados no arquivo gerado.
- O histórico de alterações existe somente durante a sessão e é limpo ao fechar o
  documento.
- A edição visual atual cobre caixa de texto configurada diretamente na aba Editar,
  com escrita dentro da própria caixa e controles de tamanho, alinhamento e posição
  inicial ao lado do botão. A caixa ativa aparece com um contorno sobre o visualizador,
  ajusta o tamanho ao texto digitado e pode ser reposicionada arrastando com o mouse.
- Imagens PNG/JPEG e assinaturas visuais são validadas antes da inserção, preservam a
  proporção ao redimensionar, podem ser movidas ou excluídas e mantêm a transparência
  de PNG no PDF salvo. Retângulo, linha, destaque e desenho livre permitem configurar
  cor e espessura; o estilo da marcação selecionada pode ser alterado com
  desfazer/refazer. Copiar, colar, duplicar, excluir e reorganizar camadas estão disponíveis.
- A compactação com imagens pode reduzir a nitidez nos modos Forte e Máxima. O resultado
  ainda depende do conteúdo do PDF.
- A impressora HEFE PDF está disponível no Windows 11 21H2 ou superior. Ela usa o
  driver nativo **Microsoft Print to PDF** e uma porta local baseada em `named pipe`;
  não requer .NET nem abre conexão de rede. O receptor deve permanecer ativo para
  receber os trabalhos. Uma tarefa local o inicia com o usuário e o relança
  automaticamente se o processo parar.
- A impressão do documento aberto materializa as alterações atuais, mostra uma
  visualização real das páginas escolhidas e só então envia o trabalho à impressora.
  Ao usar **HEFE PDF**, o aplicativo confirma que o canal do receptor está disponível,
  tenta iniciá-lo por até cinco segundos se necessário e não envia o trabalho enquanto
  essa validação falhar. O PDF de origem não é modificado.
- OCR, assinatura digital, nuvem e telemetria não fazem parte do escopo atual.
  Tradução e recursos de IA também não fazem parte desta versão.
- O suporte prático a documentos muito grandes depende da memória disponível; o cache
  de miniaturas é limitado, mas o Qt ainda precisa manter o documento aberto.

## Privacidade e arquivos

Todo o processamento ocorre no computador do usuário. O HEFE PDF não realiza chamadas
HTTP e não envia documentos, páginas, metadados ou métricas para serviços externos. O
arquivo de origem nunca é sobrescrito. Pré-visualizações estruturais são mantidas em
arquivos temporários privados e removidas ao serem substituídas ou ao fechar a sessão.
Trabalhos recebidos da impressora usam nomes imprevisíveis na mesma área privada e são
apagados quando a janela correspondente termina ou quando ficam obsoletos.
