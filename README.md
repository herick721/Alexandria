# Alexandria

Biblioteca offline com IA local. Protótipo em Python, só linha de comando.

Requer `numpy` e `PyMuPDF`. Modelos, ZIM e PDFs ficam em `recursos/`; llama.cpp, Kiwix e os dados de OCR (`por.traineddata`) ficam em `bin/`.

## Uso

```
python alexandria.py bench                # mede tokens/s (--ngl 0 usa só a CPU)
python alexandria.py zim "termo"          # busca no ZIM: título + trecho
python alexandria.py index                # indexa recursos/pdfs (refazer ao mudar os PDFs)
python alexandria.py search "consulta"    # busca híbrida, sem o modelo
python alexandria.py ask "pergunta"       # responde citando [arquivo, p. N]
```

Cada comando sobe e encerra os próprios servidores, então usa as portas 18080 a 18082 só enquanto roda.

## Limitações

- `ask` consulta só os PDFs, não o ZIM.
- A página citada é a do arquivo PDF, que pode diferir da impressa no livro.
- O modelo pode errar ao resumir: confira a fonte citada.
