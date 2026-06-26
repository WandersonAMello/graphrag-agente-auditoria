import json
import os
from collections import defaultdict
import networkx as nx

class GraphRAGIndex:
    def __init__(self, json_path: str, estrutural_path: str = None):
        self.json_path = json_path
        self.estrutural_path = estrutural_path
        # Inicializa um grafo não-direcionado do NetworkX
        self.grafo = nx.Graph()
        self._carregar_dados()

    # --- 1. Ingestão e Montagem (Tradução de Linhas para Nós) ---
    def _carregar_dados(self):
        if not os.path.exists(self.json_path):
            raise FileNotFoundError(f"Arquivo JSON não encontrado no caminho: {self.json_path}")
            
        with open(self.json_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        meta_nos = {}
        if self.estrutural_path and os.path.exists(self.estrutural_path):
            with open(self.estrutural_path, 'r', encoding='utf-8') as f:
                dados_estruturais = json.load(f)
                for no in dados_estruturais.get("nos", []):
                    # Indexa pelo rotulo (nome) minúsculo para facilitar o match
                    meta_nos[no.get("rotulo", "").strip().lower()] = no

        for idx, item in enumerate(data):
            achado_id = f"Achado_{idx}"
            achado_text = item.get("achado") or ""
            problema = item.get("problema") or ""
            recomendacao = item.get("recomendacao") or ""
            orgao = item.get("orgao") or ""
            evidencia = item.get("evidencia") or ""
            pagina = item.get("pagina")
            arquivo_origem = item.get("arquivo_origem") or ""

            # 1. Adicionar nó do Achado com propriedades detalhadas
            self.grafo.add_node(
                achado_id,
                name=f"Achado #{idx + 1}",
                type="Achado",
                texto=achado_text,
                evidencia=evidencia,
                pagina=pagina,
                arquivo_origem=arquivo_origem
            )

            # 2. Adicionar nó do Órgão e criar aresta
            if orgao and orgao.strip().lower() != "não identificado":
                orgao_clean = orgao.strip()
                orgao_id = f"Orgao_{orgao_clean.replace(' ', '_')}"
                if orgao_id not in self.grafo:
                    metrica = meta_nos.get(orgao_clean.lower(), {})
                    self.grafo.add_node(
                        orgao_id, 
                        name=orgao_clean, 
                        type="Orgao",
                        comunidade=metrica.get("comunidade"),
                        centralidade_grau=metrica.get("centralidade_grau", 0.0),
                        centralidade_intermediacao=metrica.get("centralidade_intermediacao", 0.0)
                    )
                self.grafo.add_edge(achado_id, orgao_id, relation="CONSTATADO_EM")

            # 3. Adicionar nó do Problema e criar aresta
            if problema and problema.strip():
                prob_clean = problema.strip()
                prob_id = f"Problema_{hash(prob_clean) & 0xffffffff}"
                if prob_id not in self.grafo:
                    self.grafo.add_node(prob_id, name=prob_clean, type="Problema")
                self.grafo.add_edge(achado_id, prob_id, relation="APRESENTA_PROBLEMA")

            # 4. Adicionar nó da Recomendação e criar aresta
            if recomendacao and recomendacao.strip():
                rec_clean = recomendacao.strip()
                rec_id = f"Recomendacao_{hash(rec_clean) & 0xffffffff}"
                if rec_id not in self.grafo:
                    self.grafo.add_node(rec_id, name=rec_clean, type="Recomendacao")
                self.grafo.add_edge(achado_id, rec_id, relation="SUGERE_RECOMENDACAO")

            # 5. Adicionar nó do Documento e criar aresta
            if arquivo_origem and arquivo_origem.strip():
                doc_clean = arquivo_origem.strip()
                doc_id = f"Documento_{doc_clean.replace('.', '_')}"
                if doc_id not in self.grafo:
                    self.grafo.add_node(doc_id, name=doc_clean, type="Documento")
                self.grafo.add_edge(achado_id, doc_id, relation="EXTRAIDO_DE")

    # --- 2. Ferramentas de "Query" Estrutural (As Buscas) ---
    def buscar_nos(self, termo: str) -> list:
        """Busca nós que correspondam textualmente ao termo consultado (no nome ou atributos)."""
        termo_lower = termo.lower()
        resultados = []
        for no_id, dados in self.grafo.nodes(data=True):
            # Buscar no nome
            match = termo_lower in dados.get("name", "").lower()
            
            # Buscar nos outros atributos (texto do achado, evidência, etc.)
            if not match:
                for k, v in dados.items():
                    if k not in ("name", "type") and v and termo_lower in str(v).lower():
                        match = True
                        break
            
            if match:
                propriedades = {k: v for k, v in dados.items() if k not in ("name", "type")}
                resultados.append({
                    "id": no_id,
                    "name": dados.get("name"),
                    "type": dados.get("type"),
                    "properties": propriedades
                })
        return resultados

    def obter_todos_achados_por_programa(self, palavra_chave_programa: str) -> str:
        """
        Varredura global: retorna TODOS os Achados do grafo cujo documento de origem
        contenha o termo informado (ex: 'pnae', 'bpc', 'aps', 'abono').
        Agrupa os resultados por Problema, Achado, Evidência, Recomendação e Órgão.
        Use esta ferramenta quando a pergunta exigir uma visão completa e agregada
        de um programa ou política pública.
        """
        keyword_lower = palavra_chave_programa.lower()
        achados = []

        for node_id, data in self.grafo.nodes(data=True):
            if data.get("type") != "Achado":
                continue
            origem = data.get("arquivo_origem", "") or ""
            texto = data.get("texto", "") or ""
            evidencia = data.get("evidencia", "") or ""
            if keyword_lower not in origem.lower() and keyword_lower not in texto.lower() and keyword_lower not in evidencia.lower():
                continue

            # Coletar vizinhos
            orgao = ""
            problema = ""
            recomendacao = ""
            for neighbor in self.grafo.neighbors(node_id):
                ntype = self.grafo.nodes[neighbor].get("type")
                nname = self.grafo.nodes[neighbor].get("name", "")
                if ntype == "Orgao":
                    orgao = nname
                elif ntype == "Problema":
                    problema = nname
                elif ntype == "Recomendacao":
                    recomendacao = nname

            achados.append({
                "name": data.get("name"),
                "texto": texto,
                "evidencia": evidencia,
                "pagina": data.get("pagina"),
                "arquivo_origem": origem,
                "orgao": orgao,
                "problema": problema,
                "recomendacao": recomendacao,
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
        e Órgãos envolvidos nos achados de um programa (filtrado por palavra-chave
        no documento de origem, ex: 'pnae', 'bpc', 'previdurb').
        Use esta ferramenta para entender o panorama geral de um programa.
        """
        keyword_lower = palavra_chave_programa.lower()
        problemas = set()
        recomendacoes = set()
        orgaos = set()
        count = 0

        for node_id, data in self.grafo.nodes(data=True):
            if data.get("type") != "Achado":
                continue
            origem = data.get("arquivo_origem", "") or ""
            if keyword_lower not in origem.lower():
                continue
            count += 1
            for neighbor in self.grafo.neighbors(node_id):
                ntype = self.grafo.nodes[neighbor].get("type")
                nname = self.grafo.nodes[neighbor].get("name", "")
                if ntype == "Problema":
                    problemas.add(nname)
                elif ntype == "Recomendacao":
                    recomendacoes.add(nname)
                elif ntype == "Orgao":
                    orgaos.add(nname)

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
        """Retorna todos os vizinhos diretos e suas relações para um determinado nó usando NetworkX."""
        connections = []
        if node_id in self.grafo:
            for neighbor in self.grafo.neighbors(node_id):
                edge_data = self.grafo.get_edge_data(node_id, neighbor)
                neighbor_node = self.grafo.nodes[neighbor]
                connections.append({
                    "target_id": neighbor,
                    "target_name": neighbor_node.get("name"),
                    "target_type": neighbor_node.get("type"),
                    "relation": edge_data.get("relation", "RELACIONADO")
                })
        return connections

    # --- 3. Geração de Relatórios (Markdown) ---
    def obter_subgrafo_local_markdown(self, node_id: str) -> str:
        """Retorna uma representação legível em Markdown do nó e seus vizinhos imediatos."""
        if node_id not in self.grafo:
            return f"Nó '{node_id}' não encontrado."
            
        node = self.grafo.nodes[node_id]
        md = [f"### Nó: {node['name']} ({node['type']})"]
        
        # Propriedades do nó
        props = {k: v for k, v in node.items() if k not in ("name", "type")}
        if props:
            md.append("**Propriedades:**")
            for k, v in props.items():
                if v is not None:
                    md.append(f"- **{k.capitalize()}**: {v}")
            md.append("")
            
        # Conexões
        connections = self.get_node_connections(node_id)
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
                    for conn in achados_conectados[:10]:
                        achado_node = self.grafo.nodes[conn["target_id"]]
                        # Texto completo — sem truncamento para preservar rastreabilidade
                        node_md.append(f"- **{conn['target_name']}** (Fonte: {achado_node.get('arquivo_origem','N/A')}, Pág: {achado_node.get('pagina','N/A')})")
                        node_md.append(f"  - Achado: {achado_node.get('texto', '')}")
                        node_md.append(f"  - Evidência: *{achado_node.get('evidencia', '')}*")
                
                reports.append("\n".join(node_md))
                
        return "\n\n---\n\n".join(reports)

    def encontrar_caminho_entre_entidades(self, query_a: str, query_b: str) -> str:
        """
        Calcula o caminho mais curto (se houver) no grafo do NetworkX entre duas entidades
        encontradas por termos de busca. Útil para descobrir conexões indiretas.
        """
        nodes_a = self.buscar_nos(query_a)
        nodes_b = self.buscar_nos(query_b)
        
        if not nodes_a:
            return f"Nenhuma entidade correspondente a '{query_a}' foi encontrada."
        if not nodes_b:
            return f"Nenhuma entidade correspondente a '{query_b}' foi encontrada."
            
        node_id_a = nodes_a[0]["id"]
        node_id_b = nodes_b[0]["id"]
        
        try:
            # Algoritmo de Dijkstra/BFS do NetworkX para encontrar o caminho mais curto
            path = nx.shortest_path(self.grafo, source=node_id_a, target=node_id_b)
            path_desc = []
            for i in range(len(path)):
                node_id = path[i]
                node_data = self.grafo.nodes[node_id]
                path_desc.append(f"({node_data.get('type')}) **{node_data.get('name')}**")
                
                if i < len(path) - 1:
                    edge_data = self.grafo.get_edge_data(node_id, path[i+1])
                    path_desc.append(f"  --[{edge_data.get('relation')}]-->  ")
                    
            return f"### Caminho de Relação Encontrado:\n" + "".join(path_desc)
        except nx.NetworkXNoPath:
            return f"Não há caminho direto ou indireto conectando '{nodes_a[0]['name']}' e '{nodes_b[0]['name']}' no grafo."
        except Exception as e:
            return f"Erro ao calcular o caminho: {e}"

    def obter_estatisticas(self) -> str:
        """Retorna estatísticas gerais do grafo em Markdown."""
        type_counts = defaultdict(int)
        for _, data in self.grafo.nodes(data=True):
            type_counts[data["type"]] += 1
            
        total_edges = self.grafo.number_of_edges()
        
        stats = [
            "### Estatísticas do Grafo de Conhecimento (NetworkX)",
            f"- **Total de Nós**: {self.grafo.number_of_nodes()}",
            f"- **Total de Relações Únicas (Arestas)**: {total_edges}"
        ]
        for ntype, count in type_counts.items():
            stats.append(f"  - Nós do tipo `{ntype}`: {count}")
            
        orgaos = [data["name"] for _, data in self.grafo.nodes(data=True) if data["type"] == "Orgao"]
        if orgaos:
            stats.append(f"- **Órgãos Identificados**: {', '.join(sorted(orgaos))}")
            
        docs = [data["name"] for _, data in self.grafo.nodes(data=True) if data["type"] == "Documento"]
        if docs:
            stats.append(f"- **Documentos de Origem**: {', '.join(sorted(docs))}")

        return "\n".join(stats)
