# -*- coding: utf-8 -*-
"""
GraphRAG — Rede de Conhecimento dos Achados de Auditoria (CMAG 2020)
====================================================================
Pipeline completo e reproduzível que gera, a partir de um JSON de achados
(campos: problema, achado, recomendacao, orgao, evidencia, pagina, arquivo_origem):

  1. Extração/normalização de entidades (programa, órgão, tema)
  2. Construção da rede tripartida Programa x Órgão x Tema (NetworkX)
  3. Detecção de comunidades (Louvain) + centralidades
  4. Visualizações:
       - rede acadêmica (Kamada-Kawai, fundo branco, paleta Dark2)
       - rede por comunidade (spring, fundo branco)
       - heatmap Programa x Tema
       - rede interativa (pyvis, HTML)
       - diagrama de fluxo achado->recomendação->órgão (Graphviz)
  5. Exportações: JSON, CSV, GraphML e GEXF (p/ Gephi/Neo4j)

Dependências:
    pip install networkx matplotlib pandas python-louvain pyvis adjustText graphviz
    # binário do Graphviz: sudo apt-get install graphviz   (fornece o 'dot')

Uso:
    python graphrag_pipeline.py caminho/para/resultado_entidades_final.json  saida/
"""

import os, sys, json, re, textwrap, unicodedata, pickle
from collections import Counter, defaultdict

import networkx as nx
import pandas as pd
import community as community_louvain          # python-louvain
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

# ----------------------------------------------------------------------------
# 0. Helpers
# ----------------------------------------------------------------------------
def deaccent(s: str) -> str:
    if not s:
        return ""
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()


def wrap(t: str, w: int = 46, maxlen: int = 200) -> str:
    t = " ".join((t or "").split())
    if len(t) > maxlen:
        t = t[:maxlen].rsplit(" ", 1)[0] + "…"
    return "\n".join(textwrap.wrap(t, w))


# ----------------------------------------------------------------------------
# 1. Extração / normalização de entidades
# ----------------------------------------------------------------------------
PROG_MAP = {
    "pnae": "PNAE", "bpc": "BPC", "previdurb": "PREVIDURB", "sisceab": "SISCEAB",
    "abono": "Abono Salarial", "aps": "APS", "pbf": "Bolsa Familia", "mac": "MAC-Saude",
}
# rótulos curtos usados no diagrama de fluxo (estilo "[Programa] ...")
PROG_FLOW = {**PROG_MAP, "previdurb": "Previdência", "pbf": "Bolsa Família", "mac": "MAC/SUS"}


def programa(arquivo: str, table=PROG_MAP) -> str:
    a = deaccent(arquivo)
    for k, v in table.items():
        if k in a:
            return v
    return arquivo


def orgao(o: str):
    """Normaliza/agrupa nomes de órgãos. Retorna None se 'não identificado'."""
    n = deaccent(o)
    if "nao identificado" in n or n.strip() == "":
        return None
    if "inss" in n: return "INSS"
    if "cgu" in n: return "CGU"
    if "fnde" in n: return "FNDE"
    if "snas" in n: return "SNAS"
    if "senarc" in n: return "Senarc/MC"
    if "dataprev" in n or "tecnologia e inform" in n: return "Dataprev"
    if "previdurb" in n: return "Previdurb"
    if "sisceab" in n: return "SISCEAB(gestor)"
    if "aeronautica" in n: return "Comando da Aeronautica"
    if "semag" in n or "macroavaliacao" in n: return "Semag/TCU"
    if "cmap" in n: return "CMAP"
    if "uems" in n: return "UEMS"
    if "mec" in n and "cidadania" not in n and "saude" not in n: return "MEC"
    if ("cidadania" in n or "mds" in n) and ("educac" in n or "saude" in n or "mec" in n or " ms" in n):
        return "MC + MEC + MS"
    if "cidadania" in n or "mds" in n or n == "mc": return "Min. Cidadania"
    if "previdencia" in n: return "Sec. Previdencia/ME"
    if "trabalho" in n: return "Sec. Trabalho/ME"
    if "fazenda" in n: return "Sec. Fazenda/ME"
    if "saude" in n: return "Min. Saude"
    return (o or "").strip()


