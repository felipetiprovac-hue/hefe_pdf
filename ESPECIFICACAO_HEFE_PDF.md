# HEFE PDF — Especificação de Produto e Implementação

**Versão do documento:** 1.0  
**Produto:** HEFE PDF  
**Responsáveis pelo nome:** Herysson e Felipe  
**Tipo de produto:** aplicativo desktop interno  
**Plataforma inicial:** Windows 10 e Windows 11, 64 bits  
**Tecnologia principal:** Python com PySide6  

---

## 1. Instrução principal para o Codex

Leia este documento por completo antes de alterar ou criar arquivos.

Crie o aplicativo desktop **HEFE PDF** seguindo o escopo, a arquitetura, os requisitos e os critérios de aceite descritos abaixo. O programa será utilizado somente dentro da empresa, deverá funcionar localmente e não poderá enviar documentos ou conteúdos para serviços externos.

Antes de implementar:

1. Inspecione o ambiente e o repositório existente.
2. Verifique se existe algum `AGENTS.md` e siga suas instruções.
3. Apresente um plano curto dividido em etapas verificáveis.
4. Identifique qualquer dependência cuja licença seja incompatível com um aplicativo interno de código fechado.
5. Comece pela fundação e pela Fase 1; avance para a fase seguinte somente depois de testar a anterior.

Durante a implementação:

- Crie código executável, não somente telas estáticas ou pseudocódigo.
- Preserve arquivos e alterações preexistentes que não façam parte deste projeto.
- Não copie código, ícones, logotipo, textos, imagens ou recursos proprietários do PDF Pro ou de outro produto.
- Use apenas a organização geral da interface como inspiração.
- Não adicione telemetria, anúncios, login, serviços em nuvem ou chamadas de rede.
- Não sobrescreva o PDF original por padrão.
- Não registre em logs o conteúdo dos documentos, textos extraídos, senhas ou dados pessoais.
- Mantenha a interface responsiva durante tarefas demoradas.
- Escreva e execute testes proporcionais às funcionalidades implementadas.
- Ao terminar cada fase, execute os testes, revise as alterações e informe claramente o que está pronto e o que continua pendente.

Se uma decisão pequena estiver ausente, use a opção mais simples, segura e fácil de manter, registre a suposição no `README.md` e continue. Pare para pedir confirmação apenas quando a escolha mudar materialmente o produto, a segurança, o licenciamento ou os dados do usuário.

---

## 2. Visão do produto

O **HEFE PDF** será uma central interna para executar as operações com PDF mais usadas pela empresa sem depender de uma assinatura por usuário.

O programa deve priorizar:

- facilidade de uso;
- funcionamento local e offline;
- preservação dos documentos originais;
- interface moderna e profissional;
- operações confiáveis com páginas;
- instalação simples nos computadores da empresa;
- arquitetura que permita adicionar recursos futuramente.

O nome **HEFE** é formado por **HE**, de Herysson, e **FE**, de Felipe.

### 2.1 Descrição curta

> HEFE PDF — Central interna para visualizar, organizar, combinar e editar documentos PDF.

### 2.2 Slogan provisório

> Seus documentos, do seu jeito.

---

## 3. Premissas iniciais

Estas premissas podem ser ajustadas posteriormente sem impedir o início do projeto:

- O aplicativo será usado em computadores corporativos Windows de 64 bits.
- O processamento ocorrerá integralmente no computador do usuário.
- A primeira versão trabalhará com um documento ativo por janela.
- Não haverá conta de usuário, servidor, banco de dados remoto ou sincronização.
- A primeira versão deverá salvar em um novo arquivo por padrão.
- A interface será inicialmente em português do Brasil.
- Os usuários poderão receber PDFs externos; portanto, arquivos inválidos ou malformados deverão ser tratados sem derrubar o programa.
- Capturas do PDF Pro poderão ser adicionadas posteriormente em `docs/referencias/` apenas como referência de fluxo e organização visual.

---

## 4. Escopo funcional

### 4.1 Fase 1 — Fundação e visualizador

Esta é a primeira entrega obrigatória.

#### RF-001 — Inicialização

