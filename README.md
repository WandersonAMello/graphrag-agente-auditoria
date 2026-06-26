# GraphRAG Agent - Análise de Evidências (CGU)

Este projeto implementa um sistema inovador de **GraphRAG (Graph Retrieval-Augmented Generation)** projetado para analisar, conectar e explorar dados de auditorias governamentais (focadas em programas como PNAE, BPC, APS, etc.).

O sistema combina a precisão estrutural de um banco de dados em grafos com a capacidade interpretativa de Modelos de Linguagem de Larga Escala (LLM - Gemini).

## Arquitetura

O projeto foi migrado de uma estrutura de memória (NetworkX) para uma infraestrutura robusta de nível de produção baseada em **Neo4j**:

1. **Neo4j (O Banco de Dados):** Guarda a topologia (Nós, Arestas) e hospeda internamente os *Embeddings* de alta dimensão gerados pela IA.
2. **Pipeline Analítico:** O arquivo `graphrag_pipeline.py` pré-processa os JSONs brutos da CGU, rodando análises matemáticas (Centralidade de Intermediação e Comunidades de Louvain) para destacar as informações cruciais.
3. **GraphRAG Index (`graph_index.py`):** Realiza as operações estruturais comunicando-se nativamente em linguagem Cypher com o banco de dados.
4. **Embedding Index (`embeddings.py`):** Traduz consultas semânticas e delega o processamento pesado para o *Vector Search* nativo do Neo4j.
5. **Agente IA (`agent_graphrag.py`):** Construído com o framework [Agno](https://github.com/agno-ai/agno), o agente toma as decisões em tempo real, orquestrando as consultas e gerando as sínteses baseadas em evidências sólidas.

## Pré-requisitos

- Python 3.10+
- [Neo4j Desktop](https://neo4j.com/download/) ou Neo4j Aura (com plugin APOC ativado).
- Uma conta no Google AI Studio para a Chave da API do Gemini.
- [uv](https://github.com/astral-sh/uv) (Otimizador e gerenciador de pacotes Python).

## Instalação

1. Clone este repositório.
2. Crie o arquivo `.env` na raiz do projeto com suas credenciais:
   ```env
   GEMINI_API_KEY=sua_chave_aqui
   NEO4J_URI=bolt://localhost:7687
   NEO4J_USER=neo4j
   NEO4J_PASSWORD=sua_senha
   ```
3. Instale as dependências:
   ```bash
   uv pip install -r pyproject.toml
   # Ou apenas instale individualmente (ex: uv pip install agno neo4j google-genai)
   ```

## Ingestão de Dados

Antes de rodar o agente, garanta que os relatórios em formato JSON (processados via pipeline) estão no diretório de dados correspondente.

Execute o script de ingestão para popular o seu banco de dados Neo4j:
```bash
uv run import_neo4j.py
```
Esse script criará instantaneamente os nós (Achados, Problemas, Órgãos, Recomendações e Documentos), desenhará as conexões estruturais e montará o Vector Index no Neo4j.

## Execução e Testes

Para iniciar o Agente no terminal (Modo Chat):
```bash
uv run agent_graphrag.py
```

Para fazer uma pergunta isolada e aguardar a resposta analítica:
```bash
uv run agent_graphrag.py --query "Quais achados levam à recomendação de reforço da governança?"
```

## Como Ler Este Código?
As lógicas estão meticulosamente documentadas nas explicações separadas no repositório:
- `explicacao_arquitetura_geral.md`
- `explicacao_graph_index.md`
- `explicacao_embeddings.md`
- `explicacao_agente.md`
