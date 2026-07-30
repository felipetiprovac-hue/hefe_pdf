# Estado de execução do roadmap — 27/07/2026

Este acompanhamento complementa `ROADMAP_HEFE_PDF.md` e
`ROADMAP_HEFE_PDF_COBERTURA_COMPLETA.md`.

## Decisões vigentes

- IA, resumo, tradução e PDF para Markdown inteligente estão fora do escopo.
- O produto permanece local e offline.
- Os marcos são executados um por vez e só avançam após validação.

## Marcos concluídos nesta execução

### Base de desenvolvimento — concluído

- `.venv` recriada com Python 3.14.5 do usuário atual;
- dependências instaladas a partir de `requirements-dev.lock`;
- cinco arquivos existentes normalizados pelo `ruff format`;
- lint aprovado;
- verificação de formato aprovada;
- 167 testes aprovados em 17,88 segundos.

### Build de desenvolvimento — concluído

- build PyInstaller gerado por `scripts/build.ps1`;
- executável criado em `dist/HefePDF/HefePDF.exe`;
- smoke test offscreen aprovado: o processo iniciou e permaneceu ativo;
- processo do smoke test encerrado após a verificação.

### Seletores avançados de páginas — concluído

- ação para selecionar todas as páginas;
- ação para selecionar páginas pares, considerando a numeração visível;
- ação para selecionar páginas ímpares, considerando a numeração visível;
- ação para inverter a seleção atual;
- miniaturas e `DocumentSession` permanecem sincronizados;
- teste específico de interface aprovado;
- lint, formato e 168 testes aprovados.

### Numeração intermediária — escopo concluído

- aplicação em todas, pares, ímpares e intervalo personalizado;
- intervalos inválidos bloqueiam a operação;
- formatos `1 / total` e `Documento - Pagina 1`;
- serviço recusa seleções vazias, repetidas ou fora do documento;
- publicação atômica e preservação da origem mantidas;
- 170 testes aprovados.

### Numeração intermediária — estilo concluído

- tamanho configurável entre 6 e 72 pontos;
- cor hexadecimal `#RRGGBB`;
- opacidade entre 10% e 100%;
- validação no diálogo e no serviço;
- estilo materializado na camada PDF;
- 175 testes aprovados.

### Ordenação alfabética na união — concluído

- comandos explícitos A–Z e Z–A no diálogo de união;
- comparação determinística por nome, sem dependência da localidade do sistema;
- nomes acentuados ordenados pela forma normalizada;
- arquivo selecionado preservado após a reorganização;
- ordem visual continua sendo a ordem entregue ao serviço de união;
- lint, formato e 176 testes aprovados.

### Página separadora na união — concluído

- opção desmarcada por padrão no diálogo de união;
- uma página em branco inserida somente entre documentos adjacentes;
- separador usa as dimensões da primeira página do PDF seguinte;
- progresso e cancelamento contabilizam cada separador;
- publicação atômica e preservação de todas as origens mantidas;
- lint, formato e 177 testes aprovados.

### Cabeçalho e rodapé — concluído

- textos independentes para cabeçalho e rodapé;
- alinhamento esquerdo, central ou direito para cada texto;
- escopo em todas, pares, ímpares ou intervalo personalizado;
- fontes PDF internas Helvetica, Helvetica Bold, Times e Courier;
- tamanho entre 6 e 72 pontos e cor hexadecimal configurável;
- operação executada em worker com progresso e cancelamento;
- origem preservada e resultado publicado atomicamente;
- lint, formato e 189 testes aprovados.

### Abrir resultado e pasta — concluído

- ações persistentes para abrir o último arquivo gerado e sua pasta;
- suporte aos resultados de salvar, extrair, unir, separar e converter;
- suporte a marca d'água, numeração, cabeçalho/rodapé e compactação;
- primeiro arquivo usado como referência em operações com múltiplas saídas;
- ações desativadas quando não há destino local disponível;
- arquivo ou pasta removidos tratados com mensagem simples;
- falha de associação do sistema tratada sem traceback;
- lint, formato e 191 testes aprovados.