# Taxonomia de temas (classificação determinística por palavras-chave)
THEMES = {
    "Governanca & Controle Interno":
        ["governanca", "controle interno", "controle adequado", "gestao", "acompanhamento",
         "fluxos formalizados", "alta administracao", "articulacao institucional", "modelo de governanca"],
    "Integracao & Qualidade de Dados":
        ["cadunico", "cadastro unico", "registro", "dados", "obito", "cpf", "remuneracoes",
         "indicadores", "inconsistencia", "informacoes", "aliquota"],
    "Cobertura, Focalizacao & Equidade":
        ["subcobertura", "cobertura", "equitativa", "desigualdade", "deficiencia", "focaliz",
         "distribuicao geografica", "populacao", "representatividade", "subgrupos"],
    "Financiamento & Gestao Orcamentaria":
        ["orcament", "financiamento", "gestao financeira", "recursos financeiros", "recursos",
         "poupanca", "patrimonio", "reajuste", "progressividade", "perda de recursos"],
    "Monitoramento, Avaliacao & Impacto":
        ["monitoramento", "avaliacao", "efetividade", "impacto", "evidencias", "efeitos",
         "empregabilidade", "estrutura logica"],
    "Condicionalidades & Acompanhamento":
        ["condicionalidade", "descumprimento", "recursos apresentados", "julgamento"],
    "Elegibilidade & Conceitos":
        ["conceito", "familia", "elegibilidade", "criterios", "restritiv", "objetivos do programa",
         "compra minima", "agricultura familiar", "in-work"],
    "Seguranca Cibernetica & Riscos":
        ["cibernetic", "ataques", "inseguranca", "irregularidade", "risco", "militar",
         "trafego aereo", "espaco aereo"],
    "Transparencia & Controle Social":
        ["transparencia", "controle social", "participacao", "organizacao formal", "documentacao"],
    "Operacionalizacao & Atendimento":
        ["atendimento", "operacional", "tempestiv", "complexos", "concessao", "pericia",
         "operacionalizacao", "implementacao", "distorcoes", "subestimativa", "manutencao indevida"],
}


def classify(d: dict):
    """Retorna até 2 temas dominantes para um achado (1 principal + 1 secundário)."""
    txt = deaccent(d["problema"] + " " + d.get("achado", "") + " " + d.get("recomendacao", ""))
    scores = {}
    for theme, kws in THEMES.items():
        c = sum(txt.count(deaccent(k)) for k in kws)
        if c:
            scores[theme] = c
    if not scores:
        return ["Outros"]
    mx = max(scores.values())
    top = [t for t, c in sorted(scores.items(), key=lambda x: -x[1]) if c >= mx][:1]
    second = [t for t, c in sorted(scores.items(), key=lambda x: -x[1]) if 0 < c < mx][:1]
    return top + second


# ----------------------------------------------------------------------------
# 2. Construção da rede + 3. comunidades/centralidades
# ----------------------------------------------------------------------------
def build_graph(data):
    G = nx.Graph()
    node_type = {}
    records = []
    prog_count, org_count, theme_count = Counter(), Counter(), Counter()

    for i, d in enumerate(data):
        p = programa(d["arquivo_origem"]); prog_count[p] += 1
        o = orgao(d["orgao"])
        themes = classify(d)
        records.append(dict(idx=i, programa=p, orgao=o, temas=themes, problema=d["problema"]))

        pnode = f"PROG::{p}"; node_type[pnode] = "programa"; G.add_node(pnode)
        if o:
            onode = f"ORG::{o}"; node_type[onode] = "orgao"; org_count[o] += 1; G.add_node(onode)
            w = G[pnode][onode]["weight"] + 1 if G.has_edge(pnode, onode) else 1
            G.add_edge(pnode, onode, weight=w, kind="prog-org")
        for t in themes:
            tnode = f"TEMA::{t}"; node_type[tnode] = "tema"; theme_count[t] += 1; G.add_node(tnode)
            w = G[pnode][tnode]["weight"] + 1 if G.has_edge(pnode, tnode) else 1
            G.add_edge(pnode, tnode, weight=w, kind="prog-tema")
            if o:
                w2 = G[onode][tnode]["weight"] + 1 if G.has_edge(onode, tnode) else 1
                G.add_edge(onode, tnode, weight=w2, kind="org-tema")

    part = community_louvain.best_partition(G, weight="weight", random_state=42)
    mod = community_louvain.modularity(part, G, weight="weight")
    deg = nx.degree_centrality(G)
    btw = nx.betweenness_centrality(G, weight="weight")
    return dict(G=G, node_type=node_type, part=part, mod=mod, deg=deg, btw=btw,
                records=records, prog_count=prog_count, org_count=org_count, theme_count=theme_count)


