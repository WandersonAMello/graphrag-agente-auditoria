"""
embeddings.py
=============
Motor de busca semântica integrado com Neo4j.
Utiliza a API do Gemini apenas para vetorizar a query do usuário,
e envia a query em formato de vetor para o Neo4j realizar a busca
através do Vector Index nativo.
"""

import os
from typing import Optional
from neo4j import GraphDatabase

EMBEDDING_MODEL = "gemini-embedding-001"

class EmbeddingIndex:
    """Índice de embeddings semânticos utilizando Vector Search do Neo4j."""

    def __init__(self, json_path: str = None, api_key: Optional[str] = None):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
        
        uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
        user = os.getenv("NEO4J_USER", "neo4j")
        password = os.getenv("NEO4J_PASSWORD", "neo4j")
        
        try:
            self.driver = GraphDatabase.driver(uri, auth=(user, password))
            self.driver.verify_connectivity()
            self._built = True
        except Exception as e:
            print(f"[Embeddings] Erro ao conectar no Neo4j: {e}")
            self.driver = None
            self._built = False

    def close(self):
        if self.driver:
            self.driver.close()

    # --- 1. Criação de Embeddings (Vetorização da Query) ---
    def _embed_query(self, query: str) -> list:
        from google import genai
        client = genai.Client(api_key=self.api_key)
        response = client.models.embed_content(model=EMBEDDING_MODEL, contents=[query])
        return list(response.embeddings[0].values)

    # --- 2. Cacheamento (Economia e Velocidade) ---
    def construir_ou_carregar(self, force_rebuild: bool = False) -> int:
        """
        Nesta arquitetura com Neo4j, o cacheamento não é mais necessário em arquivo JSON.
        Os embeddings já estão permanentemente salvos no banco de dados e indexados.
        """
        if not self._built:
            raise RuntimeError("Conexão com Neo4j não estabelecida.")
        print("[Embeddings] Utilizando Vector Index nativo do Neo4j. Nenhum cache local necessário.")
        
        # Apenas retornamos a contagem de achados vetorizados como verificação
        with self.driver.session() as session:
            res = session.run("MATCH (a:Achado) WHERE a.embedding IS NOT NULL RETURN count(a) AS c").single()
            count = res["c"]
        print(f"[Embeddings] {count} itens vetorizados detectados no Neo4j.")
        return count

    # --- 3. Busca por Similaridade (Cosine Similarity via Neo4j) ---
    def busca_semantica(self, query: str, top_k: int = 8) -> list:
        if not self._built:
            raise RuntimeError("Neo4j indisponível.")
        if not self.api_key:
            raise ValueError("GEMINI_API_KEY necessaria para embedar a query.")

        query_embedding = self._embed_query(query)
        
        # Chamada nativa para o Vector Index do Neo4j
        cypher_query = """
        CALL db.index.vector.queryNodes('achados_embeddings', $top_k, $query_vector)
        YIELD node, score
        OPTIONAL MATCH (node)-[:APRESENTA_PROBLEMA]->(p:Problema)
        OPTIONAL MATCH (node)-[:SUGERE_RECOMENDACAO]->(r:Recomendacao)
        OPTIONAL MATCH (node)-[:CONSTATADO_EM]->(o:Orgao)
        RETURN node.id AS id, node.texto AS achado, node.evidencia AS evidencia, 
               p.name AS problema, r.name AS recomendacao, 
               o.name AS orgao, node.arquivo_origem AS arquivo_origem, 
               node.pagina AS pagina, score
        """
        
        results = []
        with self.driver.session() as session:
            records = session.run(cypher_query, top_k=top_k, query_vector=query_embedding)
            for record in records:
                results.append({
                    "score": round(record["score"], 4),
                    "id": record["id"],
                    "achado": record["achado"],
                    "evidencia": record["evidencia"],
                    "problema": record["problema"] or "",
                    "recomendacao": record["recomendacao"] or "",
                    "orgao": record["orgao"] or "",
                    "arquivo_origem": record["arquivo_origem"],
                    "pagina": record["pagina"]
                })
        return results

    # --- 4. Formatação para o Agente ---
    def busca_semantica_formatada(self, query: str, top_k: int = 8) -> str:
        results = self.busca_semantica(query, top_k=top_k)
        if not results:
            return f"Nenhum achado encontrado semanticamente para: '{query}'"

        md = [f"## Busca Semântica -- '{query}' (top {len(results)} por similaridade cosseno)\n"]
        for r_clean in results:
            md.append(
                f"### {r_clean['id']} -- Score: {r_clean['score']} "
                f"(Fonte: {r_clean['arquivo_origem']}, Pag: {r_clean['pagina']})"
            )
            md.append(f"- **Problema**: {r_clean['problema']}")
            md.append(f"- **Achado**: {r_clean['achado']}")
            md.append(f"- **Evidencia**: *{r_clean['evidencia']}*")
            md.append(f"- **Recomendacao**: {r_clean['recomendacao']}")
            md.append(f"- **Orgao**: {r_clean['orgao']}")
            md.append("")

        return "\n".join(md)