- Abrir uma janela principal com o título `HEFE PDF`.
- Não abrir uma janela de terminal junto do aplicativo empacotado.
- Exibir uma tela inicial quando nenhum documento estiver aberto.
- Oferecer as ações `Abrir PDF`, `Juntar PDFs` e `Organizar páginas` na tela inicial.

#### RF-002 — Abrir arquivos

- Abrir arquivos `.pdf` por uma caixa de seleção de arquivo.
- Aceitar arrastar e soltar um PDF na janela.
- Exibir mensagem compreensível quando o arquivo for inválido, estiver corrompido ou exigir senha.
- Não modificar o arquivo durante a abertura.

#### RF-003 — Visualização

- Renderizar o documento no painel central.
- Permitir zoom, ajustar à largura e ajustar à página.
- Permitir navegação para página anterior e seguinte.
- Permitir informar diretamente o número da página.
- Exibir página atual e total de páginas.
- Permitir rolagem contínua quando tecnicamente viável.

#### RF-004 — Miniaturas

- Exibir miniaturas das páginas no painel esquerdo.
- Destacar a página atualmente selecionada.
- Ao clicar em uma miniatura, navegar para a página correspondente.
- Gerar e carregar miniaturas sem congelar a interface.
- Usar cache limitado para evitar consumo excessivo de memória.

#### RF-005 — Atalhos básicos

- `Ctrl+O`: abrir PDF.
- `Ctrl+S`: salvar quando houver destino definido; caso contrário, abrir `Salvar como`.
- `Ctrl+Shift+S`: salvar como.
- `Ctrl+W`: fechar documento atual.
- `Ctrl+Z`: desfazer quando disponível.
- `Ctrl+Y`: refazer quando disponível.
- `Ctrl++` e `Ctrl+-`: controlar zoom.

### 4.2 Fase 2 — Organização de páginas

#### RF-101 — Seleção de páginas

- Permitir selecionar uma ou várias miniaturas.
- Aceitar seleção contínua com `Shift` e alternada com `Ctrl`.
- Exibir visualmente quais páginas estão selecionadas.

#### RF-102 — Reorganização

- Permitir reorganizar páginas arrastando suas miniaturas.
- Refletir a nova ordem no estado do documento.
- Permitir desfazer e refazer a reorganização.

#### RF-103 — Rotação

- Girar uma ou várias páginas em intervalos de 90 graus.
- Permitir giro para a esquerda e para a direita.
- Refletir a rotação nas miniaturas e na visualização.

#### RF-104 — Exclusão

- Excluir as páginas selecionadas após confirmação.
- Impedir que um documento fique sem nenhuma página.
- Permitir desfazer a exclusão antes de salvar.

#### RF-105 — Extração

- Salvar as páginas selecionadas como um novo PDF.
- Manter o documento atual aberto e inalterado após a extração.

#### RF-106 — Juntar PDFs

- Permitir selecionar dois ou mais PDFs.
- Exibir os arquivos selecionados na ordem de junção.
- Permitir alterar a ordem dos arquivos antes de gerar o resultado.
- Gerar um novo PDF sem alterar os arquivos de origem.
- Mostrar progresso quando a operação não for instantânea.

#### RF-107 — Separar PDF

- Separar todas as páginas em arquivos individuais.
- Separar por intervalo informado pelo usuário.
- Extrair apenas páginas escolhidas.
- Solicitar uma pasta de destino e usar nomes previsíveis.

#### RF-108 — Salvar

- Usar `Salvar como` por padrão na primeira gravação.
- Exibir aviso ao fechar uma sessão com alterações não salvas.
- Gravar primeiro em arquivo temporário no mesmo volume e somente publicar o resultado quando a gravação terminar corretamente.
- Nunca deixar o arquivo de destino parcialmente escrito após uma falha.

### 4.3 Fase 3 — Edição visual e anotações

Esta fase deve adicionar elementos sobre a página. Ela não inclui alterar o texto original já existente no PDF.

#### RF-201 — Caixa de texto

- Inserir uma caixa de texto em uma página.
- Permitir mover, redimensionar e excluir a caixa.
- Permitir escolher texto, tamanho, cor e alinhamento.
- Incorporar a fonte ou usar uma fonte segura e disponível no pacote.

#### RF-202 — Imagens

- Inserir imagens PNG e JPEG.
- Permitir mover, redimensionar, manter proporção e excluir.
- Preservar transparência de PNG quando a biblioteca escolhida suportar.

