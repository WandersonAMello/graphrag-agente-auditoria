"""
embeddings.py
=============
Calcula e persiste embeddings dos nos Achado do grafo usando
a API Google Generative AI (text-embedding-004).
Fornece busca semantica por similaridade cosseno.
"""

import json
import os
import time
import math
from typing import Optional

try:
    import numpy as np
    _NP_AVAILABLE = True
except ImportError:
    _NP_AVAILABLE = False

DEFAULT_CACHE_SUFFIX = "_embeddings_cache.json"
EMBEDDING_MODEL = "gemini-embedding-001"
EMBEDDING_DIM = 3072  # dimensao do gemini-embedding-001


def _get_cache_path(json_path: str) -> str:
    base = os.path.splitext(json_path)[0]
    return base + DEFAULT_CACHE_SUFFIX


def _cosine_similarity(a, b) -> float:
    if _NP_AVAILABLE:
        va = np.array(a, dtype=float)
        vb = np.array(b, dtype=float)
        norm_a = np.linalg.norm(va)
        norm_b = np.linalg.norm(vb)
        if norm_a == 0 or norm_b == 0:
            return 0.0
        return float(np.dot(va, vb) / (norm_a * norm_b))
    else:
        dot = sum(x * y for x, y in zip(a, b))
        norm_a = math.sqrt(sum(x ** 2 for x in a))
        norm_b = math.sqrt(sum(x ** 2 for x in b))
        if norm_a == 0 or norm_b == 0:
            return 0.0
        return dot / (norm_a * norm_b)


# --- 1. Criação de Embeddings (Vetorização) ---
def _embed_texts_google(texts: list, api_key: str) -> list:
    from google import genai
    client = genai.Client(api_key=api_key)
    embeddings = []
    batch_size = 20

    for i in range(0, len(texts), batch_size):
        batch = texts[i: i + batch_size]
        n_batches = math.ceil(len(texts) / batch_size)
        print(f"  [Embeddings] Lote {i // batch_size + 1}/{n_batches} ({len(batch)} itens)...")
        try:
            response = client.models.embed_content(model=EMBEDDING_MODEL, contents=batch)
            for emb in response.embeddings:
                embeddings.append(list(emb.values))
        except Exception as e:
            print(f"  [WARN] Erro no lote {i}-{i+batch_size}: {e}. Usando vetor zero.")
            for _ in batch:
                embeddings.append([0.0] * EMBEDDING_DIM)
        time.sleep(0.4)

    return embeddings


class EmbeddingIndex:
    """Indice de embeddings semanticos para os nos Achado do grafo."""

    def __init__(self, json_path: str, api_key: Optional[str] = None):
        self.json_path = json_path
        self.cache_path = _get_cache_path(json_path)
        self.api_key = api_key or os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
        self._index: list = []
        self._built = False

    # --- 2. Cacheamento (Economia e Velocidade) ---
    def construir_ou_carregar(self, force_rebuild: bool = False) -> int:
        if not force_rebuild and os.path.exists(self.cache_path):
            print(f"[Embeddings] Carregando cache: {self.cache_path}")
            with open(self.cache_path, "r", encoding="utf-8") as f:
                self._index = json.load(f)
            self._built = True
            print(f"[Embeddings] {len(self._index)} itens carregados.")
            return len(self._index)

        print("[Embeddings] Calculando embeddings (primeira vez, pode demorar ~1 min)...")
        if not self.api_key:
            raise ValueError("GEMINI_API_KEY nao encontrada.")
        self._build_index()
        with open(self.cache_path, "w", encoding="utf-8") as f:
            json.dump(self._index, f, ensure_ascii=False, indent=2)
        self._built = True
        print(f"[Embeddings] {len(self._index)} embeddings calculados e salvos em {self.cache_path}")
        return len(self._index)

    def _build_index(self):
        with open(self.json_path, "r", encoding="utf-8") as f:
            entities = json.load(f)

        records = []
        texts = []

        for i, ent in enumerate(entities):
            achado = ent.get("achado") or ""
            evidencia = ent.get("evidencia") or ""
            problema = ent.get("problema") or ""
            recomendacao = ent.get("recomendacao") or ""
            orgao = ent.get("orgao") or ""
            arquivo = ent.get("arquivo_origem") or ""
            pagina = ent.get("pagina")

            texto_completo = (
                f"Achado: {achado}. "
                f"Problema: {problema}. "
                f"Evidencia: {evidencia}. "
                f"Recomendacao: {recomendacao}. "
                f"Orgao: {orgao}."
            )

            records.append({
                "id": f"Achado_{i}",
                "achado": achado,
                "evidencia": evidencia,
                "problema": problema,
                "recomendacao": recomendacao,
                "orgao": orgao,
                "arquivo_origem": arquivo,
                "pagina": pagina,
            })
            texts.append(texto_completo)

        embeddings = _embed_texts_google(texts, self.api_key)
        for rec, emb in zip(records, embeddings):
            rec["embedding"] = emb
        self._index = records

    # --- 3. Busca por Similaridade (Cosine Similarity) ---
    def busca_semantica(self, query: str, top_k: int = 8) -> list:
        if not self._built:
            raise RuntimeError("Chame build_or_load() antes.")
        if not self._index:
            return []
        if not self.api_key:
            raise ValueError("GEMINI_API_KEY necessaria para embedar a query.")

        from google import genai
        client = genai.Client(api_key=self.api_key)
        response = client.models.embed_content(model=EMBEDDING_MODEL, contents=[query])
        query_embedding = list(response.embeddings[0].values)

        scored = []
        for item in self._index:
            emb = item.get("embedding")
            if not emb:
                continue
            score = _cosine_similarity(query_embedding, emb)
            scored.append((score, item))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [{"score": round(s, 4), **item} for s, item in scored[:top_k]]

    # --- 4. Formatação para o Agente ---
    def busca_semantica_formatada(self, query: str, top_k: int = 8) -> str:
        results = self.busca_semantica(query, top_k=top_k)
        if not results:
            return f"Nenhum achado encontrado semanticamente para: '{query}'"

        md = [f"## Busca Semantica -- '{query}' (top {len(results)} por similaridade cosseno)\n"]
        for r in results:
            emb_key = "embedding"
            r_clean = {k: v for k, v in r.items() if k != emb_key}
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
