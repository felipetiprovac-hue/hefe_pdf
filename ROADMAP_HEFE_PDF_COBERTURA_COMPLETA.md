# Cobertura completa do roadmap HEFE PDF

Este arquivo complementa `ROADMAP_HEFE_PDF.md` e garante que todas as áreas do
mapeamento funcional ampliado estejam registradas. A fonte de verdade continua sendo
`ESPECIFICACAO_HEFE_PDF.md`; recursos de rede continuam condicionados a uma mudança
formal das regras do projeto.

Legenda: **Atual** já existe; **Parcial** possui uma base incompleta; **Futuro** ainda
precisa ser implementado; **Condicionado** depende de autorização e nova especificação.

## 1. Fluxo comum

| Funcionalidade | Estado | Sol |
| --- | --- | --- |
| Diálogo, arrastar e soltar e múltiplos arquivos | Parcial | `medium`/`high` |
| Validação, prévia e opções | Parcial | `high` |
| Progresso, cancelamento e tentar novamente | Parcial | `high` |
| Salvar como e confirmação de substituição | Atual | manutenção |
| Abrir resultado e pasta | Atual | `medium` |
| Histórico da sessão | Futuro | `high` |
| Limpeza de temporários | Atual/parcial | `high` |
| Acentos e caminhos longos | Parcial; validar | `high` |
| PDF protegido e solicitação de senha | Parcial | `high` |

## 2. Organização

| Ferramenta | Pendências | Sol |
| --- | --- | --- |
| Juntar | A–Z/Z–A, páginas específicas, separador e marcadores | `medium`/`high` |
| Dividir | intervalos fixos, quantidade, tamanho, marcadores e ZIP | `high`/`xhigh` |
| Remover | Pares, ímpares, intervalo, inverter e restaurar concluídos | `medium` |
| Extrair | intervalos, múltiplas saídas, reorganizar, duplicar e ZIP | `high` |
| Organizar | duplicar, importar outro PDF e página em branco | `high` |
| Digitalizar | fotos, webcam, scanner, papel, filtros e perspectiva | `high`/`xhigh` |
| Conexão móvel por QR Code | Condicionado a rede local | `xhigh` |

## 3. Otimização

| Ferramenta | Estado | Sol |
| --- | --- | --- |
| Compressão com métricas e tratamento quando não reduz | Atual | `high` |
| Reparar PDF e relatório de recuperação | Futuro | `xhigh` |
| OCR, idiomas, correções, PDF pesquisável e TXT | Futuro | `xhigh` |

## 4. Conversão para PDF

| Ferramenta | Estado | Sol |
| --- | --- | --- |
| JPG/JPEG/PNG/BMP/TIFF/WEBP, papel e margens | Parcial | `high` |
| Word/DOCX/ODT/RTF | Futuro | `xhigh` |
| PowerPoint/PPTX/ODP | Futuro | `xhigh` |
| Excel/XLSX/ODS/CSV | Futuro | `xhigh` |
| Arquivo ou pasta HTML local | Futuro | `xhigh` |
| URL remota para PDF | Condicionado pela política offline | `xhigh` |

## 5. Conversão a partir de PDF

| Ferramenta | Estado | Sol |
| --- | --- | --- |
| PNG/JPEG/TIFF, resolução, seleção, fundo e ZIP | Parcial | `high` |
| Extrair imagens incorporadas | Futuro | `high` |
| PDF para Word editável | Futuro | `xhigh`/`max` |
| PDF para PowerPoint em imagem | Futuro | `high` |
| PDF para PowerPoint editável | Futuro | `max` |
| PDF para Excel/tabelas | Futuro | `xhigh` |
| PDF/A e validação de conformidade | Futuro | `xhigh` |

## 6. Edição

| Ferramenta | Pendências | Sol |
| --- | --- | --- |
| Girar | 180° e retrato/paisagem atuais; lote pendente | `medium`/`high` |
| Numeração | Intervalos, pares/ímpares, fonte, cor e formatos atuais | `medium` |
| Marca-d'água | imagem, repetição, rotação, camadas e predefinições | `high` |
| Recortar | área visual e margens automáticas/numéricas | `high` |
| Imagem no editor | PNG/JPEG, proporção, transparência, mover, redimensionar e excluir atuais | Atual |
| Marcações | retângulo, linha, destaque, desenho livre, cor e espessura atuais | Atual |
| Editor básico | copiar/colar, duplicar, camadas e exclusão atuais; links pendentes | `high` |
| Substituição visual de texto existente | Futuro | `xhigh` |
| Edição real dos objetos de texto | Futuro | `max` |
| Formulários: preencher, detectar, criar e editar | Futuro | `xhigh` |

