# Roadmap evolutivo do HEFE PDF

Este documento transforma o mapeamento funcional ampliado em uma sequência executável
para o projeto atual. A fonte de verdade continua sendo `ESPECIFICACAO_HEFE_PDF.md`.
Quando houver conflito, a especificação e o `AGENTS.md` prevalecem.

## 1. Como usar este roadmap

- Implementar somente uma entrega por execução.
- Não avançar enquanto os critérios de aceite e os testes da entrega atual não passarem.
- Preservar o processamento local e offline.
- Nunca sobrescrever o PDF de origem.
- Manter interface, sessão e serviços de PDF desacoplados.
- Atualizar documentação e testes junto com cada funcionalidade.
- Dependências novas exigem versão fixada, revisão de licença, lock e
  `THIRD_PARTY_NOTICES.md`.

## 2. Escala recomendada para GPT-5.6 Sol

Os níveis abaixo indicam esforço de raciocínio, e não qualidade do código ou prioridade.

| Nível | Quando usar no HEFE PDF |
| --- | --- |
| `none` | Alteração totalmente mecânica e já especificada; raramente recomendado para implementar |
| `low` | Documentação, textos, pequenos estilos, renomeações e testes simples |
| `medium` | Funcionalidade isolada com padrão já existente e poucos arquivos |
| `high` | Serviço novo, fluxo assíncrono, persistência segura ou mudança em várias camadas |
| `xhigh` | Algoritmo difícil, segurança documental, interoperabilidade ou depuração complexa |
| `max` | Excepcional: decisão crítica e ambígua de segurança/licença ou falha resistente após tentativas anteriores |

Regra prática: começar no menor nível indicado. Aumentar um nível somente quando a
tentativa anterior revelar complexidade real, critérios conflitantes ou falhas difíceis
de diagnosticar.

## 3. Estado de partida

O programa já possui:

- visualizador, miniaturas, zoom e navegação;
- seleção, reorganização, giro, exclusão, extração e desfazer/refazer;
- união e separação;
- imagem para PDF e PDF para PNG/JPEG;
- marca-d'água textual, numeração e compactação;
- edição visual com texto e estruturas para imagens, assinatura, formas e desenho;
- workers, progresso, cancelamento cooperativo e salvamento atômico;
- build portátil com PyInstaller.

Antes de ampliar o produto, é necessário restabelecer a validação automatizada. O
ambiente virtual atual referencia uma instalação de Python que não existe neste
computador.

---

## Etapa 0 — Recuperar uma base verificável

### 0.1 Recriar o ambiente e executar a qualidade

- Recriar `.venv` com uma versão suportada do Python.
- Instalar `requirements-dev.lock`.
- Executar lint, formato e todos os testes.
- Corrigir apenas falhas reais do código atual.

**Sol:** `medium`  
**Dificuldade:** baixa/média  
**Aceite:** `scripts/test.ps1` termina sem erros.

### 0.2 Sincronizar documentação e implementação

- Atualizar o README para refletir imagens, assinatura visual, formas e desenho.
- Registrar claramente o que está pronto, parcial e ausente.
- Revisar os marcos declarados e a versão do pacote.

**Sol:** `low`  
**Dificuldade:** baixa  
**Aceite:** README não promete recurso inexistente nem chama recurso pronto de futuro.

### 0.3 Smoke test do build

- Gerar o build de desenvolvimento.
- Abrir o executável sem console.
- Testar abertura, edição simples e salvamento de um PDF sintético.

**Sol:** `medium`  
**Dificuldade:** média  
**Aceite:** executável abre e conclui o fluxo básico sem alterar a origem.

---

## Etapa 1 — Concluir e estabilizar o editor visual

Executar cada item abaixo como uma entrega separada.

### 1.1 Imagens no editor

- Validar inserção de PNG/JPEG.
- Mover, redimensionar, manter proporção e excluir.
- Confirmar transparência de PNG quando suportada.
- Cobrir modelo, preview, salvamento e desfazer/refazer com testes.

**Sol:** `high`  
**Dificuldade:** média/alta

### 1.2 Assinatura visual

- Reutilizar o fluxo de imagem com experiência própria.
- Permitir posicionamento e redimensionamento.
- Informar que não é assinatura digital certificada.

**Sol:** `medium`  
**Dificuldade:** média

### 1.3 Formas e marcações

