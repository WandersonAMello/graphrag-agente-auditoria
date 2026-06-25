# Entendendo o `embeddings.py` (O Motor de Significado)

Se o Grafo é responsável pela estrutura (quem se conecta com quem), este arquivo é o responsável pelo **Significado** (compreensão de texto). Ele é o motor de busca vetorial do projeto.

## Principais Responsabilidades:

### 1. Criação de Embeddings (Vetorização)
O LLM não "lê" palavras da mesma forma que nós. Ele lê números. O processo de "Embedding" pega o texto completo de um Achado (incluindo problema, evidência, órgão e recomendação) e o transforma em uma enorme lista de números (um **Vetor de 3072 dimensões**, no caso do modelo Google).
- Se dois textos falam sobre o mesmo assunto (ex: "comida para escola" e "merenda"), seus números (vetores) ficam próximos matematicamente.

### 2. Cacheamento (Economia e Velocidade)
Para não ter que gastar tempo e créditos de API traduzindo o mesmo texto em números toda vez que você liga o sistema, a função `construir_ou_carregar()` salva tudo num arquivo de cache (`..._embeddings_cache.json`). Se o arquivo existe, ele só carrega na memória, tornando a subida do agente instantânea.

### 3. Busca por Similaridade (Cosine Similarity)
Quando o usuário faz uma pergunta, o código da função `busca_semantica`:
1. Transforma a pergunta do usuário em números (vetor).
2. Usa a matemática da **Similaridade de Cosseno** (`_cosine_similarity`) para calcular o ângulo entre a pergunta e todos os achados do banco de dados. 
3. Se o ângulo for muito pequeno, significa que os assuntos são parecidos (Score alto).
4. Retorna os top K resultados (geralmente os 8 mais parecidos) para o agente ler.

### 4. Formatação para o Agente
A função `busca_semantica_formatada` pega esses resultados matemáticos e os empacota em um lindo formato **Markdown** legível, pronto para ser injetado no cérebro do Agente (LLM) ler e montar a resposta.