### Rotação de 180° e seleção por orientação — concluído

- ação explícita de rotação em 180° para as páginas selecionadas;
- preview, miniaturas, salvamento e desfazer/refazer reutilizam o estado existente;
- seleção de páginas em orientação retrato ou quadrada;
- seleção de páginas em orientação paisagem;
- orientação calculada a partir da visualização atual do documento;
- seleção reflete rotações já materializadas no preview;
- lint, formato e 193 testes aprovados.

### Tela cheia — concluído

- ação na faixa Visualizar com estado marcado sincronizado;
- atalho F11 para alternar o modo;
- atalho Esc habilitado somente para sair da tela cheia;
- restauração do estado maximizado anterior;
- nenhuma alteração no documento ou na sessão;
- lint, formato e 195 testes aprovados.

### Propriedades e metadados — concluído

- consulta de nome, páginas, tamanho, versão PDF, criador e produtor;
- edição de título, autor, assunto e palavras-chave;
- campos técnicos permanecem somente para leitura;
- campos PDF não editados são preservados;
- alteração sempre gera uma nova cópia;
- origem bloqueada como destino mesmo com substituição confirmada;
- páginas e conteúdo visual preservados;
- publicação atômica após validação dos metadados gravados;
- lint, formato e 199 testes aprovados.

### Histórico de navegação — concluído

- ações Voltar e Avançar independentes de desfazer/refazer;
- atalhos Alt+Esquerda e Alt+Direita;
- nova navegação após voltar descarta a ramificação futura;
- limite de 100 páginas visitadas;
- referências inválidas removidas após alterações estruturais;
- histórico reiniciado ao abrir ou fechar um documento;
- lint, formato e 201 testes aprovados.

### Rotação temporária — concluído

- visualizador próprio para a página atual;
- comandos girar à esquerda, girar à direita e restaurar;
- renderização limitada a 1.200 pixels no maior lado;
- nenhuma escrita de arquivo temporário ou definitivo;
- ordem, rotações persistentes e seleção da sessão permanecem intactas;
- a sessão não é marcada como alterada;
- exportação e salvamento não recebem a rotação visual;
- lint, formato e 203 testes aprovados.

### Tema escuro — concluído

- paletas clara e escura definidas nos tokens centrais existentes;
- troca imediata e reversível pela faixa Visualizar;
- contraste aplicado à janela inicial, editor, controles e diálogos;
- cores claras fixas restantes substituídas por tokens compatíveis com ambos os temas;
- referências existentes a `COLORS` preservadas durante a troca;
- documento aberto, seleção, histórico e estado de alteração permanecem intactos;
- teste restaura a folha de estilos global anterior para não interferir em outros testes;
- lint, formato e 204 testes aprovados.

### Prefixo e sufixo em processamento em lote — concluído

- campos opcionais de prefixo e sufixo na separação de PDF;
- campos opcionais de prefixo e sufixo na conversão de PDF para imagens;
- nomes aplicados ao redor do nome base, preservando a numeração automática;
- caracteres incompatíveis com nomes de arquivo e valores excessivos são recusados;
- exemplos de nomes apresentados antes da confirmação;
- colisões de qualquer item do lote detectadas antes da criação do primeiro resultado;
- rollback e publicação segura já existentes preservados;
- integração da janela principal coberta para as duas operações;
- lint, formato e 218 testes aprovados.

### Seleção por intervalo e restauração de páginas excluídas — concluído

- seleção por páginas avulsas e intervalos usando numeração visível iniciada em 1;
- intervalos invertidos, repetidos, vazios ou fora do documento são recusados;
- seleção inválida preserva a seleção anterior e apresenta mensagem simples;
- ação restaura todas as páginas excluídas ao final da ordem atual;
- páginas já presentes e sua ordem relativa não são alteradas pela restauração;
- páginas restauradas ficam selecionadas para facilitar a reorganização;
- restauração participa de desfazer/refazer e da detecção de alterações;
- preview e miniaturas são reconstruídos pelo pipeline assíncrono existente;
- lint, formato e 223 testes aprovados.

