import sys
import os
import time
import argparse
from dotenv import load_dotenv

# Carregar variáveis de ambiente
load_dotenv()

# Ajustar o path para poder importar o graph_index local
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from graph_index import GraphRAGIndex
from embeddings import EmbeddingIndex

from agno.agent import Agent
from agno.db.sqlite import SqliteDb
from agno.models.google import Gemini
from agno.models.openrouter import OpenRouter
from agno.os import AgentOS
from agno.os.interfaces.agui import AGUI

# Os dados agora residem no Neo4j, caminhos de JSON foram descontinuados

def get_model():
    """Detecta as chaves disponíveis e retorna o modelo apropriado."""
    gemini_key = os.getenv("GEMINI_API_KEY")
    openrouter_key = os.getenv("OPENROUTER_API_KEY") or os.getenv("API_KEY")
    
    if openrouter_key:
        print("[INFO] Usando modelo via OpenRouter (google/gemini-2.5-flash)")
        return OpenRouter(id="google/gemini-2.5-flash", api_key=openrouter_key)
    elif gemini_key:
        print("[INFO] Usando modelo via Gemini (gemini-2.5-flash)")
        return Gemini(id="gemini-2.5-flash", api_key=gemini_key)
    else:
        # Tenta Ollama local ou Gemini padrão (se a chave já estiver configurada no ambiente global)
        print("[INFO] Nenhuma chave encontrada em .env local. Tentando inicialização do Gemini com credenciais do sistema.")
        return Gemini(id="gemini-2.5-flash")