## 7. Segurança, assinatura e comparação

| Ferramenta | Estado | Sol |
| --- | --- | --- |
| Desbloquear com senha conhecida, sem força bruta | Futuro | `high` |
| Proteger com senha, criptografia e permissões | Futuro | `xhigh` |
| Assinatura visual desenhada/digitada, data e iniciais | Parcial | `high` |
| Assinatura PFX/P12 e validação | Futuro | `max` |
| Solicitação de assinaturas e auditoria externa | Condicionado | `max` |
| Redação permanente com verificação | Futuro | `max` |
| Comparação textual, visual, sincronizada e relatórios | Futuro | `xhigh` |

## 8. Visualizador

| Funcionalidade | Estado | Sol |
| --- | --- | --- |
| Abas e múltiplos documentos | Futuro | `high` |
| Duas páginas futura; tela cheia atual | Parcial | `high`/`medium` |
| Marcadores | Futuro | `high` |
| Pesquisa, seleção e cópia de texto | Futuro | `high` |
| Impressão | Futuro | `high` |
| Propriedades e metadados | Atual | `medium` |
| Anexos | Futuro | `xhigh` |
| Comentários | Futuro | `high` |
| Histórico de navegação | Atual | `medium` |
| Rotação temporária | Atual | `medium` |
| Tema escuro | Atual | `medium` |

## 9. Lote e tarefas

| Funcionalidade | Estado | Sol |
| --- | --- | --- |
| Fila e estados das tarefas | Futuro | `xhigh` |
| Pausar e continuar | Futuro | `xhigh` |
| Cancelar | Parcial | `high` |
| Repetir operação | Futuro | `high` |
| Pasta de saída e estrutura de pastas | Parcial | `high` |
| Prefixo e sufixo | Atual em separar PDF e PDF para imagens | `medium` |
| Relatório final de erros | Futuro | `high` |

## 10. IA e extração inteligente

APIs externas permanecem condicionadas a mudança formal da política offline. Um modelo
local pode ser avaliado em especificação separada.

| Ferramenta | Estado | Sol para desenvolver |
| --- | --- | --- |
| Resumo por seção/página, tópicos, decisões e tarefas | Condicionado | `high` |
| Tradução somente texto | Condicionado/local futuro | `high` |
| Tradução preservando layout | Condicionado | `max` |
| Markdown com tabelas, links, imagens, código e notas | Futuro local | `xhigh` |

## 11. Distribuição e qualidade

| Funcionalidade | Estado | Sol |
| --- | --- | --- |
| Instalador, atalhos e desinstalador | Futuro | `high` |
| Testes unitários, integração e GUI | Atual; ampliar | `medium`/`high` |
| Dependências fixadas e licenças | Atual; manter | `high` |
| Limitar acesso a pastas | Parcial | `high` |
| Validar extensão e assinatura interna | Parcial | `high` |
| Bloquear macros Office | Futuro | `xhigh` |
| Acessibilidade completa | Parcial | `high` |

## 12. Ordem consolidada

1. Recuperar ambiente, executar os 149 testes e atualizar a documentação.
2. Estabilizar imagem, assinatura visual, formas, desenho e controles do editor.
3. Completar organização, união, divisão, extração e camadas.
4. Criar histórico, fila, lote, abertura de resultados e instalador.
5. Ampliar o visualizador com pesquisa, texto, impressão, marcadores e abas.
6. Implementar senha, recorte, digitalização, OCR e conversões Office locais.
7. Implementar conversões avançadas, HTML local, PDF/A e imagens incorporadas.
8. Desenvolver comparação, formulários, reparo, redação e certificados.
9. Avaliar Word/PowerPoint editáveis, Markdown e IA local.
10. Considerar recursos externos somente após revisão formal de política e segurança.
