# Alexandria

*[Português](README.pt-BR.md)*

An offline library with a local AI assistant. It answers questions about your PDFs and an offline copy of Stack Overflow in Portuguese, citing the source and page of every claim, and says so when the answer isn't there. Everything runs on your own machine: no cloud, no API keys.

Python prototype, command line only, for Windows (tested with Python 3.13). Next steps are in the [roadmap](ROADMAP.md).

The user interface and the answers are in Brazilian Portuguese; the code is in English.

## Install

With Python 3.11 or newer:

```
python instalar.py
```

The installer lists and installs the missing Python packages, then downloads and verifies (SHA-256):
- the programs: llama.cpp (Vulkan), kiwix-tools and the OCR data;
- the models: the language model, chosen according to your GPU (or a `.gguf` you downloaded into `recursos/` yourself), plus the embedding and reranking models;
- the latest Stack Overflow in Portuguese ZIM.

Interrupted downloads resume where they stopped. Run the installer again to switch models. Then put your PDFs in `recursos/pdfs`.

The installer saves its choices in `dados/config.json`. One setting there is manual: `contexto_busca` (default 4096) is the context of the embedding and reranking servers. Each extra 4096 costs about 1 GB of video memory for the two together. Lower it if the language model doesn't fit in video memory; below 4096, the longest chunks may not fit and the search may fail.

## Usage

```
python alexandria.py index                # indexes recursos/pdfs (run again when the PDFs change)
python alexandria.py iniciar              # interactive mode: loads everything once and answers questions
python alexandria.py ask "pergunta"       # a single question, with the sources at the end
python alexandria.py search "consulta"    # closest chunks, without the language model
python alexandria.py zim "termo"          # ZIM search: title + snippet
python alexandria.py eval                 # measures retrieval with avaliacao.json (--completo also generates answers)
python alexandria.py bench                # measures tokens/s (--ngl 0 uses only the CPU)
```

## How it works

- **Hybrid retrieval:** SQLite FTS5 keyword search and embeddings (Qwen3-Embedding-0.6B), combined with Reciprocal Rank Fusion. Questions like "lei 15" or "capítulo IV" also get exact-phrase matching.
- **OCR fallback:** pages whose text can't be extracted go through Tesseract.
- **Reranking:** a reranker (Qwen3-Reranker-0.6B) reads the 8 best candidates and only the ones it approves, at most 4, reach the language model.
- **Grounded answers:** a small local model (Qwen3.5-4B by default) answers only from the retrieved chunks. Answers cite sources by number, like `[2]`, and end with a "Fontes" list with `file.pdf, p. N` or the ZIM article. In interactive mode, `/trecho N` shows the exact text behind source N.
- **Prompt-injection defense:** retrieved text is treated as data. It is wrapped in tags the content can't forge, the model only sees chunk ids, and citations it invents are dropped.
- **Process safety:** the servers (llama-server and kiwix-serve, ports 18080-18083) are tied to a Windows job object, so they shut down even if the program crashes. While `iniciar` is open, the other commands reuse its servers.

Every model answer is logged to `logs/respostas.log` (question, chunks sent and raw text) to investigate odd answers.

## Evaluation

`avaliacao.json` lists questions and where the answer is: `"file.pdf:page"`, `"zim:word in the title"`, or `[]` when the right answer is "not found". `eval` checks retrieval; `eval --completo` also checks that the model cited the right source.

## Limitations

- The cited page is the PDF file's page, which may differ from the printed page number.
- The model can make mistakes when summarizing: check the cited source.