#### RF-203 — Assinatura visual

- Importar uma assinatura de uma imagem PNG ou JPEG.
- Permitir posicionar e redimensionar a assinatura.
- Deixar claro na interface que esta é uma assinatura visual, não uma assinatura digital com certificado.

#### RF-204 — Marcações

- Adicionar desenho à mão livre.
- Adicionar retângulo e linha.
- Adicionar destaque visual sobre uma área.
- Permitir definir cor e espessura.

#### RF-205 — Histórico

- Usar uma pilha de desfazer/refazer para alterações da sessão.
- Limpar o histórico ao fechar o documento.
- Não manter conteúdo confidencial de documentos anteriores em arquivos persistentes.

### 4.4 Fase 4 — Ferramentas adicionais

Só implementar depois que as fases anteriores estiverem estáveis.

- Converter imagens PNG/JPEG em PDF.
- Exportar páginas de PDF para PNG ou JPEG.
- Adicionar marca-d'água.
- Adicionar numeração de páginas.
- Adicionar cabeçalho e rodapé.
- Proteger um PDF com senha.
- Configurar permissões quando a biblioteca suportar isso corretamente.
- Compactar PDF com níveis simples e explicação de que o resultado depende do conteúdo.

### 4.5 Fora do escopo inicial

Não implementar na primeira versão:

- edição direta e completa do texto original do PDF;
- conversão de PDF para Word ou Excel com preservação perfeita do layout;
- OCR de documentos escaneados;
- integração direta com scanner;
- assinatura digital com certificado ICP-Brasil ou outro certificado;
- redação segura de informações confidenciais;
- criação ou edição avançada de formulários;
- PDF/A;
- armazenamento em nuvem;
- colaboração simultânea;
- atualização automática pela internet;
- telemetria ou análise de uso.

Esses recursos poderão receber documentos de especificação próprios no futuro.

---

## 5. Experiência e interface

### 5.1 Organização da janela

A interface deverá ser inspirada na organização de editores de PDF modernos, sem reproduzir fielmente um produto específico.

Estrutura desejada:

1. **Barra de título:** ícone, nome `HEFE PDF`, nome do arquivo e controles da janela.
2. **Faixa superior de ferramentas:** abas com ações agrupadas.
3. **Painel esquerdo:** miniaturas das páginas.
4. **Área central:** visualização do PDF.
5. **Painel direito contextual:** propriedades da ferramenta selecionada.
6. **Barra inferior:** página atual, total de páginas, zoom e mensagens breves de estado.

### 5.2 Abas sugeridas

- **Início:** abrir, salvar, imprimir, desfazer e refazer.
- **Páginas:** girar, excluir, extrair, reorganizar, juntar e separar.
- **Editar:** texto, imagem e assinatura visual.
- **Anotar:** desenho, destaque, formas e notas futuramente.
- **Converter:** PDF para imagem e imagem para PDF.
- **Proteger:** senha e outras funções futuras.

Não exibir botões sem função. Recursos ainda não implementados deverão ficar ocultos ou claramente marcados como indisponíveis em compilações de desenvolvimento.

### 5.3 Identidade visual inicial

- Nome exibido: `HEFE PDF`.
- Executável final: `HefePDF.exe`.
- Fonte preferencial: `Segoe UI` com alternativas nativas do sistema.
- Estilo: limpo, corporativo e moderno.
- Cantos discretamente arredondados.
- Ícones vetoriais consistentes e com licença permissiva.
- Alto contraste entre texto, fundo e controles.
- Suporte adequado à escala de tela do Windows.

Paleta provisória:

| Uso | Cor |
| --- | --- |
| Primária | `#174A7E` |
| Destaque | `#2F80ED` |
| Fundo | `#F4F7FB` |
| Superfície | `#FFFFFF` |
| Texto principal | `#1B2430` |
| Texto secundário | `#667085` |
| Sucesso | `#228B5A` |
| Alerta | `#C98200` |
| Erro | `#C83E4D` |

Criar as cores como tokens centralizados, sem espalhar valores fixos por vários arquivos. Preparar a estrutura para um tema escuro futuro, mas o tema claro é suficiente para a primeira entrega.

### 5.4 Estados obrigatórios