- Estabilizar retângulo, linha, destaque e desenho livre.
- Permitir cor, espessura, movimentação, redimensionamento e exclusão.
- Validar a materialização no PDF.

**Sol:** `high`  
**Dificuldade:** média/alta

### 1.4 Controles comuns de elementos

- Seleção consistente.
- Copiar, colar e duplicar.
- Ordem de camada.
- Tecla `Delete`.
- Desfazer/refazer para todas as operações.

**Sol:** `high`  
**Dificuldade:** alta

**Aceite da Etapa 1:** todos os elementos aparecem no preview e no PDF salvo; fechar sem
salvar pede confirmação; origem permanece intacta; testes de modelo, serviço e GUI passam.

---

## Etapa 2 — Fechar lacunas do núcleo funcional

### 2.1 Duplicar e inserir página em branco

- Duplicar páginas selecionadas.
- Inserir página em branco antes/depois da seleção.
- Integrar com ordem, seleção e histórico.

**Sol:** `high`  
**Dificuldade:** média/alta

### 2.2 Seletores avançados

- Selecionar pares, ímpares e intervalos.
- Inverter seleção.
- Restaurar todas as páginas antes de salvar.

**Estado:** concluído em 27/07/2026 — ações Todas, Pares, Ímpares, Intervalo e
Inverter implementadas e validadas. A restauração adiciona ao final da ordem atual
todas as páginas excluídas e participa de desfazer/refazer.

**Sol:** `medium`  
**Dificuldade:** média

### 2.3 União avançada, em entregas independentes

1. ordenação alfabética e inversa — `low`;
2. páginas específicas por arquivo — `high`;
3. página separadora — `medium`;
4. marcador por documento original — `high`.

**Dificuldade:** baixa a alta

### 2.4 Separação e extração avançadas

- Um PDF por intervalo.
- Um único PDF reunindo intervalos.
- ZIP opcional.
- Prefixos previsíveis e seguros.

**Sol:** `high`  
**Dificuldade:** média/alta

### 2.5 Cabeçalho e rodapé

- Texto, posição, intervalo de páginas, fonte, tamanho e cor.
- Reutilizar o pipeline de camadas textuais.

**Sol:** `medium`  
**Dificuldade:** média

**Aceite da Etapa 2:** todas as operações têm validação, progresso quando necessário,
cancelamento antes do commit e publicação segura.

---

## Etapa 3 — Experiência operacional e distribuição

### 3.1 Abrir resultado e pasta

- Ação para abrir o arquivo gerado.
- Ação para abrir a pasta do resultado.
- Tratar arquivo removido ou associação inexistente.

**Sol:** `medium`  
**Dificuldade:** baixa/média

### 3.2 Histórico da sessão

- Lista somente em memória com operação, estado, horário e resultados.
- Não registrar conteúdo, senhas nem caminhos completos em logs.

**Sol:** `high`  
**Dificuldade:** média/alta

### 3.3 Sistema geral de tarefas

- Estados `queued`, `running`, `completed`, `failed` e `cancelled`.
- Fila, cancelamento, repetição e relatório de erros.
- Pausa/continuação somente onde houver semântica segura.

**Sol:** `xhigh`  
**Dificuldade:** alta

### 3.4 Processamento em lote

- Pasta de saída.
- Sufixo e prefixo.
- Detecção antecipada de colisões.
- Relatório final.

**Sol:** `high`  
**Dificuldade:** alta

### 3.5 Instalador Windows

- Escolher tecnologia de instalador.
- Incluir licenças, atalhos e desinstalador.
- Validar em Windows 10 e 11 limpos.

**Sol:** `high`  
**Dificuldade:** alta

**Aceite da Etapa 3:** instalação, execução, atualização manual e remoção são
reproduzíveis e documentadas.

---

## Etapa 4 — Recursos profissionais locais

Cada recurso exige especificação própria antes da implementação.

### 4.1 Proteger PDF com senha

**Sol:** `xhigh`  
**Dificuldade:** alta  
**Motivo:** criptografia, compatibilidade, senhas e permissões.

### 4.2 Desbloqueio autorizado

**Sol:** `high`  
**Dificuldade:** média/alta  
**Limite:** nunca descobrir senha nem executar força bruta.

### 4.3 Recorte visual

**Sol:** `high`  
**Dificuldade:** alta

### 4.4 Digitalização por imagens

- Importar imagens, corrigir orientação e perspectiva e gerar PDF.
- Scanner/webcam ficam em entregas posteriores.

