# Entendendo o `agent_graphrag.py` (O Cérebro do Agente)

Este arquivo é o **maestro** da orquestração do nosso sistema. Ele não manipula dados diretamente nem constrói o grafo, mas é o responsável por inicializar a Inteligência Artificial e conectar todas as peças para que você consiga conversar com os dados.

## Principais Responsabilidades:

### 1. Inicialização da IA (Modelos)
A função `get_model()` (ou a parte que lida com as chaves de API) decide qual "cérebro" a Inteligência Artificial vai usar. Ele procura por chaves do **Gemini** ou do **OpenRouter** (usado para rotear chamadas para modelos potentes como o *gemini-2.5-flash*).

### 2. Definição das Ferramentas (Tools)
Você verá dentro deste arquivo várias funções empacotadas (como `busca_semantica_grafo`, `consultar_subgrafo_local`, etc.). Elas são **"wrappers"** (envelopes).
O LLM (ChatGPT/Gemini) sozinho não sabe acessar nosso banco de dados. Nós damos a ele essas ferramentas com **descrições muito detalhadas** (docstrings). O Agente lê a docstring e entende: *"Ah, se o usuário perguntar sobre as estatísticas do grafo, eu devo executar a função `obter_estatisticas_grafo`"*. 

Essas funções de envelope simplesmente repassam a ordem para quem realmente faz o trabalho pesado: `graph_index.py` e `embeddings.py`.

### 3. O Agente (Agno / AgentOS)
A criação do objeto `Agent(model=model, tools=[...], instructions=[...])` é o coração do script. Aqui definimos:
- A **Persona**: "Você é o Agente GraphRAG..."
- As **Diretrizes**: A ordem rigorosa que a IA deve seguir ao pesquisar.
- A **Memória**: O uso do `SqliteDb` garante que o Agente lembre do que vocês conversaram há 10 minutos (sessão de chat contínua).

### 4. Interface (GUI / CLI)
Por fim, ele cuida de exibir o terminal interativo (`cli_chat`) ou a interface web bonita no navegador (`Playground`), servindo como a ponte direta entre você e o código.
