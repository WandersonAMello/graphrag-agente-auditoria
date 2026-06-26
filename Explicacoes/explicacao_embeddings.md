# embeddings.py (O Tradutor e o Neo4j Vector Index)

## O que esse arquivo faz?
Este componente é a **camada de interação semântica** entre o nosso Agente (LLM) e o Banco de Dados.

O módulo atua transformando a *intenção da pergunta* (a abstração linguística) do usuário em cálculos numéricos compreensíveis ao Banco de Dados, delegando todo o peso computacional de varredura para a infraestrutura avançada do Neo4j.

## A estrutura interna (Os 4 Blocos de Responsabilidade)

O arquivo possui uma responsabilidade bastante especializada focada em velocidade e indexação vetorial:

### 1. Criação de Embeddings (Vetorização da Query)
A primeira ação do sistema mediante uma consulta baseada em sentido/significado (Busca Semântica) é a vetorização.
O arquivo chama a API de Embeddings (Gemini), processa a frase do usuário (Ex: *"Quais falhas de governança?"*) e extrai seu vetor (array multidimensional de 3072 posições).

### 2. Validação da Conexão e Indexação
Este bloco verifica se a comunicação cliente-servidor com o Neo4j está operante. Todos os embeddings (histórico de auditoria, problemas, etc.) são hospedados e pré-calculados permanentemente como propriedades nos Nós hospedados no servidor de banco de dados.

### 3. Busca por Similaridade (Neo4j Native Vector Search)
Onde ocorre a mágica do processamento escalável:
Em vez de cruzar arrays numéricos localmente consumindo Memória RAM, o script apenas manda a matriz gerada no passo 1 para o servidor Neo4j através do comando otimizado `db.index.vector.queryNodes()`. 

O Neo4j, por ser otimizado para operações baseadas em grafos e vetores, cruza matematicamente as posições internamente, rastreia as arestas coligadas aos achados (relacionamentos com Órgãos e Problemas) e devolve o conjunto final de dados com o respectivo **Score** (grau de similaridade cosseno).

### 4. Formatação para o Agente
Acompanhando a premissa de `graph_index.py`, este bloco final intercepta os dicionários brutos devolvidos pelo Neo4j e os processa para uma formatação textualmente amigável.
Gera um Markdown pontual, detalhando as fontes (Órgão, Arquivo, Página) e os Textos Auditados para alimentar a *Context Window* do Investigador (LLM).