# ----------------------------------------------------------------------------
# 4a. Rede acadêmica (Kamada-Kawai, fundo branco, paleta Dark2)
# ----------------------------------------------------------------------------
def plot_academic(st, out):
    from adjustText import adjust_text
    G, part, nt, deg, mod = st["G"], st["part"], st["node_type"], st["deg"], st["mod"]
    lab = lambda n: n.split("::")[1]
    shape = {"programa": "s", "orgao": "o", "tema": "^"}
    DARK2 = ["#1b9e77", "#d95f02", "#7570b3", "#e7298a", "#66a61e", "#e6ab02", "#a6761d"]
    comm_label = {0: "C0 · BPC / dados", 1: "C1 · Bolsa Família / condicionalidades",
                  2: "C2 · PREVIDURB+SISCEAB / governança-risco",
                  3: "C3 · PNAE+Abono / elegibilidade-finanças", 4: "C4 · APS+MAC / saúde"}
    plt.rcParams.update({"font.family": "serif", "font.serif": ["DejaVu Serif"]})
    pos = nx.kamada_kawai_layout(G, weight="weight")
    fig, ax = plt.subplots(figsize=(15, 10.5)); fig.patch.set_facecolor("white"); ax.set_facecolor("white")
    for u, v, dd in G.edges(data=True):
        ax.plot([pos[u][0], pos[v][0]], [pos[u][1], pos[v][1]],
                color="#9aa0a6", lw=0.3 + dd["weight"] * 0.35, alpha=0.55, zorder=1)
    for n in G.nodes():
        ax.scatter(*pos[n], s=240 + deg[n] * 4200, c=DARK2[part[n] % len(DARK2)],
                   marker=shape[nt[n]], edgecolors="#333", linewidths=0.8, zorder=3, alpha=0.95)
    txts = []
    for n in G.nodes():
        fw = "bold" if nt[n] == "programa" else "normal"
        fs = 11.5 if nt[n] == "programa" else (10 if nt[n] == "tema" else 8)
        sty = "italic" if nt[n] == "orgao" else "normal"
        txts.append(ax.text(pos[n][0], pos[n][1], lab(n), ha="center", va="center",
                            fontsize=fs, color="#1a1a1a", fontweight=fw, style=sty, zorder=4))
    adjust_text(txts, ax=ax, expand_points=(1.5, 1.7),
                arrowprops=dict(arrowstyle="-", color="#b0b0b0", lw=0.5))
    l1 = ax.legend(handles=[
        Line2D([0], [0], marker="s", color="w", markerfacecolor="#666", markersize=11, label="Programa", lw=0),
        Line2D([0], [0], marker="^", color="w", markerfacecolor="#666", markersize=11, label="Tema", lw=0),
        Line2D([0], [0], marker="o", color="w", markerfacecolor="#666", markersize=10, label="Órgão", lw=0)],
        loc="upper left", title="Tipo de nó", fontsize=9.5, title_fontsize=10, framealpha=1, edgecolor="#bbb")
    ax.add_artist(l1)
    ax.legend(handles=[Line2D([0], [0], marker="o", color="w", markerfacecolor=DARK2[c % len(DARK2)],
              markersize=10, label=comm_label.get(c, f"C{c}"), lw=0) for c in sorted(set(part.values()))],
              loc="lower left", title="Comunidade (Louvain)", fontsize=8.8, title_fontsize=9.5,
              framealpha=1, edgecolor="#bbb")
    for s in ax.spines.values():
        s.set_edgecolor("#cccccc"); s.set_linewidth(0.8)
    ax.set_xticks([]); ax.set_yticks([])
    ax.set_title("Figura 1. Rede de conhecimento dos achados de auditoria (CMAG 2020): "
                 "relações entre programas, órgãos e temas.", fontsize=12.5, pad=14, loc="left", color="#111")
    ax.text(0, -0.04, f"Nós N={G.number_of_nodes()}, arestas={G.number_of_edges()}; "
            f"comunidades por modularidade (Louvain, Q={mod:.2f}). Tamanho do nó ∝ centralidade de grau.",
            transform=ax.transAxes, fontsize=8.5, color="#555", va="top")
    plt.tight_layout()
    plt.savefig(os.path.join(out, "grafo_academico.png"), dpi=200, facecolor="white", bbox_inches="tight")
    plt.close()
    plt.rcParams.update({"font.family": "sans-serif"})  # reset


