# Funcionalidades excluídas do HEFE PDF

## Decisão de produto

As funcionalidades abaixo estão fora do escopo permanente do HEFE PDF:

- resumo de documentos por inteligência artificial;
- tradução de documentos, com ou sem preservação de layout;
- modelos de inteligência artificial locais;
- integração com OpenAI, Gemini, Ollama ou outros provedores de IA;
- envio de documentos, páginas, texto ou metadados para APIs externas;
- PDF para Markdown baseado em IA ou extração inteligente.

O aplicativo deve continuar local, offline e sem processamento de documentos por
modelos de inteligência artificial.

## Prevalência

Esta decisão prevalece sobre qualquer menção a IA, resumo, tradução, modelos locais,
APIs de IA ou PDF para Markdown inteligente existente em:

- `ROADMAP_HEFE_PDF.md`;
- `ROADMAP_HEFE_PDF_COBERTURA_COMPLETA.md`;
- documentos de referência ou mapeamentos funcionais anteriores.

Esses itens não pertencem ao backlog, não devem receber nível de raciocínio, não devem
ser sugeridos como etapas futuras e não podem ser implementados sem uma nova decisão
expressa dos responsáveis pelo produto.

## Recursos que permanecem no roadmap

Continuam previstos os recursos locais que não dependem de inteligência artificial,
incluindo:

- visualização e organização de PDFs;
- edição visual;
- união, divisão, extração e conversões determinísticas;
- OCR local tradicional, caso aprovado após revisão de licença;
- proteção, assinatura, formulários, comparação e redação;
- conversões Office locais;
- processamento em lote;
- instalador e melhorias de acessibilidade.

OCR tradicional não deve ser apresentado como inteligência artificial e não autoriza
integrações externas. Ele deve usar somente ferramentas locais aprovadas e manter o
conteúdo do documento no computador do usuário.
