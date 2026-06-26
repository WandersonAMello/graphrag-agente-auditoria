# Arquitetura Geral: Neo4j e a Investigação Escalável

Nossa aplicação adota uma arquitetura do tipo "cliente-servidor", utilizando um Banco de Dados de Grafos profissional (**Neo4j**) no backend. Isso nos prepara para lidar com milhões de dados documentais sem perda de desempenho, garantindo alta escalabilidade.

## O Ecossistema GraphRAG
Pense nos módulos do nosso código como funcionários especializados em um escritório de investigação criminal moderno:
- **Neo4j (O Cofre Forte e o Quadro de Evidências):** Guarda as informações, conexões (Nós e Arestas) e vetores (Significados). O banco de dados detém a verdade absoluta.
- **`graph_index.py` (O Pesquisador de Arquivos):** Ele envia requisições estruturadas na linguagem nativa de grafos (Cypher) direto para o Cofre Forte. Ele extrai as conexões e dados da forma mais otimizada possível.
- **`embeddings.py` (O Tradutor):** Ele traduz a pergunta do momento em vetores matemáticos e repassa ao Neo4j.
- **`agent_graphrag.py` (O Investigador Chefe / IA):** O Agente (LLM) que decide quais ferramentas usar, orquestra a investigação e reporta as descobertas ao Usuário Final.

## Fluxo Passo a Passo: Uma Conversa com o Agente

### 1. Inicialização
Quando você inicia o Agente:
1. O **Investigador** avorda e se prepara para receber instruções.
2. Ele sinaliza o **Pesquisador** (`graph_index.py`) e o **Tradutor** (`embeddings.py`) para realizarem o *handshake* e testarem a conexão com o banco de dados Neo4j (via credenciais seguras).
3. A inicialização do sistema é **instantânea**, pois os dados residem com segurança no banco de dados, sem necessidade de reconstrução de grafos temporários em memória.

### 2. A Pergunta do Usuário
Você (Cliente) pergunta: *"Quais as falhas do INSS sobre óbitos?"*

### 3. A Tomada de Decisão (Agent Raciocinando)
O **Investigador** recebe a pergunta e olha para as suas *Tools* (Ferramentas).
As "instruções" matrizes dizem a ele: *"Use a Busca Semântica PRIMEIRO!"*
Então ele avisa o **Tradutor** (`embeddings.py`): *"Vetorize a frase 'falha, INSS e óbito' e jogue no índice do banco."*

### 4. Execução da Busca Vetorial Nativa
O Neo4j recebe o vetor e utiliza seu *Vector Index* nativo. Ele calcula similaridades matemáticas internamente a uma velocidade astronômica e devolve os "Achados" mais relevantes. O módulo `embeddings.py` recebe a resposta crua do banco e converte para um texto Markdown estruturado.

### 5. Navegação Estrutural (Aprofundando a Investigação)
O **Investigador** deseja aprofundar os vínculos identificados. Ele percebe que precisa detalhar as conexões institucionais do INSS.
Ele aciona o **Pesquisador** (`graph_index.py`): *"Traga os detalhes estruturais do INSS!"*.
O `graph_index.py` executa uma query avançada **Cypher** (`MATCH (n)-[r]->...`) no Neo4j, e o banco devolve todas as Recomendações, Problemas e Achados atrelados àquele órgão em milissegundos. 

### 6. Síntese e Resposta
Com os dados de similaridade (texto) e estruturais (conexões) em mãos, o **Investigador Chefe** (LLM - Gemini) formula sua resposta final com base no contexto, cita todas as fontes comprobatórias (páginas e relatórios) e devolve a avaliação ao usuário de forma transparente.