# ----------------------------------------------------------------------------
# 4b. Heatmap Programa x Tema
# ----------------------------------------------------------------------------
def plot_heatmap(st, out):
    records, theme_count = st["records"], st["theme_count"]
    progs = sorted({r["programa"] for r in records})
    temas = [t for t, _ in theme_count.most_common() if t != "Outros"]
    M = pd.DataFrame(0, index=temas, columns=progs)
    for r in records:
        for t in r["temas"]:
            if t in M.index:
                M.loc[t, r["programa"]] += 1
    fig, ax = plt.subplots(figsize=(12, 8))
    im = ax.imshow(M.values, cmap="YlOrRd", aspect="auto")
    ax.set_xticks(range(len(progs))); ax.set_xticklabels(progs, rotation=35, ha="right", fontsize=10)
    ax.set_yticks(range(len(temas))); ax.set_yticklabels(temas, fontsize=10)
    mx = M.values.max()
    for i in range(len(temas)):
        for j in range(len(progs)):
            v = M.values[i, j]
            if v:
                ax.text(j, i, int(v), ha="center", va="center",
                        color="white" if v >= mx * 0.55 else "#333", fontsize=10, fontweight="bold")
    cb = plt.colorbar(im, fraction=0.035, pad=0.02); cb.set_label("nº de achados", fontsize=10)
    ax.set_title("Matriz Programa × Tema — onde se concentram os achados", fontsize=14, fontweight="bold", pad=14)
    plt.tight_layout()
    plt.savefig(os.path.join(out, "heatmap_programa_tema.png"), dpi=160)
    plt.close()


# ----------------------------------------------------------------------------
# 4c. Rede interativa (pyvis -> HTML)
# ----------------------------------------------------------------------------
def plot_interactive(st, out):
    from pyvis.network import Network
    G, part, nt, deg = st["G"], st["part"], st["node_type"], st["deg"]
    lab = lambda n: n.split("::")[1]
    PAL = ["#E8590C", "#1971C2", "#2F9E44", "#9C36B5", "#E03131", "#0B7285", "#F08C00"]
    SHAPE = {"programa": "square", "orgao": "dot", "tema": "triangle"}
    net = Network(height="780px", width="100%", bgcolor="#0d1117", font_color="#e6edf3",
                  notebook=False, cdn_resources="in_line")
    net.barnes_hut(gravity=-9000, central_gravity=0.3, spring_length=130, spring_strength=0.02)
    for n in G.nodes():
        t = nt[n]; size = 16 + deg[n] * 120 if t != "programa" else 30 + deg[n] * 100
        net.add_node(n, label=lab(n), color=PAL[part[n] % len(PAL)], shape=SHAPE[t], size=size,
                     title=f"<b>{lab(n)}</b><br>tipo: {t}<br>comunidade: {part[n]}<br>grau: {deg[n]:.2f}",
                     font={"size": 22 if t == "programa" else (18 if t == "tema" else 13)})
    for u, v, d in G.edges(data=True):
        net.add_edge(u, v, value=d["weight"], color="#3a4250", title=f"{d['kind']} (peso {d['weight']})")
    net.set_options('{"interaction":{"hover":true,"navigationButtons":true},'
                    '"physics":{"stabilization":{"iterations":350}}}')
    path = os.path.join(out, "grafo_interativo.html")
    net.save_graph(path)


# ----------------------------------------------------------------------------
# 4d. Diagrama de fluxo achado -> recomendação -> órgão (Graphviz)
#     filter_fn(d) -> bool decide quais achados entram (ex.: tema governança)
# ----------------------------------------------------------------------------
def plot_flow(data, out, name="grafo_fluxo_governanca", titulo="governança", filter_fn=None):
    from graphviz import Digraph
    if filter_fn is None:
        def filter_fn(d):
            txt = deaccent(d["problema"] + " " + d.get("achado", "") + " " + d.get("recomendacao", ""))
            return any(k in txt for k in ["governan", "controle interno", "monitoramento e",
                       "acompanhamento", "reavaliacao", "coordenacao das acoes", "fluxos",
                       "plano de acao", "estrutur"])
    sel = [d for d in data if filter_fn(d)]
    g = Digraph(name, format="png")
    g.attr(rankdir="LR", bgcolor="white", fontname="Helvetica",
           label=f"Subgrafo — '{titulo}' ({len(sel)} achados)\\nfiltrado do JSON de entrada",
           labelloc="t", fontsize="20")
    g.attr("node", fontname="Helvetica", fontsize="10")
    g.attr("edge", fontname="Helvetica", fontsize="9", color="#555555", arrowsize="0.7")
    orgs = {}
    for i, d in enumerate(sel):
        a_id, r_id = f"a{i}", f"r{i}"
        prog = programa(d["arquivo_origem"], table=PROG_FLOW)
        g.node(a_id, f"[{prog}] " + wrap(d["achado"] or d["problema"]),
               shape="box", style="filled,rounded", fillcolor="#FCE5CD", color="#E8A33D")
        g.node(r_id, wrap(d["recomendacao"]),
               shape="note", style="filled", fillcolor="#D9EAD3", color="#7FA86B")
        g.edge(a_id, r_id, label="leva a")
        o = orgao(d["orgao"])
        if o:
            if o not in orgs:
                orgs[o] = f"o{len(orgs)}"
                g.node(orgs[o], o, shape="component", style="filled", fillcolor="#CFE2F3", color="#5B8FBF")
            g.edge(r_id, orgs[o], label="dirigida a")
        else:
            if "__NI__" not in orgs:
                orgs["__NI__"] = "oni"
                g.node("oni", "Órgão não\nidentificado", shape="component", style="filled",
                       fillcolor="#EEEEEE", color="#AAAAAA", fontcolor="#888888")
            g.edge(r_id, "oni", label="dirigida a", style="dashed", color="#bbbbbb")
    base = os.path.join(out, name)
    g.render(base, cleanup=True)                 # PNG
    g.format = "svg"; g.render(base, cleanup=True)  # SVG


