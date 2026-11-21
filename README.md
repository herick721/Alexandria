# Alexandria

Biblioteca offline com IA local. Protótipo em Python, só linha de comando, para Windows (testado com Python 3.13 e uma RX 580 de 8 GB). Os próximos passos estão no [roteiro](ROADMAP.md).

## Instalação

```
pip install -r requirements.txt
```

Depois, coloque estes arquivos nas pastas indicadas (um comando `setup` que faça isso está no roteiro):

| Pasta | Arquivo | Onde baixar |
|---|---|---|
| `bin/llama/` | conteúdo de `llama-b12032-bin-win-vulkan-x64.zip` | releases do llama.cpp no GitHub |
| `bin/kiwix/` | conteúdo de `kiwix-tools_win-i686-3.7.0-2.zip` | download.kiwix.org/release/kiwix-tools |
| `bin/tessdata/` | `por.traineddata` | github.com/tesseract-ocr/tessdata |
| `recursos/` | `Qwen3.5-4B-Q4_K_M.gguf` e `Qwen3-Embedding-0.6B-Q8_0.gguf` | Hugging Face |
| `recursos/` | `pt.stackoverflow.com_mul_all_2026-10.zim` | library.kiwix.org |
| `recursos/pdfs/` | seus PDFs | |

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
