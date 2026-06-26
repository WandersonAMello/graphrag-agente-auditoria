# agent_graphrag.py (O Investigador Chefe e Orquestrador)

## O que esse arquivo faz?
Ele é o "Maestro" do nosso projeto. O agente não processa matrizes matemáticas nem escreve nativamente queries Cypher para o Neo4j — ele simplesmente decide **qual ferramenta usar** e **como correlacionar os dados** que retornam delas. Ele usa o framework Agno e o motor de linguagem LLM (Gemini) para conduzir as análises inteligentes no topo da infraestrutura.

## A estrutura interna (Os 3 Blocos de Responsabilidade)

O script principal do seu terminal passa pelas seguintes fases arquiteturais:

### 1. Inicialização (Boot e Integração)
Logo ao iniciar, ele coordena a integração dos submódulos:
- *GraphRAGIndex*: Recebe os dados de acesso e estabelece o pool de conexões operantes com o Neo4j.
- *EmbeddingIndex*: Valida as credenciais LLM para indexação semântica e assegura a prontidão do Vector Search no banco de dados.

O boot é efetuado em ordem de grandeza de milissegundos.

### 2. A Tomada de Decisão (Agent Raciocinando e Tools)
Aqui é onde o Agente recebe suas "super habilidades" de investigação autônoma.
Temos várias funções Python declaradas que são envelopadas (wrapped) no agente como *Tools* (Ferramentas). Elas são os gatilhos diretos para as rotinas otimizadas de chamadas de banco (Cypher).
- `busca_semantica_grafo`
- `obter_todos_achados_por_programa`
- `consultar_subgrafo_local`
- `obter_metricas_de_rede`

O Modelo LLM realiza uma leitura dinâmica do nome da ferramenta e seu _docstring_ (comentário em Python informando a descrição da ferramenta). **A IA utiliza um raciocínio lógico interno determinando qual a ferramenta ideal para cada nuance investigativa.**

### 3. Síntese e Resposta (Cérebro do Agente)
A etapa de consolidação final, onde instanciamos a classe `Agent(model=model, tools=[...], instructions=[...])`.
As instruções (prompt) servem como a governança e as restrições comportamentais do agente.
Nós orientamos o modelo a:
1. Priorizar buscas semânticas nativas.
2. Escalonar para análises topológicas (exploração do grafo) ao buscar correlações indiretas.
3. Repelir e invalidar de forma ativa qualquer resposta que não possua respaldo na base (Alucinação Zero).
4. Padronizar a entrega de informações sob uma rubrica corporativa/auditorial: iniciando com um **Resumo Sintético** e listando rigorosamente os **Trechos Relevantes**, identificando a fonte probatória (página e documento) que originou a conclusão.