Toda operação relevante deverá ter estados visíveis:

- vazio;
- carregando;
- concluído;
- aviso;
- erro recuperável;
- confirmação antes de ação que descarte trabalho.

Mensagens devem explicar o problema e, quando possível, indicar como resolvê-lo. Não mostrar rastreamentos de exceção ao usuário final.

### 5.5 Acessibilidade e usabilidade

- Permitir navegação básica por teclado.
- Adicionar textos de ajuda aos botões por meio de tooltips.
- Não comunicar estados apenas pela cor.
- Manter alvos de clique confortáveis.
- Usar linguagem simples em português do Brasil.
- Confirmar exclusões e fechamento com alterações não salvas.

---

## 6. Arquitetura técnica recomendada

### 6.1 Tecnologias

- **Linguagem:** Python estável e compatível com todas as dependências escolhidas.
- **Interface:** PySide6, usando Qt Widgets.
- **Visualização:** módulos `QtPdf` e `QtPdfWidgets` do PySide6, sempre que suficientes.
- **Manipulação estrutural:** pypdf para juntar, separar, copiar, girar e reorganizar páginas.
- **Testes:** pytest e pytest-qt quando apropriado.
- **Empacotamento:** PyInstaller.
- **Otimização e segurança avançadas:** qpdf em fase posterior, somente após definir uma forma confiável de distribuição do binário e seus avisos de licença.

Evitar acoplamento direto da interface a uma biblioteca específica de PDF. Operações devem passar por serviços ou interfaces próprias para permitir troca futura do mecanismo.

### 6.2 Licenciamento

- Preferir dependências permissivas e mantidas ativamente.
- Registrar dependências e licenças em `THIRD_PARTY_NOTICES.md`.
- Manter um arquivo de lock ou versões fixadas para builds reproduzíveis.
- pypdf usa BSD-3-Clause.
- qpdf usa Apache-2.0.
- PySide6/Qt possui opções LGPL/GPL/comercial; cumprir os termos aplicáveis à forma de distribuição escolhida.
- Não utilizar PyMuPDF/MuPDF ou outra dependência AGPL em uma distribuição fechada sem autorização expressa e revisão de licença.
- Não assumir que “uso interno” elimina obrigações de licença.

Esta seção é uma exigência de engenharia e não substitui revisão jurídica quando o aplicativo for distribuído amplamente dentro da organização.

### 6.3 Estrutura sugerida

```text
hefe-pdf/
├── AGENTS.md
├── README.md
├── LICENSES.md
├── THIRD_PARTY_NOTICES.md
├── pyproject.toml
├── requirements.lock
├── src/
│   └── hefe_pdf/
│       ├── __init__.py
│       ├── __main__.py
│       ├── app.py
│       ├── config.py
│       ├── models/
│       │   ├── document_session.py
│       │   └── page_state.py
│       ├── services/
│       │   ├── pdf_document_service.py
│       │   ├── pdf_page_service.py
│       │   ├── pdf_export_service.py
│       │   └── thumbnail_service.py
│       ├── ui/
│       │   ├── main_window.py
│       │   ├── home_view.py
│       │   ├── editor_view.py
│       │   ├── dialogs/
│       │   └── widgets/
│       ├── resources/
│       │   ├── icons/
│       │   ├── styles/
│       │   └── translations/
│       └── utils/
│           ├── atomic_file.py
│           ├── logging_setup.py
│           └── paths.py
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── gui/
│   └── fixtures/
├── scripts/
│   ├── run.ps1
│   ├── test.ps1
│   └── build.ps1
├── docs/
│   ├── arquitetura.md
│   ├── decisoes.md
│   └── referencias/
└── build/
```

Adapte a estrutura se houver uma razão técnica concreta, mas preserve a separação entre interface, estado da sessão e operações de PDF.

### 6.4 Componentes principais

#### `DocumentSession`

Deverá representar o documento ativo e conter, no mínimo:

- caminho do arquivo de origem;
- nome exibido;
- indicador de alterações não salvas;
- ordem lógica das páginas;
- rotações aplicadas;
- seleção atual;
- histórico de desfazer/refazer;
- destino de salvamento, quando definido.

#### Serviços de PDF

Devem oferecer operações independentes da interface:

