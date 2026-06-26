import json
import os
from collections import defaultdict
from neo4j import GraphDatabase

class GraphRAGIndex:
    def __init__(self, json_path: str = None, estrutural_path: str = None):
        self.json_path = json_path
        self.estrutural_path = estrutural_path
        
        # --- 1. Conexão com o Neo4j ---
        uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
        user = os.getenv("NEO4J_USER", "neo4j")
        password = os.getenv("NEO4J_PASSWORD", "neo4j")
        
        try:
            self.driver = GraphDatabase.driver(uri, auth=(user, password))
            # Test connection
            self.driver.verify_connectivity()
            print("[GraphRAGIndex] Conectado ao Neo4j com sucesso.")
        except Exception as e:
            print(f"[GraphRAGIndex] Erro ao conectar no Neo4j: {e}")
            self.driver = None

    def close(self):
        if self.driver:
            self.driver.close()

    # --- 2. Ferramentas de "Query" Estrutural (As Buscas) ---
    def buscar_nos(self, termo: str) -> list:
        """Busca nós que correspondam textualmente ao termo consultado (no nome ou atributos)."""
        if not self.driver: return []
        
        termo_lower = termo.lower()
        # No Neo4j, buscamos usando toLower e CONTAINS em propriedades de texto.
        # Buscamos nas labels Achado, Orgao, Problema, Recomendacao, Documento.
        query = """
        MATCH (n)
        WHERE toLower(n.name) CONTAINS $termo
           OR toLower(n.texto) CONTAINS $termo
           OR toLower(n.evidencia) CONTAINS $termo
        RETURN id(n) AS id_num, n.id AS id, n.name AS name, labels(n)[0] AS type, properties(n) AS props
        """
        
        resultados = []
        with self.driver.session() as session:
            result = session.run(query, termo=termo_lower)
            for record in result:
                props = record["props"]
                # Removemos propriedades grandes ou de controle
                if "embedding" in props: del props["embedding"]
                if "name" in props: del props["name"]
                if "type" in props: del props["type"]
                
                resultados.append({
                    "id": record["id"],
                    "name": record["name"],
                    "type": record["type"],
                    "properties": props
                })
                
        return resultados

    def obter_todos_achados_por_programa(self, palavra_chave_programa: str) -> str:
        """
        Varredura global: retorna TODOS os Achados do grafo cujo documento de origem
        contenha o termo informado (ex: 'pnae', 'bpc', 'aps', 'abono').
        Agrupa os resultados por Problema, Achado, Evidência, Recomendação e Órgão.
        """
        if not self.driver: return "Erro: Sem conexão com Neo4j."
        
        keyword_lower = palavra_chave_programa.lower()
        
        query = """
        MATCH (a:Achado)
        WHERE toLower(a.arquivo_origem) CONTAINS $keyword
           OR toLower(a.texto) CONTAINS $keyword
           OR toLower(a.evidencia) CONTAINS $keyword
        OPTIONAL MATCH (a)-[:CONSTATADO_EM]->(o:Orgao)
        OPTIONAL MATCH (a)-[:APRESENTA_PROBLEMA]->(p:Problema)
        OPTIONAL MATCH (a)-[:SUGERE_RECOMENDACAO]->(r:Recomendacao)
        RETURN a.name AS name, a.texto AS texto, a.evidencia AS evidencia, 
               a.pagina AS pagina, a.arquivo_origem AS arquivo_origem,
               o.name AS orgao, p.name AS problema, r.name AS recomendacao
        """
        
        achados = []
        with self.driver.session() as session:
            result = session.run(query, keyword=keyword_lower)
            for record in result:
                achados.append({
                    "name": record["name"],
                    "texto": record["texto"],
                    "evidencia": record["evidencia"],
                    "pagina": record["pagina"],
                    "arquivo_origem": record["arquivo_origem"],
                    "orgao": record["orgao"] or "",
                    "problema": record["problema"] or "",
                    "recomendacao": record["recomendacao"] or "",
                })

        if not achados:
            return f"Nenhum achado encontrado no grafo para o programa/termo '{palavra_chave_programa}'."

        md = [f"## Achados do Grafo — Programa/Termo: '{palavra_chave_programa}' ({len(achados)} achados)\n"]
        for a in achados:
            md.append(f"### {a['name']} (Fonte: {a['arquivo_origem']}, Pág: {a['pagina']})")
            md.append(f"- **Problema**: {a['problema']}")
            md.append(f"- **Achado**: {a['texto']}")
            md.append(f"- **Evidência**: *{a['evidencia']}*")
            md.append(f"- **Recomendação**: {a['recomendacao']}")
            md.append(f"- **Órgão**: {a['orgao']}")
            md.append("")

        return "\n".join(md)

    def obter_resumo_global_por_tipo(self, palavra_chave_programa: str) -> str:
        """
        Retorna listas consolidadas de todos os Problemas únicos, Recomendações únicas
        e Órgãos envolvidos nos achados de um programa.
        """
        if not self.driver: return "Erro: Sem conexão com Neo4j."
        
        keyword_lower = palavra_chave_programa.lower()
        
        query = """
        MATCH (a:Achado)
        WHERE toLower(a.arquivo_origem) CONTAINS $keyword
        OPTIONAL MATCH (a)-[:CONSTATADO_EM]->(o:Orgao)
        OPTIONAL MATCH (a)-[:APRESENTA_PROBLEMA]->(p:Problema)
        OPTIONAL MATCH (a)-[:SUGERE_RECOMENDACAO]->(r:Recomendacao)
        RETURN count(DISTINCT a) AS count_achados,
               collect(DISTINCT o.name) AS orgaos,
               collect(DISTINCT p.name) AS problemas,
               collect(DISTINCT r.name) AS recomendacoes
        """
        
        with self.driver.session() as session:
            result = session.run(query, keyword=keyword_lower).single()
            count = result["count_achados"]
            orgaos = result["orgaos"]
            problemas = result["problemas"]
            recomendacoes = result["recomendacoes"]
            
        # Remover valores None se houver
        orgaos = [x for x in orgaos if x]
        problemas = [x for x in problemas if x]
        recomendacoes = [x for x in recomendacoes if x]

        if count == 0:
            return f"Nenhum achado encontrado para '{palavra_chave_programa}'."

        md = [f"## Panorama do Grafo — '{palavra_chave_programa}' ({count} achados)\n"]
        md.append(f"### Órgãos Envolvidos ({len(orgaos)})")
        for o in sorted(orgaos):
            md.append(f"- {o}")
        md.append(f"\n### Problemas Identificados ({len(problemas)})")
        for p in sorted(problemas):
            md.append(f"- {p}")
        md.append(f"\n### Recomendações Formuladas ({len(recomendacoes)})")
        for r in sorted(recomendacoes):
            md.append(f"- {r}")

        return "\n".join(md)

    def obter_conexoes_do_no(self, node_id: str) -> list:
        """Retorna todos os vizinhos diretos e suas relações para um determinado nó usando Neo4j."""
        if not self.driver: return []
        
        query = """
        MATCH (n {id: $node_id})-[r]-(vizinho)
        RETURN type(r) AS relation, vizinho.id AS target_id, vizinho.name AS target_name, labels(vizinho)[0] AS target_type
        """
        
        connections = []
        with self.driver.session() as session:
            result = session.run(query, node_id=node_id)
            for record in result:
                connections.append({
                    "target_id": record["target_id"],
                    "target_name": record["target_name"],
                    "target_type": record["target_type"],
                    "relation": record["relation"]
                })
        return connections

    # --- 3. Geração de Relatórios (Markdown) ---
    def obter_subgrafo_local_markdown(self, node_id: str) -> str:
        """Retorna uma representação legível em Markdown do nó e seus vizinhos imediatos."""
        if not self.driver: return "Erro: Sem conexão com Neo4j."
        
        query = """
        MATCH (n {id: $node_id})
        RETURN n.name AS name, labels(n)[0] AS type, properties(n) AS props
        """
        
        with self.driver.session() as session:
            result = session.run(query, node_id=node_id).single()
            if not result:
                return f"Nó '{node_id}' não encontrado no Neo4j."
                
            node = {
                "name": result["name"],
                "type": result["type"]
            }
            props = result["props"]
            
        md = [f"### Nó: {node['name']} ({node['type']})"]
        
        if "embedding" in props: del props["embedding"]
        if "name" in props: del props["name"]
        if "type" in props: del props["type"]
        if "id" in props: del props["id"]
        
        if props:
            md.append("**Propriedades:**")
            for k, v in props.items():
                if v is not None:
                    md.append(f"- **{k.capitalize()}**: {v}")
            md.append("")
            
        # Conexões
        connections = self.obter_conexoes_do_no(node_id)
        if connections:
            md.append("**Conexões Diretas (Relações):**")
            for conn in connections:
                md.append(f"- `({node['type']})` --[{conn['relation']}]--> `({conn['target_type']})` **{conn['target_name']}** (ID: {conn['target_id']})")
        else:
            md.append("Sem conexões registradas.")
            
        return "\n".join(md)

    def consultar_subgrafo_local(self, query: str) -> str:
        """
        Busca nós contendo o termo de busca, reúne seus vizinhos em um subgrafo local
        e gera um relatório formatado em Markdown para o LLM.
        """
        matching_nodes = self.buscar_nos(query)
        if not matching_nodes:
            return f"Nenhum elemento encontrado contendo '{query}' no grafo."

        reports = []
        for m_node in matching_nodes[:20]:
            node_id = m_node["id"]
            node_type = m_node["type"]
            node_name = m_node["name"]
            
            if node_type == "Achado":
                properties = m_node["properties"]
                achado_md = [
                    f"### {node_name} (Fonte: {properties.get('arquivo_origem', 'N/A')}, Página: {properties.get('pagina', 'N/A')})",
                    f"- **Descrição do Achado**: {properties.get('texto')}",
                    f"- **Evidência**: *{properties.get('evidencia')}*"
                ]
                
                connections = self.obter_conexoes_do_no(node_id)
                for conn in connections:
                    achado_md.append(f"- **{conn['target_type']} Relacionado**: {conn['target_name']}")
                
                reports.append("\n".join(achado_md))
            else:
                node_md = [f"### Entidade: {node_name} ({node_type})"]
                connections = self.obter_conexoes_do_no(node_id)
                
                achados_conectados = [c for c in connections if c["target_type"] == "Achado"]
                outras_conexoes = [c for c in connections if c["target_type"] != "Achado"]
                
                if outras_conexoes:
                    node_md.append("**Relacionamentos Diretos:**")
                    for conn in outras_conexoes:
                        node_md.append(f"- [{conn['relation']}] {conn['target_type']}: {conn['target_name']}")
                
                if achados_conectados:
                    node_md.append(f"**Achados Conectados ({len(achados_conectados)}):**")
                    
                    # Para obter texto e evidencia dos achados conectados
                    achados_ids = [c["target_id"] for c in achados_conectados[:10]]
                    q_achados = """
                    MATCH (a:Achado)
                    WHERE a.id IN $ids
                    RETURN a.id AS id, a.name AS name, a.texto AS texto, a.evidencia AS evidencia, a.arquivo_origem AS arquivo_origem, a.pagina AS pagina
                    """
                    with self.driver.session() as session:
                        res_achados = session.run(q_achados, ids=achados_ids)
                        for r in res_achados:
                            node_md.append(f"- **{r['name']}** (Fonte: {r['arquivo_origem']}, Pág: {r['pagina']})")
                            node_md.append(f"  - Achado: {r['texto']}")
                            node_md.append(f"  - Evidência: *{r['evidencia']}*")
                
                reports.append("\n".join(node_md))
                
        return "\n\n---\n\n".join(reports)

    def obter_estatisticas(self) -> str:
        """Retorna estatísticas gerais do Neo4j em Markdown."""
        if not self.driver: return "Erro: Sem conexão com Neo4j."
        
        q_stats = """
        MATCH (n)
        RETURN labels(n)[0] AS type, count(n) AS count
        """
        q_edges = "MATCH ()-[r]->() RETURN count(r) AS total_edges"
        
        type_counts = defaultdict(int)
        total_edges = 0
        
        with self.driver.session() as session:
            for record in session.run(q_stats):
                if record["type"]:
                    type_counts[record["type"]] += record["count"]
            total_edges = session.run(q_edges).single()["total_edges"]
            
        stats = [
            "### Estatísticas do Grafo de Conhecimento (Neo4j)",
            f"- **Total de Nós**: {sum(type_counts.values())}",
            f"- **Total de Relações Únicas (Arestas)**: {total_edges}"
        ]
        for ntype, count in type_counts.items():
            stats.append(f"  - Nós do tipo `{ntype}`: {count}")
            
        return "\n".join(stats)
