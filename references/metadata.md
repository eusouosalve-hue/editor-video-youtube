# Título, descrição e tags (foco em CTR)

Escreva tudo em `TITULO_DESCRICAO_TAGS.md` na pasta do vídeo e também no chat, pronto para colar.

## Título (≤ 60 caracteres, valide com `check_metadata.py`)
- Palavra-chave principal no começo, em CAIXA ALTA no gancho ("MEU PC QUEIMOU").
- Uma segunda camada que gere curiosidade, entre parênteses ou depois de reticências ("(e a assistência ainda me deu golpe)").
- Conversa com a thumbnail: a thumb mostra a EMOÇÃO e o título conta O QUÊ. Não repita a mesma palavra nos dois.
- Nada de clickbait falso: tudo precisa acontecer no vídeo.
- Entregue 1 principal + 2 alternativas para o "Testar e comparar" do YouTube.

## Descrição
1. As 2 primeiras linhas (aparecem antes do "mais") resumem a história com as palavras-chave do título.
2. Bullets com emoji para os pontos concretos do vídeo (produtos, números, decisões).
3. Pergunta para os comentários (engajamento).
4. Links do criador como placeholder `[COLE O LINK AQUI]`. Nunca invente URL.
5. Capítulos: rode `pipeline.py chapters` e cole a saída. Regras do YouTube: começar em 0:00, ter ≥3 capítulos e cada um ≥10 s.
6. Fechamento com CTA, mais 3 hashtags no fim (as 3 primeiras aparecem acima do título).

## Tags (≤ 500 pela contagem do YouTube)
- A contagem do YouTube soma 2 caracteres por tag com espaço (aspas) mais as vírgulas. Valide com `check_metadata.py`.
- Ordem: variações da palavra-chave do título, depois o tema amplo, os nomes exatos de produtos/jogos citados e as
  dúvidas de busca ("qual placa de vídeo comprar"). Use 20–30 tags de 1–4 palavras.
- As palavras das tags devem aparecer no título ou na descrição (coerência ajuda a busca e os vídeos sugeridos).