- abrir e validar;
- contar páginas;
- juntar;
- separar;
- extrair;
- copiar páginas;
- girar;
- salvar de forma segura.

Os serviços não devem importar widgets nem exibir caixas de diálogo.

#### Interface

A interface deve transformar ações do usuário em comandos sobre a sessão e os serviços. Erros técnicos devem ser convertidos em mensagens compreensíveis por uma camada própria.

#### Tarefas em segundo plano

Operações demoradas devem usar `QThreadPool`, `QRunnable` ou mecanismo equivalente. Atualizações visuais devem ocorrer somente na thread da interface.

---

## 7. Segurança, privacidade e confiabilidade

### 7.1 Processamento local

- Não realizar upload de arquivos.
- Não fazer chamadas HTTP.
- Não incorporar rastreadores ou telemetria.
- Não exigir conexão com internet para usar as funções principais.

### 7.2 Arquivos temporários

- Usar uma pasta privada do aplicativo dentro do diretório temporário do usuário.
- Gerar nomes imprevisíveis para arquivos temporários.
- Remover temporários ao encerrar normalmente.
- Tentar limpar temporários antigos na inicialização sem apagar arquivos fora da pasta controlada pelo aplicativo.
- Nunca usar exclusão recursiva em um caminho não validado.

### 7.3 Salvamento seguro

- Nunca gravar diretamente sobre o original durante a primeira versão.
- Gravar a saída temporária, validar se o arquivo pode ser reaberto e então publicar o destino.
- Preservar o original se qualquer etapa falhar.
- Perguntar antes de substituir um arquivo de destino já existente.

### 7.4 Logs

- Registrar data, severidade, operação e tipo do erro.
- Não registrar texto extraído, senha, conteúdo de formulário ou imagem de página.
- Evitar caminhos completos nos logs de suporte; quando necessário, registrar somente o nome do arquivo ou uma forma mascarada.
- Aplicar rotação e limite de tamanho aos logs.

### 7.5 PDFs não confiáveis

- Tratar exceções das bibliotecas ao abrir ou renderizar arquivos.
- Não executar JavaScript, anexos ou conteúdo ativo incorporado ao PDF.
- Manter dependências atualizadas e fixadas em versões testadas.
- Não tentar reparar silenciosamente um documento e sobrescrever o original.

---

## 8. Desempenho

- A janela deve permanecer utilizável enquanto miniaturas são geradas.
- Renderizar apenas páginas e miniaturas necessárias ou próximas da área visível.
- Limitar o cache de imagens por quantidade ou memória aproximada.
- Liberar objetos e imagens ao fechar o documento.
- Exibir progresso ou estado ocupado em junções, separações e exportações longas.
- Criar testes manuais com documentos de 1, 10, 100 e 300 páginas.
- Não prometer suporte irrestrito a arquivos gigantes; falhas por falta de memória devem ser tratadas com mensagem clara.

---

## 9. Tratamento de erros

Criar exceções próprias ou um modelo de erro que diferencie:

- arquivo não encontrado;
- extensão não suportada;
- PDF inválido ou corrompido;
- PDF protegido por senha;
- senha incorreta;
- falha de permissão de leitura;
- falha de permissão de gravação;
- espaço em disco insuficiente;
- destino já existente;
- operação cancelada pelo usuário;
- falha inesperada da biblioteca.

Cancelamento pelo usuário não deve ser tratado como erro crítico nem gerar uma mensagem alarmante.

---

## 10. Testes e critérios de aceite

### 10.1 Estratégia de testes

- Gerar fixtures próprias e pequenas; não versionar documentos confidenciais.
- Testar serviços de PDF sem abrir a interface.
- Testar fluxos essenciais da interface com pytest-qt quando estável.
- Testar caminhos com espaços, acentos e caracteres comuns em português.
- Testar arquivos somente leitura e pastas sem permissão de gravação quando possível.
- Testar cancelamento de caixas de diálogo.

### 10.2 Critérios da Fase 1

A Fase 1 estará concluída quando:

- o aplicativo iniciar sem erro;
- um PDF válido puder ser aberto pela caixa de diálogo;
- um PDF puder ser aberto por arrastar e soltar;
- todas as páginas puderem ser visualizadas;
- miniaturas forem exibidas e navegáveis;
- zoom e navegação funcionarem;
- abrir um arquivo inválido não encerrar o programa;
- testes automatizados relevantes estiverem passando;
- houver instruções claras para executar o projeto.

