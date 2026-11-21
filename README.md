# Alexandria

Biblioteca offline com IA local. Protótipo em Python, só linha de comando.

Requer `numpy`, `PyMuPDF`, `rich`, `prompt_toolkit`, `pywin32` e `beautifulsoup4`. Modelos, ZIM e PDFs ficam em `recursos/`; llama.cpp, Kiwix e os dados de OCR (`por.traineddata`) ficam em `bin/`.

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

As respostas citam as fontes por número, como `[2]`, e terminam com a lista "Fontes", que traz `[2] arquivo.pdf, p. N` ou o artigo do ZIM. Trechos da mesma página ou do mesmo artigo contam como uma fonte só.

No modo interativo, `/ajuda` lista os comandos e `/trecho N` mostra o texto da fonte N da última resposta.

Os servidores usam as portas 18080 a 18082. Com o `iniciar` aberto, os outros comandos reaproveitam os servidores dele.

Cada resposta do modelo fica em `logs/respostas.log` (pergunta, trechos enviados e texto bruto), para investigar respostas estranhas.

## Avaliação

`avaliacao.json` lista perguntas e onde a resposta está: `"arquivo.pdf:página"`, `"zim:palavra do título"` ou `[]` quando a resposta certa é "não achei".

## Limitações

- A página citada é a do arquivo PDF, que pode diferir da impressa no livro.
- O modelo pode errar ao resumir: confira a fonte citada.
