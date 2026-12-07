# Alexandria

*[English](README.md)*

Biblioteca offline com IA local. Protótipo em Python, só linha de comando, para Windows (testado com Python 3.13). Os próximos passos estão no [roteiro](ROADMAP.md) (em inglês).

## Instalação

Com Python 3.11 ou mais novo:

```
python instalar.py
```

O instalador mostra e instala os pacotes Python que faltam. Depois baixa e confere (SHA-256):
- os programas: llama.cpp (Vulkan), kiwix-tools e os dados do OCR;
- os modelos: o de linguagem, que você escolhe conforme a sua GPU (ou um `.gguf` que você mesmo baixou para `recursos/`), mais o de embeddings e o de reranking;
- o ZIM mais recente do Stack Overflow em Português.

Se o download for interrompido, rodar de novo continua de onde parou. Para trocar de modelo, rode o instalador outra vez. Depois, coloque seus PDFs em `recursos/pdfs`.

O instalador guarda as escolhas em `dados/config.json`. Um ajuste ali é manual: `contexto_busca` (padrão 4096) é o contexto dos servidores de embeddings e de reranking. Cada 4096 a mais custa cerca de 1 GB de memória de vídeo para os dois juntos. Diminua se o modelo de linguagem não couber na memória de vídeo; abaixo de 4096, os trechos mais longos podem não caber e a busca pode falhar.

## Uso

```
python alexandria.py index                # indexa recursos/pdfs (refazer ao mudar os PDFs)
python alexandria.py iniciar              # modo interativo: carrega tudo uma vez e responde perguntas
python alexandria.py ask "pergunta"       # uma pergunta só, com as fontes no fim
python alexandria.py search "consulta"    # trechos mais próximos, sem o modelo
python alexandria.py zim "termo"          # busca no ZIM: título + trecho
python alexandria.py eval                 # mede a busca com avaliacao.json (--completo gera as respostas)
python alexandria.py bench                # mede tokens/s (--ngl 0 usa só a CPU)
```

A busca junta palavras-chave e embeddings; depois um modelo de reranking lê os 8 melhores candidatos e só os 4 que ele aprovar vão para o modelo de linguagem.

As respostas citam as fontes por número, como `[2]`, e terminam com a lista "Fontes", que traz `[2] arquivo.pdf, p. N` ou o artigo do ZIM. Trechos da mesma página ou do mesmo artigo contam como uma fonte só.

No modo interativo, `/ajuda` lista os comandos e `/trecho N` mostra o texto da fonte N da última resposta.

Os servidores usam as portas 18080 a 18083. Com o `iniciar` aberto, os outros comandos reaproveitam os servidores dele.

Cada resposta do modelo fica em `logs/respostas.log` (pergunta, trechos enviados e texto bruto), para investigar respostas estranhas.

## Avaliação

`avaliacao.json` lista perguntas e onde a resposta está: `"arquivo.pdf:página"`, `"zim:palavra do título"` ou `[]` quando a resposta certa é "não achei".

## Limitações

- A página citada é a do arquivo PDF, que pode diferir da impressa no livro.
- O modelo pode errar ao resumir: confira a fonte citada.
