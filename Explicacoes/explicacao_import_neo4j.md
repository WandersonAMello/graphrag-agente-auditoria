# import_neo4j.py (O Construtor do Banco de Dados)

## O que esse arquivo faz?
Este é o script responsável pela **Ingestão de Dados**. Ele atua como a ponte entre o processamento offline (o seu pipeline gerador de dados) e a infraestrutura permanente (Neo4j).

Em vez de reconstruir o grafo na memória toda vez que o Agente for rodar, você executa este script **apenas uma vez** (ou sempre que tiver novos dados da CGU). Ele pega todos os relatórios, formata de acordo com as regras de grafos e salva fisicamente no banco de dados.

## A estrutura interna (Os Passos da Ingestão)

O script executa um fluxo linear e muito bem definido para garantir que o seu banco esteja sempre com as métricas mais atuais:

### 1. Limpeza e Conexão Inicial
- Utilizando as credenciais do seu arquivo `.env`, o script entra no Neo4j.
- **`MATCH (n) DETACH DELETE n`**: Ele apaga qualquer dado anterior do banco. Isso garante que não haverá duplicatas se você rodar o script de importação duas vezes.

### 2. Cruzamento de Dados (Estrutural e Semântico)
Ele abre e consolida dois arquivos importantes criados previamente:
1. O JSON Estrutural (`graphrag_resultado.json`): Traz as análises matemáticas dos órgãos (como **Centralidade de Intermediação** e **Comunidades**).
2. O JSON de Achados (`resultado_entidades_final_embeddings_cache.json`): Traz todos os textos reais da auditoria, além das famosas traduções numéricas da Inteligência Artificial (os **Embeddings** do Gemini).

### 3. Criação de Nós e Arestas (Linguagem Cypher)
Ele varre a lista de dados e escreve consultas rápidas no Neo4j (`MERGE`) para desenhar as "bolinhas" e as "setas" da rede:
- **`Achado`**: Guarda o texto bruto, a evidência extraída e o vetor (Embedding) invisível acoplado a ele.
- **`Orgao`**, **`Problema`**, **`Recomendacao`**, **`Documento`**: Cada uma dessas entidades ganha seu próprio nó e se conecta automaticamente ao Achado correspondente (ex: `(Achado)-[:CONSTATADO_EM]->(Orgao)`).

### 4. Indexação Vetorial Nativa
No último passo, ele envia o comando `CREATE VECTOR INDEX`. 
Isso avisa ao Neo4j: *"Fique atento a essa propriedade chamada Embedding. Crie uma via expressa matemática de 3072 dimensões (Cosine Similarity) para ela"*. 

É esse passo que garante que o `embeddings.py` consiga responder perguntas buscando o significado das frases em nanossegundos mais tarde.