### 10.3 Critérios da Fase 2

A Fase 2 estará concluída quando:

- for possível reorganizar, girar e excluir páginas;
- for possível desfazer e refazer essas alterações;
- dois ou mais PDFs puderem ser unidos na ordem escolhida;
- páginas selecionadas puderem ser extraídas;
- um PDF puder ser separado por intervalo;
- o resultado salvo puder ser reaberto e tiver o número, a ordem e a rotação de páginas esperados;
- cancelar uma operação não modificar arquivos;
- uma falha durante o salvamento preservar o original e não deixar saída parcial;
- testes automatizados e manuais estiverem documentados e passando.

### 10.4 Critérios da Fase 3

A Fase 3 estará concluída quando:

- texto, imagem e assinatura visual puderem ser posicionados;
- os elementos puderem ser movidos, redimensionados e removidos;
- o PDF salvo preservar visualmente os elementos nas posições escolhidas;
- desfazer e refazer funcionarem;
- a interface diferenciar assinatura visual de assinatura digital;
- arquivos de teste puderem ser abertos em outro leitor de PDF.

---

## 11. Empacotamento e distribuição

### 11.1 Desenvolvimento

- Criar ambiente virtual isolado.
- Documentar a instalação de dependências.
- Oferecer `scripts/run.ps1` e `scripts/test.ps1`.
- Fixar as versões usadas no build validado.

### 11.2 Build para Windows

- Usar PyInstaller.
- Durante o desenvolvimento, preferir o modo de pasta única por facilitar diagnóstico.
- Criar build sem console para usuários finais.
- Incluir os plugins Qt necessários, estilos, ícones e avisos de licença.
- Criar `scripts/build.ps1` reproduzível.
- Manter arquivos de build gerados fora do controle de versão.

### 11.3 Instalador

O instalador é gerado após a validação do executável, por `scripts/build_installer.ps1`,
com Inno Setup 6. Ele deve:

- instalar em um diretório corporativo apropriado;
- aceitar instalação do aplicativo no Windows 11 21H2 ou superior;
- criar atalho no menu Iniciar;
- oferecer atalho na área de trabalho como opção;
- exibir nome, versão e publicador;
- permitir desinstalação;
- não exigir Python instalado;
- não alterar associação padrão de `.pdf` sem consentimento explícito.
- oferecer a instalação da impressora virtual HEFE PDF como componente marcado por
  padrão no Windows 11 21H2 ou superior;
- usar somente componentes locais do Windows, sem exigir serviço de rede, .NET ou
  pacote MSIX adicional para a impressora;
- remover a fila virtual e o receptor durante a desinstalação, sem remover impressoras
  de terceiros com o mesmo nome.

Assinatura de código do executável e do instalador é recomendada antes de uma implantação ampla, mas pode ser tratada em etapa própria.

---

## 12. Documentação obrigatória do repositório

### `README.md`

Deve conter:

- objetivo do HEFE PDF;
- recursos implementados e pendentes;
- requisitos de desenvolvimento;
- como instalar dependências;
- como executar;
- como testar;
- como gerar o build;
- limitações conhecidas;
- política de processamento local.

### `AGENTS.md`

Deve conter orientações curtas e duráveis para o Codex:

- estrutura importante do projeto;
- comandos de execução, teste e build;
- padrões de código;
- regra de não usar rede nem telemetria;
- regra de preservação do PDF original;
- exigência de testes antes de considerar uma tarefa pronta;
- regra de atualização de `THIRD_PARTY_NOTICES.md` ao adicionar dependências.

### `docs/decisoes.md`

Registrar decisões arquiteturais relevantes, incluindo alternativas rejeitadas e motivo. Não registrar discussões triviais.

---

## 13. Ordem recomendada de implementação

### Marco 0 — Preparação

1. Criar estrutura do projeto.
2. Configurar ambiente e dependências.
3. Criar `README.md`, `AGENTS.md` e avisos de licença.
4. Configurar pytest, formatação e análise estática apropriada.
5. Criar uma janela mínima e um teste de inicialização.

### Marco 1 — Visualizador

