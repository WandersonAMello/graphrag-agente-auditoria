# Arquitetura Geral: Como as peças trabalham juntas?

Agora que entendemos os três arquivos (`agent_graphrag.py`, `embeddings.py` e `graph_index.py`), vamos ver como eles formam um time (o fluxo de uma pergunta).

## O Ecossistema GraphRAG
Pense neles como funcionários em um escritório de investigação criminal:
- **`graph_index.py`**: O cara do quadro de evidências com as linhas vermelhas (As Conexões e Entidades).
- **`embeddings.py`**: A biblioteca inteligente que consegue encontrar documentos pelo sentido deles (Busca Semântica).
- **`agent_graphrag.py`**: O Investigador Chefe (Agente / IA) que orquestra tudo e reporta ao Cliente (Você).

## Fluxo Passo a Passo: Uma Conversa com o Agente

### 1. Inicialização (Boot)
Quando você digita `uv run agent_graphrag.py`:
1. O **Investigador** acorda.
2. Ele chama o **Quadro de Evidências** (`graph_index.py`) e manda montar as conexões a partir do `.json`.
3. Ele chama a **Biblioteca** (`embeddings.py`) e manda subir todos os vetores matemáticos para a memória.
4. O Investigador senta na cadeira e fica ouvindo a interface aguardando uma pergunta.

### 2. A Pergunta do Usuário
Você (Cliente) pergunta: *"Quais as falhas do INSS sobre óbitos?"*

### 3. A Tomada de Decisão (Agent Raciocinando)
O **Investigador** recebe a pergunta e olha para as suas *Tools* (Ferramentas) listadas no script.
As "instruções" dizem a ele: *"Use a Busca Semântica PRIMEIRO!"*
Então ele "grita" para a **Biblioteca** (`embeddings.py`): *"Busque textos que tenham semântica de falha, INSS e óbito!"*

### 4. Execução da Ferramenta A
O `embeddings.py` faz os cálculos matemáticos, acha 3 Nós de Achado super relevantes e devolve para o Investigador um texto em Markdown contendo os dados.

### 5. Navegação Estrutural (O Diferencial do GraphRAG)
O **Investigador** lê aquilo, mas quer aprofundar. Ele percebe nas instruções que pode olhar as conexões diretas de um Órgão.
Ele aciona o **Quadro de Evidências** (`graph_index.py`): *"Me dê os detalhes do nó Orgao_INSS!"*.
O `graph_index.py` vai lá, pega todas as recomendações, problemas e achados interligados e envia de volta ao Agente.

### 6. Síntese e Resposta
De posse dos textos da Busca Semântica E das interligações da Busca de Grafo, o **Investigador Chefe** (LLM - Gemini) formula sua resposta final. Ele usa a gramática perfeita, segue a formatação obrigatória (`**Resposta**` e `**Trechos Relevantes**`), cita as fontes da onde obteve (páginas e relatórios) e devolve para você na tela.

---

**Resumo da Ópera:**
A genialidade dessa separação é **Modularidade**. Se amanhã você quiser trocar o motor de Inteligência Artificial para não usar mais o Google, só precisa mexer no `agent_graphrag.py` e `embeddings.py`. Se quiser mudar como o Grafo funciona, mexe só no `graph_index.py`. Cada arquivo tem sua única e exclusiva responsabilidade!
