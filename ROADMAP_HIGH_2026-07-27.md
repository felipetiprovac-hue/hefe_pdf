# Execução contínua dos itens high — 27/07/2026

Este acompanhamento complementa `ROADMAP_HEFE_PDF.md`,
`ROADMAP_HEFE_PDF_COBERTURA_COMPLETA.md` e `ROADMAP_STATUS_2026-07-27.md`.

## Limites autorizados

- executar um marco por vez e avançar automaticamente após testes, documentação e build;
- implementar somente partes classificadas como `high`;
- deixar para depois tudo que for `xhigh`, `max`, IA, resumo, tradução ou rede;
- manter processamento local/offline, publicação segura e preservação do PDF de origem;
- não adicionar dependência sem versão fixa, revisão de licença, lock e avisos.

Itens mistos são decompostos. ZIP, fila geral de tarefas, pausa/continuação,
perspectiva avançada, scanner/webcam, OCR, conversões Office editáveis, certificados,
redação e comparação permanecem fora desta execução.

## Fila high

1. métricas de compactação e tratamento sem redução — **concluído**;
2. validar e estabilizar imagens no editor — **concluído**;
3. estabilizar formas, destaque e desenho livre — **concluído**;
4. controles comuns: copiar, colar, duplicar, camadas e `Delete` — **concluído**;
5. duplicar páginas;
6. inserir páginas em branco;
7. importar páginas de outro PDF;
8. escolher páginas específicas por arquivo na união;
9. criar marcadores por documento na união;
10. separar por quantidade fixa de páginas;
11. separar por tamanho aproximado;
12. separar usando marcadores existentes;
13. extração avançada por intervalos e múltiplas saídas;
14. histórico de operações da sessão, somente em memória;
15. repetição segura de operações concluídas;
16. estrutura configurável de pastas de saída;
17. relatório final para operações com múltiplas saídas;
18. marca-d'água com imagem, repetição, rotação e predefinições;
19. imagens para PDF com papel, margens e formatos ampliados;
20. PDF para imagens com TIFF, resolução e fundo;
21. extração de imagens incorporadas;
22. PDF para PowerPoint composto por imagens;
23. desbloqueio autorizado com senha conhecida;
24. recorte visual e por margens numéricas;
25. digitalização básica a partir de fotos locais;
26. assinatura visual desenhada/digitada, data e iniciais;
27. visualização de duas páginas;
28. visualização de marcadores;
29. pesquisa, seleção e cópia de texto;
30. impressão;
31. comentários locais;
32. abas e múltiplos documentos;
33. rotação em lote de documentos;
34. instalador Windows, atalhos e desinstalador;
35. tentar novamente após falhas recuperáveis;
36. limpeza ampliada de temporários;
37. validação de acentos e caminhos longos;
38. validação de extensão e assinatura interna dos arquivos;
39. limitação de acesso às pastas escolhidas;
40. acessibilidade ampliada.

Cada item pode ser movido para “depois” se a implementação concreta revelar
complexidade `xhigh`, risco de segurança/licença não resolvido ou dependência de um
recurso excluído.

## Marco 1 — métricas de compactação

- tamanho original e tamanho candidato medidos pelo serviço;
- resultado informa bytes economizados e percentual de redução;
- cópia é publicada somente quando fica menor que a origem;
- quando não há redução, nenhum arquivo novo é criado;
- destino anterior permanece intacto mesmo com substituição autorizada;
- interface mostra métricas legíveis e informa que o documento já está otimizado;
- origem e publicação atômica permanecem preservadas;
- runner de testes isolado de atalhos temporários globais do Windows;
- lint, formato e 228 testes aprovados.

## Marco 2 — imagens no editor

- PNG e JPEG são decodificados e validados antes de alterar a sessão;
- imagem inexistente, removida ou corrompida gera mensagem simples e não é ignorada;
- dimensões reais definem o tamanho inicial sem deformação;
- redimensionamento pelo controle visual mantém a proporção original;
- movimentação, seleção, exclusão por `Delete` e desfazer/refazer permanecem integrados;
- transparência de PNG é preservada na camada publicada do PDF;
- falha da imagem durante preview ou salvamento não publica uma saída parcial;
- nenhum conteúdo da imagem ou caminho completo entra nos logs;
- nenhuma dependência nova foi adicionada;
- origem e publicação atômica permanecem preservadas;
- lint, formato e 242 testes aprovados.

## Marco 3 — formas, destaque e desenho livre

- retângulo, linha, destaque e desenho livre preservam cor e espessura configuradas;
- o destaque deixou de usar amarelo fixo e respeita a cor escolhida no preview e no PDF;
- marcações selecionadas podem ter cor e espessura alteradas pela faixa de controles;
- alteração de estilo participa de desfazer/refazer;
- cores são normalizadas para `#RRGGBB` e valores inválidos são recusados;
- espessuras e pontos não finitos são recusados sem poluir o histórico;
- desenho livre selecionado recebe retorno visual sem oferecer redimensionamento falso;
- opacidade do destaque é materializada na camada PDF;
- exclusão, publicação atômica e preservação da origem permanecem integradas;
- nenhuma dependência nova foi adicionada;
- lint, formato e 255 testes aprovados.

## Marco 4 — controles comuns e camadas

- copiar e colar elementos visuais usando clipboard somente em memória;
- clipboard é limpo ao fechar o documento e nunca é persistido;
- colagem na página atual cria identificador novo e deslocamento visível;
- duplicação preserva conteúdo e estilo, também com deslocamento;
- comandos para avançar/recuar uma camada e enviar ao topo/fundo;
- ordem de camadas participa de desfazer/refazer e da detecção de alterações;
- preview e PDF salvo usam a mesma ordem, inclusive entre tipos diferentes;
- `Delete` e o botão de exclusão permanecem disponíveis para o elemento selecionado;
- atalhos `Ctrl+C`, `Ctrl+V` e `Ctrl+D` registrados;
- origem, publicação atômica e privacidade permanecem preservadas;
- nenhuma dependência nova foi adicionada;
- lint, formato e 262 testes aprovados.

## Próximo marco

Duplicar páginas.