### Sincronização automática do executável — concluído

- iniciador `INICIAR_HEFE_PDF.cmd` para uso diário;
- assinatura SHA-256 determinística dos arquivos que compõem o build;
- arquivos de cache e bytecode não invalidam o executável;
- estado consultável como `ATUALIZADO` ou `DESATUALIZADO`;
- versão desatualizada dispara lint, formato e suíte completa antes do build;
- build só é iniciado quando toda a qualidade é aprovada;
- assinatura é gravada junto ao executável somente após o build terminar;
- caminho rápido abre a versão atual sem repetir testes ou compilação;
- fluxo permanece inteiramente local e offline;
- 225 testes aprovados, build assinado e smoke test do executável com código 0.

## Execução dos itens high

A fila autorizada e seu andamento estão em `ROADMAP_HIGH_2026-07-27.md`. Itens
`xhigh`, `max`, IA, tradução e rede permanecem excluídos.

- marco high 1, métricas de compactação: concluído;
- marco high 2, imagens no editor: concluído com validação de PNG/JPEG, proporção,
  transparência, movimentação, redimensionamento, exclusão e falha segura;
- marco high 3, marcações: concluído com cor/espessura editáveis, destaque configurável,
  validação, seleção de desenho livre e histórico;
- marco high 4, controles do editor: concluído com clipboard em memória, duplicação,
  quatro movimentos de camada e ordem idêntica no preview/PDF;
- lint, formato e 262 testes aprovados; próximo marco: duplicar páginas.

## Auditoria final dos níveis médios

- base de desenvolvimento e smoke test do build: concluídos;
- assinatura visual: já existente e coberta em modelo, serviço e interface;
- seletores avançados: todas, pares, ímpares, intervalo, inverter e restaurar concluídos;
- união: partes médias A–Z/Z–A e separador concluídas; páginas específicas e
  marcadores permanecem `high`;
- rotação: partes médias 180° e orientação concluídas; lote geral permanece `high`;
- numeração, cabeçalho/rodapé, abertura de resultados, propriedades, histórico,
  rotação temporária, tela cheia, tema escuro e nomes em lote: concluídos;
- na linha mista “duas páginas e tela cheia”, a tela cheia `medium` está concluída e
  a visualização de duas páginas permanece `high`;
- IA e traduções continuam formalmente fora do escopo;
- não restam funcionalidades ausentes classificadas somente como `medium` ou uma
  parte `medium` separável de um item `medium/high`.

## Fila autorizada por dificuldade

O pedido atual abrange funcionalidades classificadas como `medium` ou
`medium/high`. Elas serão executadas nesta ordem, uma entrega por vez:

1. seletores avançados de páginas — concluído em 27/07/2026;
2. opções intermediárias de numeração — concluído em 27/07/2026;
3. ordenação alfabética na união — concluído em 27/07/2026;
4. página separadora na união — concluído em 27/07/2026;
5. cabeçalho e rodapé — concluído em 27/07/2026;
6. abrir arquivo e pasta do resultado — concluído em 27/07/2026;
7. rotação de 180° e seleção por orientação — concluído em 27/07/2026;
8. tela cheia — concluído em 27/07/2026;
9. propriedades e metadados — concluído em 27/07/2026;
10. histórico de navegação — concluído em 27/07/2026;
11. rotação temporária — concluído em 27/07/2026;
12. tema escuro — concluído em 27/07/2026;
13. prefixo e sufixo em processamento em lote — concluído em 27/07/2026;
14. seleção por intervalo e restauração de páginas excluídas — acrescentado pela
    auditoria final do item 2.2 do roadmap principal e concluído em 27/07/2026.

Cada item poderá ser reclassificado para `high` se a implementação atravessar UI,
estado, serviços e publicação atômica ou revelar risco não previsto.

## Próxima entrega

Nenhuma entrega `medium` ou `medium/high` separável permanece pendente. O próximo
recurso funcional exige nível `high` ou superior e uma nova priorização.