**Sol:** `high`  
**Dificuldade:** alta

### 4.5 OCR local

- Primeiro, prova de conceito com PDFs sintéticos.
- Depois, idioma, rotação, inclinação e PDF pesquisável.
- Revisar licenças e distribuição do Tesseract/OCRmyPDF.

**Sol:** `xhigh`  
**Dificuldade:** muito alta

### 4.6 Conversões Office para PDF

- Word, PowerPoint e Excel em entregas separadas.
- Priorizar LibreOffice headless local.
- Bloquear macros e documentar diferenças de layout.

**Sol:** `xhigh`  
**Dificuldade:** alta/muito alta

---

## Etapa 5 — Recursos avançados

### 5.1 Comparar PDFs

Começar com visualização lado a lado e sobreposição. Comparação semântica de texto e
relatórios entram depois.

**Sol:** `xhigh`  
**Dificuldade:** muito alta

### 5.2 Reparar PDF

Exige ferramenta externa, estratégias graduais e relatório honesto de recuperação.

**Sol:** `xhigh`  
**Dificuldade:** muito alta

### 5.3 PDF/A

Exige conversão, validação com veraPDF, fontes, cores e relatório de conformidade.

**Sol:** `xhigh`  
**Dificuldade:** muito alta

### 5.4 Formulários

Separar em preenchimento de formulários existentes e criação/edição de campos.

**Sol:** `xhigh`  
**Dificuldade:** muito alta

### 5.5 Redação permanente

Não pode ser apenas um retângulo preto. Deve remover o conteúdo e verificar que ele
não continua pesquisável, copiável ou recuperável.

**Sol:** `max` para projeto e revisão de segurança; `xhigh` para implementações
isoladas já especificadas.  
**Dificuldade:** crítica

### 5.6 Assinatura digital com certificado

Exige especificação jurídica/técnica, armazenamento seguro de segredos e validação de
interoperabilidade.

**Sol:** `max` para arquitetura e revisão; `xhigh` para subtarefas delimitadas.  
**Dificuldade:** crítica

---

## Etapa 6 — Recursos experimentais e IA

Esta etapa conflita com a regra atual de não realizar chamadas de rede. Só poderá
começar após alteração formal da especificação. A alternativa compatível é usar um
modelo local, explicitamente instalado e administrado pela empresa.

### 6.1 Extração estruturada e PDF para Markdown

**Sol:** `xhigh`  
**Dificuldade:** muito alta

### 6.2 Resumo com modelo local

**Sol para desenvolver:** `high`  
**Dificuldade do produto:** alta

### 6.3 Tradução somente texto

**Sol:** `high`  
**Dificuldade:** alta

### 6.4 Tradução preservando layout

**Sol:** `max` para arquitetura/avaliação; `xhigh` para módulos delimitados.  
**Dificuldade:** crítica

### 6.5 APIs externas

Somente após autorização explícita, política de privacidade, confirmação do usuário,
controles administrativos e revisão de segurança. Nunca enviar documentos
automaticamente.

---

## 4. Modelo de pedido para cada entrega

```text
Continue o HEFE PDF seguindo AGENTS.md, ESPECIFICACAO_HEFE_PDF.md e
ROADMAP_HEFE_PDF.md.

Implemente somente a entrega [identificador e nome]. Não avance para a próxima.
Preserve o comportamento existente, o processamento offline e o PDF de origem.
Antes de alterar, inspecione o estado atual e os testes relacionados.

Critérios de aceite:
- [critério 1]
- [critério 2]
- [critério 3]

Execute lint, formato e testes relevantes. Não declare a entrega pronta sem
validação real. Ao concluir, informe arquivos alterados, testes executados,
limitações e próximo item recomendado.
```

## 5. Regra para aumentar o nível do Sol

Subir de `low` para `medium`, de `medium` para `high` ou de `high` para `xhigh` quando:

- a mudança atravessar UI, modelo e serviço;
- houver concorrência, cancelamento ou rollback;
- uma falha puder corromper ou expor documentos;
- bibliotecas divergirem sobre coordenadas, fontes ou estrutura do PDF;
- os testes passarem isoladamente, mas o fluxo integrado falhar;
- houver mais de uma solução válida com consequências arquiteturais relevantes.

Usar `max` somente quando uma tarefa crítica continuar ambígua após investigação ou
exigir revisão profunda de segurança, licenciamento ou interoperabilidade.
