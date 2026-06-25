# Entendendo o `graph_index.py` (A Biblioteca Estrutural)

Este arquivo é a verdadeira base de dados em memória do projeto. Ele usa a biblioteca matemática **NetworkX** para criar a teia de aranha invisível que conecta todos os dados. 

## Principais Responsabilidades:

### 1. Ingestão e Montagem (Tradução de Linhas para Nós)
Na inicialização (`_carregar_dados`), ele abre aquele arquivo achatado (`resultado_entidades_final.json`) e faz o "desmembramento" inteligente:
- Para cada item, ele quebra em 5 peças (Nós): **Achado**, **Órgão**, **Problema**, **Recomendação**, e **Documento**.
- Ele "amarra" um barbante invisível entre eles (Arestas), como `(Achado) --APRESENTA_PROBLEMA--> (Problema)`.

### 2. Ferramentas de "Query" Estrutural (As Buscas)
Ele expõe vários métodos específicos que navegam por esses barbantes:
- `buscar_nos()`: Uma busca simples por texto. Procura "CadÚnico" e acha o nó certo.
- `consultar_subgrafo_local()`: Acha um nó, e então puxa o barbante para ver todos os seus vizinhos imediatos (ex: Acha o Órgão INSS, e puxa todos os Problemas e Achados dele).
- `obter_todos_achados_por_programa()`: Ferramenta brutal que varre todo o grafo pegando literalmente *qualquer coisa* que cruze com o nome de um programa. Agrupa problemas e recomendações numa "cesta" só.

### 3. Geração de Relatórios (Markdown)
Assim como o `embeddings.py`, os LLMs adoram ler listas bem formatadas em **Markdown** (`#`, `##`, `- **Negrito**`).
Para cada uma das buscas acima, o `graph_index.py` converte a saída do NetworkX (que é um código Python feio) em um texto impecável, formatado e limpo, pronto para ser lido e compreendido pelo LLM.