def build_agent(session_id=None):
    # --- 1. Inicialização (Boot) ---
    # Inicializar a conexão estrutural com Neo4j
    print("[INFO] Conectando ao Banco de Dados de Grafos...")
    graph_index = GraphRAGIndex()

    # Inicializar índice de embeddings semânticos
    gemini_key = os.getenv("GEMINI_API_KEY")
    embedding_index = EmbeddingIndex(api_key=gemini_key)
    if not embedding_index._built:
        print("[WARN] Embeddings indisponíveis (verifique a conexão ou chave da API).")
        embedding_index = None

    # Mostrar estatísticas iniciais do grafo carregado
    stats = graph_index.obter_estatisticas()
    print("-" * 50)
    print(stats)
    print("-" * 50)

    # --- 2. A Tomada de Decisão (Agent Raciocinando e Tools) ---
    # Definir ferramentas (Tools) que serão expostas ao agente
    def busca_semantica_grafo(termo: str, top_k: int = 8) -> str:
        """
        Realiza busca semântica (por similaridade de significado) nos textos dos Achados,
        Evidências, Problemas e Recomendações usando IA (Gemini).
        Use como a PRIMEIRA opção para encontrar achados no grafo.
        """
        if not embedding_index:
            return "Busca semântica indisponível (GEMINI_API_KEY ausente). Use consultar_subgrafo_local."
        return embedding_index.busca_semantica_formatada(termo, top_k=top_k)

    def obter_estatisticas_grafo() -> str:
        """
        Retorna informações e estatísticas gerais do Grafo de Conhecimento,
        como o total de nós, arestas (relações), lista de órgãos auditados
        e documentos originais indexados.
        """
        return graph_index.obter_estatisticas()

    def buscar_nos_grafo(termo: str) -> str:
        """
        Realiza uma busca textual por nós específicos que contenham o termo consultado.
        Retorna o ID, tipo e propriedades do nó correspondente.
        """
        resultados = graph_index.buscar_nos(termo)
        if not resultados:
            return f"Nenhum nó correspondente a '{termo}' encontrado no grafo."
        
        output = []
        for r in resultados:
            output.append(f"- ID: `{r['id']}`, Nome: '{r['name']}', Tipo: '{r['type']}'")
        return "\n".join(output)

    def obter_conexoes_e_detalhes_do_no(node_id: str) -> str:
        """
        Retorna os detalhes de propriedades e todas as conexões diretas (relações)
        de um determinado nó através de seu ID (ex: 'Orgao_INSS' ou 'Achado_0').
        """
        return graph_index.obter_subgrafo_local_markdown(node_id)

    def consultar_subgrafo_local(palavra_chave: str) -> str:
        """
        Busca nós relevantes ao termo fornecido e retorna um relatório com
        os relacionamentos imediatos (Achados, Órgãos, Problemas, Recomendações).
        Use quando a pergunta for sobre um conceito específico ou entidade pontual
        (ex: 'CadÚnico', 'governança', 'óbito').
        """
        return graph_index.consultar_subgrafo_local(palavra_chave)

    def obter_todos_achados_por_programa(palavra_chave_programa: str) -> str:
        """
        Varredura global no grafo: retorna TODOS os Achados, Problemas, Evidências
        e Recomendações de um programa ou política pública completo.
        Use quando a pergunta pede uma visão abrangente de um programa inteiro
        (ex: 'PNAE', 'BPC', 'APS', 'Abono Salarial', 'Previdurb', 'SISCEAB').
        Esta é a ferramenta mais poderosa para perguntas sobre objetivos, achados
        gerais e recomendações de um programa específico.
        """
        return graph_index.obter_todos_achados_por_programa(palavra_chave_programa)

    def obter_resumo_global_por_tipo(palavra_chave_programa: str) -> str:
        """
        Retorna listas consolidadas de todos os Problemas únicos, Recomendações únicas
        e Órgãos de um programa. Use para obter o panorama geral antes de detalhar
        achados específicos (ex: 'pnae', 'bpc', 'previdurb').
        """
        return graph_index.obter_resumo_global_por_tipo(palavra_chave_programa)

    def obter_metricas_de_rede(nome_entidade: str) -> str:
        """
        Retorna as métricas de rede (comunidade, centralidade) para uma entidade específica (como um Órgão).
        Use para responder a perguntas sobre relevância estrutural, agrupamentos temáticos ou qual a importância de uma entidade na rede.
        """
        resultados = graph_index.buscar_nos(nome_entidade)
        if not resultados:
            return f"Nenhuma entidade correspondente a '{nome_entidade}' encontrada para recuperar métricas."
        
        md = []
        for r in resultados:
            if r['type'] == 'Orgao':
                md.append(f"- **Órgão**: {r['name']}")
                md.append(f"  - Comunidade: {r['properties'].get('comunidade', 'N/A')}")
                md.append(f"  - Centralidade de Grau: {r['properties'].get('centralidade_grau', 'N/A')}")
                md.append(f"  - Centralidade de Intermediação: {r['properties'].get('centralidade_intermediacao', 'N/A')}")
        
        if not md:
            return f"Sem métricas para '{nome_entidade}'. Apenas Órgãos receberam métricas estruturais do pipeline atual."
        return "\n".join(md)

    # Inicializar o modelo LLM
    model = get_model()

    # --- 3. Síntese e Resposta (Cérebro do Agente) ---
    # Criar o agente Agno
    agent = Agent(
        model=model,
        session_id=session_id,
        db=SqliteDb(session_table="graphrag_sessions", db_file="agent_memory.db"),
        read_chat_history=True,
        tools=[
            obter_estatisticas_grafo,
            busca_semantica_grafo,
            obter_todos_achados_por_programa,
            obter_resumo_global_por_tipo,
            consultar_subgrafo_local,
            buscar_nos_grafo,
            obter_conexoes_e_detalhes_do_no,
            obter_metricas_de_rede,
        ],
        instructions=[
            "Você é o Agente GraphRAG. Seu foco principal é responder perguntas estabelecendo ligações causais (causa e efeito, problemas e recomendações) e garantindo rastreabilidade total das informações em controle público.",
            "O grafo contém nós do tipo: Órgão, Problema, Achado, Recomendação e Documento.",
            "Os documentos indexados são avaliações de programas como PNAE, BPC, APS, Abono Salarial, PBF, Previdurb, SISCEAB, MAC.",
            "ESTRATÉGIA DE BUSCA — SEMPRE siga esta ordem:",
            "1. PRIMEIRO use 'busca_semantica_grafo' com a pergunta completa ou palavras-chave. Ela usa IA para encontrar achados por significado, mesmo com sinônimos.",
            "2. Se precisar de TODOS os achados de um programa específico: use 'obter_todos_achados_por_programa' (ex: 'pnae', 'bpc').",
            "3. Para panorama consolidado de problemas/recomendações: use 'obter_resumo_global_por_tipo'.",
            "4. Para explorar conexões de um nó específico: use 'obter_conexoes_e_detalhes_do_no'.",
            "5. Para entender a relevância na rede ou a qual comunidade um órgão pertence: use 'obter_metricas_de_rede'.",
            "FORMATO OBRIGATÓRIO DA RESPOSTA (Siga EXATAMENTE esta estrutura do Gold Set):",
            "Primeiro, escreva o título '**Resposta**' e forneça um texto fluído, claro e bem redigido (1 a 3 parágrafos) que responda à pergunta diretamente, sintetizando as informações encontradas.",
            "Segundo, escreva o título '**Trechos relevantes**' e forneça uma lista (bullet points) resumindo os achados específicos que embasaram sua resposta.",
            "Na lista de trechos, NÃO copie e cole textos gigantes. Seja conciso, mas preciso. No final de cada trecho, cite o órgão e a fonte de forma breve (ex: [Órgão: INSS | Fonte: arquivo.md, p.10]).",
            "- NUNCA invente informações. Se não encontrou no grafo, diga claramente."
        ],
        markdown=True,
        debug_mode=False
    )
    
    return agent