# ----------------------------------------------------------------------------
# 5. Exportações (JSON, CSV, GraphML, GEXF)
# ----------------------------------------------------------------------------
def export_data(st, out):
    G, part, nt, deg, btw, records = (st["G"], st["part"], st["node_type"],
                                      st["deg"], st["btw"], st["records"])
    lab = lambda n: n.split("::")[1]

    payload = {
        "meta": {"achados": len(records), "nos": G.number_of_nodes(), "arestas": G.number_of_edges(),
                 "comunidades": len(set(part.values())), "modularidade": round(st["mod"], 3)},
        "nos": [{"id": n, "rotulo": lab(n), "tipo": nt[n], "comunidade": part[n],
                 "centralidade_grau": round(deg[n], 3), "centralidade_intermediacao": round(btw[n], 3)}
                for n in G.nodes()],
        "arestas": [{"origem": u, "destino": v, "peso": d["weight"], "tipo": d["kind"]}
                    for u, v, d in G.edges(data=True)],
        "achados_classificados": [{"idx": r["idx"], "programa": r["programa"], "orgao": r["orgao"],
                                   "temas": r["temas"], "problema": r["problema"]} for r in records],
    }
    json.dump(payload, open(os.path.join(out, "graphrag_resultado.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)

    import csv
    with open(os.path.join(out, "achados_classificados.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f); w.writerow(["idx", "programa", "orgao", "tema_1", "tema_2", "problema"])
        for r in records:
            t = r["temas"] + ["", ""]
            w.writerow([r["idx"], r["programa"], r["orgao"] or "nao identificado", t[0], t[1], r["problema"]])

    # GraphML / GEXF — atributos legíveis no Gephi/Neo4j
    H = nx.Graph()
    for n in G.nodes():
        H.add_node(lab(n), tipo=nt[n], comunidade=int(part[n]),
                   grau=float(deg[n]), intermediacao=float(btw[n]))
    for u, v, d in G.edges(data=True):
        H.add_edge(lab(u), lab(v), weight=int(d["weight"]), kind=d["kind"])
    nx.write_graphml(H, os.path.join(out, "grafo.graphml"))
    nx.write_gexf(H, os.path.join(out, "grafo.gexf"))


# ----------------------------------------------------------------------------
# main
# ----------------------------------------------------------------------------
def main():
    default_src = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "GraphRAG", "resultado_entidades_final.json")
    default_out = os.path.dirname(os.path.abspath(__file__))
    
    src = sys.argv[1] if len(sys.argv) > 1 else default_src
    out = sys.argv[2] if len(sys.argv) > 2 else default_out
    os.makedirs(out, exist_ok=True)

    data = json.load(open(src, encoding="utf-8"))
    st = build_graph(data)

    print(f"Nós={st['G'].number_of_nodes()} arestas={st['G'].number_of_edges()} "
          f"comunidades={len(set(st['part'].values()))} Q={st['mod']:.3f}")

    plot_academic(st, out)
    plot_heatmap(st, out)
    plot_interactive(st, out)
    plot_flow(data, out)              # subgrafo de governança (PNG + SVG)
    export_data(st, out)
    print("OK — arquivos gerados em:", os.path.abspath(out))


if __name__ == "__main__":
    main()
