# O Agente GraphRAG: Inteligência com Contexto e Estrutura

Neste projeto, desenvolvemos um agente avançado utilizando a arquitetura **GraphRAG** (Retrieval-Augmented Generation baseada em Grafos). Mas o que isso significa e por que é tão poderoso?

## 1. O Problema do LLM Tradicional
Modelos de Inteligência Artificial, como o ChatGPT ou Gemini, são excelentes para gerar texto e responder perguntas, mas eles possuem limitações fundamentais:
- **Alucinações:** Podem inventar fatos quando não têm certeza.
- **Falta de Memória Específica:** Não conhecem os dados internos de uma organização (ex: relatórios internos de auditoria de 2020 do CMAP).
- **Incapacidade de ver o "Todo":** Se você perguntar "Quais são os problemas sistêmicos em todos os programas de saúde?", o LLM puro não consegue conectar os pontos espalhados em dezenas de documentos diferentes.

O RAG (Retrieval-Augmented Generation) tradicional resolve parte disso entregando documentos relevantes para o LLM ler antes de responder, através de busca semântica (vetores/embeddings). Porém, o RAG tradicional ainda falha em ver conexões estruturais complexas (ex: "Quais órgãos estão no centro desses problemas?").

## 2. A Solução: GraphRAG
O GraphRAG une a **Busca Semântica** (inteligência de significado) com **Grafos de Conhecimento** (inteligência estrutural e relacional). 

Em nosso projeto, modelamos a informação pública não como documentos isolados, mas como uma rede de conhecimento onde:
- **Nós (Entidades):** Representam os *Achados*, *Problemas*, *Recomendações*, *Órgãos* e *Documentos*.
- **Arestas (Relações):** Mostram como essas entidades interagem (ex: "O Achado 5 *pertence ao* Documento X", "O Achado 5 *constatou falha no* Órgão INSS").

### Como o Agente Funciona na Prática?
Nosso agente, construído usando o framework **Agno (AgentOS)**, funciona como um analista de dados especialista:

1. **Interpretação da Pergunta:** O usuário faz uma pergunta, como *"Quais são os problemas no PNAE?"*.
2. **Uso de Ferramentas (Tools):** O agente tem ferramentas autônomas que o permitem navegar pelo Grafo:
   - `busca_semantica_grafo`: Lê os significados ocultos usando Inteligência Artificial (Embeddings do Google).
   - `obter_todos_achados_por_programa`: Puxa todos os nós relacionados a um programa específico.
   - `consultar_subgrafo_local`: Puxa um pedaço específico da teia, explorando todas as ligações de uma entidade (o que causou o que, onde foi parar a recomendação).
   - `obter_metricas_de_rede`: Traz a matemática estrutural (Comunidade, Centralidade), respondendo coisas como *"Quem é o órgão mais central ou com mais problemas nesta rede?"*.
3. **Síntese Contextualizada:** Munido dessas peças montadas da rede, o LLM elabora uma resposta clara, listando exatamente a trilha causal e referenciando de qual documento ele obteve aquela informação.

## 3. Por que isso é importante?
- **Rastreabilidade:** No setor público e na auditoria, cada afirmação precisa ter lastro probatório. O agente *nunca inventa*; ele extrai a tríade estruturada de `Problema -> Achado -> Recomendação` diretamente do grafo e cita a fonte (`Documento -> Órgão -> Página`).
- **Análise Causal:** Ao usar grafos, fica explícito que o órgão *A* recebeu a recomendação *Y* por conta do problema *X*. O agente entende causa e efeito.
- **Transparência e Explicabilidade:** Se o agente diz que algo é o problema mais crítico, o grafo suporta essa afirmação com métricas de centralidade, mostrando quais nós têm mais conexões e impacto sistêmico.

Essa abordagem garante não apenas conversas inteligentes, mas análises precisas, rastreáveis e que revelam insights profundos que passariam despercebidos em uma simples busca por palavras.
