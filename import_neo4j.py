import os
import json
from dotenv import load_dotenv
from neo4j import GraphDatabase

# Carrega variaveis de ambiente
load_dotenv()

# Pegando os caminhos dos JSONs
WORKSPACE_ROOT = os.path.dirname(os.path.abspath(__file__))
EMBEDDINGS_JSON = os.path.join(WORKSPACE_ROOT, "GraphRAG", "resultado_entidades_final_embeddings_cache.json")
ESTRUTURAL_JSON = os.path.join(WORKSPACE_ROOT, "Grafo", "graphrag_resultado.json")

NEO4J_URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "neo4j")

def import_data():
    print(f"[Neo4j Ingestion] Conectando ao Neo4j em {NEO4J_URI}...")
    driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
    
    with driver.session() as session:
        # 1. Limpar banco de dados
        print("[Neo4j Ingestion] Limpando o banco de dados...")
        session.run("MATCH (n) DETACH DELETE n")
        
        # 2. Carregar estrutural
        meta_nos = {}
        if os.path.exists(ESTRUTURAL_JSON):
            print(f"[Neo4j Ingestion] Lendo arquivo estrutural: {ESTRUTURAL_JSON}")
            with open(ESTRUTURAL_JSON, 'r', encoding='utf-8') as f:
                dados_estruturais = json.load(f)
                for no in dados_estruturais.get("nos", []):
                    meta_nos[no.get("rotulo", "").strip().lower()] = no
        else:
            print("[Neo4j Ingestion] AVISO: Arquivo estrutural nao encontrado.")
            
        # 3. Carregar embeddings e criar nós
        if not os.path.exists(EMBEDDINGS_JSON):
            print(f"[Neo4j Ingestion] ERRO: Arquivo de embeddings nao encontrado: {EMBEDDINGS_JSON}")
            return
            
        print(f"[Neo4j Ingestion] Lendo arquivo de achados (com embeddings): {EMBEDDINGS_JSON}")
        with open(EMBEDDINGS_JSON, 'r', encoding='utf-8') as f:
            achados = json.load(f)
            
        print(f"[Neo4j Ingestion] Iniciando ingestao de {len(achados)} itens...")
        
        for idx, item in enumerate(achados):
            achado_id = item["id"]
            texto = item.get("achado", "")
            evidencia = item.get("evidencia", "")
            problema = item.get("problema", "")
            recomendacao = item.get("recomendacao", "")
            orgao = item.get("orgao", "")
            arquivo = item.get("arquivo_origem", "")
            pagina = item.get("pagina")
            embedding = item.get("embedding", [])
            
            # 3.1 Inserir Achado
            query_achado = """
            MERGE (a:Achado {id: $id})
            SET a.name = $name,
                a.texto = $texto,
                a.evidencia = $evidencia,
                a.pagina = $pagina,
                a.arquivo_origem = $arquivo_origem,
                a.type = 'Achado'
            """
            session.run(query_achado, 
                        id=achado_id, 
                        name=f"Achado #{idx + 1}", 
                        texto=texto, 
                        evidencia=evidencia, 
                        pagina=pagina, 
                        arquivo_origem=arquivo)
            
            # Neo4j has a specific way to set vector properties dynamically or directly.
            # Using point or just lists. Neo4j python driver accepts list of floats.
            if embedding:
                session.run("MATCH (a:Achado {id: $id}) CALL db.create.setNodeVectorProperty(a, 'embedding', $embedding)", id=achado_id, embedding=embedding)
            
            # 3.2 Inserir Orgao e Aresta
            if orgao and orgao.strip().lower() != "não identificado":
                orgao_clean = orgao.strip()
                orgao_id = f"Orgao_{orgao_clean.replace(' ', '_')}"
                
                metrica = meta_nos.get(orgao_clean.lower(), {})
                comunidade = metrica.get("comunidade", None)
                cent_grau = metrica.get("centralidade_grau", 0.0)
                cent_int = metrica.get("centralidade_intermediacao", 0.0)
                
                query_orgao = """
                MERGE (o:Orgao {id: $id})
                SET o.name = $name,
                    o.comunidade = $comunidade,
                    o.centralidade_grau = $cent_grau,
                    o.centralidade_intermediacao = $cent_int,
                    o.type = 'Orgao'
                WITH o
                MATCH (a:Achado {id: $achado_id})
                MERGE (a)-[:CONSTATADO_EM]->(o)
                """
                session.run(query_orgao, 
                            id=orgao_id, name=orgao_clean, 
                            comunidade=comunidade, 
                            cent_grau=cent_grau, 
                            cent_int=cent_int,
                            achado_id=achado_id)
            
            # 3.3 Inserir Problema e Aresta
            if problema and problema.strip():
                prob_clean = problema.strip()
                prob_id = f"Problema_{hash(prob_clean) & 0xffffffff}"
                
                query_problema = """
                MERGE (p:Problema {id: $id})
                SET p.name = $name, p.type = 'Problema'
                WITH p
                MATCH (a:Achado {id: $achado_id})
                MERGE (a)-[:APRESENTA_PROBLEMA]->(p)
                """
                session.run(query_problema, id=prob_id, name=prob_clean, achado_id=achado_id)
                
            # 3.4 Inserir Recomendacao e Aresta
            if recomendacao and recomendacao.strip():
                rec_clean = recomendacao.strip()
                rec_id = f"Recomendacao_{hash(rec_clean) & 0xffffffff}"
                
                query_rec = """
                MERGE (r:Recomendacao {id: $id})
                SET r.name = $name, r.type = 'Recomendacao'
                WITH r
                MATCH (a:Achado {id: $achado_id})
                MERGE (a)-[:SUGERE_RECOMENDACAO]->(r)
                """
                session.run(query_rec, id=rec_id, name=rec_clean, achado_id=achado_id)
                
            # 3.5 Inserir Documento e Aresta
            if arquivo and arquivo.strip():
                doc_clean = arquivo.strip()
                doc_id = f"Documento_{doc_clean.replace('.', '_')}"
                
                query_doc = """
                MERGE (d:Documento {id: $id})
                SET d.name = $name, d.type = 'Documento'
                WITH d
                MATCH (a:Achado {id: $achado_id})
                MERGE (a)-[:EXTRAIDO_DE]->(d)
                """
                session.run(query_doc, id=doc_id, name=doc_clean, achado_id=achado_id)
                
        # 4. Criar Indice Vetorial
        print("[Neo4j Ingestion] Configurando indices vetoriais...")
        session.run("DROP INDEX achados_embeddings IF EXISTS")
        
        create_vector_index = """
        CREATE VECTOR INDEX achados_embeddings IF NOT EXISTS
        FOR (a:Achado) ON (a.embedding)
        OPTIONS {indexConfig: {`vector.dimensions`: 3072, `vector.similarity_function`: 'cosine'}}
        """
        session.run(create_vector_index)
        
        print("[Neo4j Ingestion] Sucesso! Banco de dados atualizado.")
        
        # Test query to count nodes
        result = session.run("MATCH (n) RETURN count(n) AS count")
        count = result.single()["count"]
        print(f"[Neo4j Ingestion] Total de nós criados: {count}")

if __name__ == "__main__":
    import_data()