def cli_chat(agent):
    print("\n=== Chat Interativo GraphRAG ===")
    print("Digite 'sair' para encerrar a sessão.")
    print("Digite 'stats' para obter informações sobre o grafo.\n")
    
    while True:
        try:
            query = input(f"\n[{agent.session_id}] Pergunta: ").strip()
            if not query:
                continue
            if query.lower() == 'sair':
                print("Sessão encerrada.")
                break
            if query.lower() == 'stats':
                print("\nBuscando estatísticas do grafo...")
                start = time.time()
                response = agent.run("Qual a estatística geral do grafo e quais os órgãos indexados?")
                latency = time.time() - start
                print("\nResposta:")
                print(response.content)
                print(f"\n[Latência: {latency:.4f} segundos]")
                continue

            print(f"\nBuscando no Grafo e Processando resposta...")
            start = time.time()
            response = agent.run(query)
            latency = time.time() - start
            
            print("\nResposta:")
            print(response.content)
            print(f"\n[Latência de consulta: {latency:.4f} segundos]")
            
        except KeyboardInterrupt:
            print("\nSessão encerrada.")
            break
        except Exception as e:
            print(f"\n[ERRO] Ocorreu um problema ao processar a pergunta: {e}")

def main():
    parser = argparse.ArgumentParser(description="Agente GraphRAG Agno")
    parser.add_argument("--session", type=str, help="ID da sessão para continuar um chat salvo.")
    parser.add_argument("--query", type=str, help="Pergunta direta (roda uma vez e finaliza).")
    parser.add_argument("--gui", action="store_true", help="Inicia o AgentOS com a interface gráfica AGUI.")
    args = parser.parse_args()

    agent = build_agent(session_id=args.session)

    if args.gui:
        print("[INFO] Iniciando AgentOS com interface web na porta 8200...")
        # Configurar armazenamento simples persistente para sessões (opcional, como no FAPTOBoy)
        agent_db = None
        # Para inicializar o OS com interface AGUI
        agent_os = AgentOS(agents=[agent], db=agent_db, interfaces=[AGUI(agent=agent)])
        app = agent_os.get_app()
        agent_os.serve(app, port=8200)
    elif args.query:
        print(f"\nPergunta: {args.query}")
        print("Processando consulta...")
        start = time.time()
        response = agent.run(args.query)
        latency = time.time() - start
        print("\nResposta:")
        print(response.content)
        print(f"\n[Latência: {latency:.4f} segundos]")
    else:
        cli_chat(agent)

if __name__ == "__main__":
    main()
