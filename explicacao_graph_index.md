# graph_index.py (O Pesquisador de Arquivos e Neo4j)

## O que esse arquivo faz?
Este módulo atua como o **cliente de comunicação com o Neo4j**. 

Sua única responsabilidade é traduzir as perguntas estruturais do Agente em queries nativas **Cypher** (a linguagem de consultas do Neo4j), enviar o comando para o banco de dados e formatar o retorno (Nós e Relacionamentos) em textos estruturados (Markdown) para a Inteligência Artificial ler e analisar.

## A estrutura interna (Os 3 Blocos de Responsabilidade)

O arquivo é organizado em 3 áreas de responsabilidade principais:

### 1. Conexão com o Neo4j (O Boot)
A classe `GraphRAGIndex` cria uma sessão de comunicação persistente e segura com o banco Neo4j (local ou hospedado em nuvem):
- A conexão é autenticada através das variáveis de ambiente (`NEO4J_URI`, `USER` e `PASSWORD`), mantendo a segurança da aplicação.
- A carga do componente é instantânea, dependendo unicamente da validação de acesso ao servidor.

### 2. Ferramentas de "Query" Estrutural (As Buscas Cypher)
O coração operacional do arquivo. São métodos que convertem a necessidade analítica do agente em comandos de extração velozes:
*   `buscar_nos(termo)`: Vai no banco e traz os Nós cujas propriedades batem com um termo de busca.
*   `obter_todos_achados_por_programa(termo)`: Executa uma query complexa (Cypher) que cruza Achados, Problemas, Órgãos e Recomendações de um programa governamental em uma única varredura otimizada.
*   `obter_conexoes_do_no(node_id)`: Responsável por realizar saltos topológicos pelo grafo, identificando os relacionamentos adjacentes a uma entidade (`MATCH (n)-[r]-(m)`).

### 3. Geração de Relatórios (Markdown)
Os dados retornam do Neo4j em formato de dicionários nativos brutos (JSON/Python Objects). O terceiro bloco é responsável por parsear esses retornos e "imprimir" textos que os Modelos de Linguagem possam digerir com precisão.
*   `obter_subgrafo_local_markdown`
*   `consultar_subgrafo_local`

Eles pegam propriedades matemáticas ou estruturais e as transformam em formatações amigáveis:
```markdown
### Nó: INSS
- **Centralidade**: 0.98
**Conexões:**
- (Achado) Falha no repasse
```
Isso consolida o pacote de contexto (Context Window) que será enviado ao Agente para a elaboração do raciocínio final.