1. Tela inicial.
2. Abrir arquivo.
3. Visualizador central.
4. Navegação e zoom.
5. Miniaturas assíncronas.
6. Arrastar e soltar.
7. Mensagens de erro.
8. Testes e build de desenvolvimento.

### Marco 2 — Operações com páginas

1. Modelo de sessão.
2. Seleção múltipla.
3. Rotação.
4. Exclusão.
5. Reordenação.
6. Desfazer/refazer.
7. Extração.
8. Salvamento seguro.

### Marco 3 — Juntar e separar

1. Diálogo de junção.
2. Ordenação de arquivos.
3. Geração do PDF unido.
4. Separação e intervalos.
5. Progresso e cancelamento quando possível.
6. Testes de integridade.

### Marco 4 — Edição visual

1. Modelo de elementos sobrepostos.
2. Texto.
3. Imagem.
4. Assinatura visual.
5. Formas e desenho.
6. Exportação para PDF.

### Marco 5 — Distribuição piloto

1. Build sem console.
2. Teste em uma máquina limpa.
3. Correção de dependências ausentes.
4. Criação do instalador.
5. Implantação em poucos computadores.
6. Coleta manual de problemas sem telemetria.

---

## 14. Definição geral de pronto

Uma funcionalidade somente poderá ser considerada pronta quando:

- o comportamento descrito estiver implementado de verdade;
- os estados de sucesso, erro e cancelamento tiverem sido tratados;
- o PDF original estiver protegido contra modificações acidentais;
- houver testes automatizados quando tecnicamente razoável;
- os comandos de teste relevantes tiverem sido executados;
- não houver erro conhecido de alta gravidade no fluxo principal;
- a documentação tiver sido atualizada;
- novas dependências estiverem fixadas e listadas com suas licenças;
- o código tiver sido revisado quanto a segurança, travamentos e regressões;
- o resultado puder ser executado por outra pessoa seguindo o `README.md`.

---

## 15. Entrega esperada do Codex

Ao concluir cada marco, o Codex deverá informar:

1. resumo do que foi implementado;
2. principais arquivos criados ou alterados;
3. testes e verificações executados;
4. como iniciar o programa;
5. limitações atuais;
6. próximo marco recomendado.

Não declarar que o aplicativo está completo se apenas a interface tiver sido criada ou se as ações ainda forem simuladas.

---

## 16. Prompt curto para iniciar o projeto

Depois de colocar este arquivo na raiz de uma pasta vazia ou de um novo repositório, envie ao Codex:

```text
Leia integralmente o arquivo ESPECIFICACAO_HEFE_PDF.md e trate-o como a fonte de verdade do projeto.

Crie o projeto HEFE PDF e implemente agora o Marco 0 e o Marco 1. Primeiro inspecione o ambiente, verifique instruções existentes e apresente um plano curto. Depois implemente o código funcional, os testes e a documentação necessários. Use Python e PySide6, mantenha todo o processamento local e não use PyMuPDF/MuPDF nem dependências AGPL.

Não implemente ainda recursos das fases posteriores, exceto a estrutura mínima necessária para permitir evolução. Execute os testes e faça uma verificação final antes de encerrar. Ao final, informe como executar o aplicativo e quais limitações permanecem.
```

Quando os Marcos 0 e 1 estiverem aprovados, utilizar:

```text
Continue o projeto HEFE PDF seguindo ESPECIFICACAO_HEFE_PDF.md. Implemente o próximo marco ainda pendente, preserve o que já funciona, execute os testes relevantes e revise as alterações antes de concluir. Não avance para outro marco na mesma execução sem confirmar que todos os critérios de aceite do marco atual foram atendidos.
```

---

## 17. Informações que ainda podem ser adicionadas

Estas informações melhoram o projeto, mas não bloqueiam o início:

- quantidade aproximada de computadores;
- versões exatas do Windows utilizadas;
- política interna para instalação de programas;
- cores e logotipo da empresa;
- capturas de referência da interface do PDF Pro;
- exemplos sanitizados de PDFs usados no cotidiano;
- tamanho médio e máximo dos documentos;
- necessidade de abrir PDFs protegidos por senha;
- local preferido para logs e configurações;
- responsável pela implantação e atualização manual.

---

**Fim da especificação.**
