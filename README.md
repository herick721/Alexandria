# Alexandria

*[Português](README.pt-BR.md)*

An offline library with a local AI assistant. It answers questions about your documents (PDF, EPUB, DOCX, TXT, Markdown and HTML), web pages you saved and offline copies of websites, such as Wikipedia (ZIM files from the Kiwix catalog), citing the source and page or chapter of every claim, and says so when the answer isn't there. Everything can run on your own machine, with no cloud and no API keys; if you prefer, each of the three AI models can instead run by API (OpenRouter, which has free models, OpenAI, Gemini, Claude, Groq, Ollama or any OpenAI-compatible server).

Python prototype, command line only, for Windows (tested with Python 3.13). Next steps are in the [roadmap](ROADMAP.md).

Commands and their help are in English, and each command also accepts its Portuguese name. Messages and answers are in Brazilian Portuguese; the code is in English.

## Install

With Python 3.11 or newer, double-click `Alexandria.bat`. The first time, it runs the installer; after that, it opens Alexandria. From a terminal, the installer is:

```
python instalar.py
```

The installer lists and installs the missing Python packages, then downloads and verifies (SHA-256):
- the programs: llama.cpp (Vulkan), kiwix-tools and the OCR data;
- the models: the language model, chosen according to your GPU (or a `.gguf` you downloaded yourself: pick "Usar um modelo seu" and put the file in `recursos/`), plus the embedding and reranking models. Each of the three can run by API instead (see "Models by API" below), and then nothing is downloaded for it;
- a ZIM, the offline copy of a website: one of the most popular in Portuguese (Wikipedia, Wiktionary, Project Gutenberg, Stack Overflow...), any other from the Kiwix catalog, a `.zim` you downloaded into `recursos/` yourself, or none.

Before downloading, it shows how much disk space the downloads take and how much will be left. Interrupted downloads resume where they stopped. To switch models, use `/models` inside Alexandria (or run the installer again); to download more ZIMs, use `/download`.

Then put your documents in the `biblioteca` folder, next to `Alexandria.bat` (subfolders are fine), or drop files and folders on `Alexandria.bat`. New and changed documents join the search by themselves when Alexandria opens. If you used an earlier version, there is nothing to do: the documents in `recursos/pdfs` move there by themselves.

## Usage

Double-click `Alexandria.bat` to open the interactive mode, or drop documents and folders on it to import them. From a terminal:

```
python alexandria.py                      # interactive mode (same as "start"): loads everything once and answers questions
python alexandria.py import               # prepares the documents in biblioteca for search (only new or changed ones)
python alexandria.py import "book.epub"   # copies a document, or a folder of them, to biblioteca and imports it
python alexandria.py ask "pergunta"       # a single question, with the sources at the end
python alexandria.py search "consulta"    # closest chunks, without the language model
python alexandria.py zim "termo"          # search in the ZIMs that are on: title + snippet
python alexandria.py download             # downloads ZIMs from the Kiwix catalog (same as /download)
python alexandria.py save "address"       # saves a web page in the library (same as /save)
python alexandria.py wish                 # shows the wish list; with a text, adds it
python alexandria.py models               # shows where each model runs and changes it (same as /models)
```

`python alexandria.py -h` lists the commands, and `python alexandria.py ask -h` explains the options of one. The Portuguese names also work: `iniciar`, `importar`, `perguntar`, `buscar`, `baixar`, `salvar`, `desejo`, `modelos`, `avaliar` and `medir`, plus `--limite`, `--completo` and the other old options.

In interactive mode, `/help` lists the commands, `/source N` shows the text of source N of the last answer, `/search` lists the closest chunks and `/exit` quits. `/library` numbers your documents and ZIMs; `/off 2` leaves item 2 out of the answers and `/on 2` brings it back (a range like `1-3`, a folder or part of a name also work, and `/on all` turns everything on). The choice is remembered the next time. `/ajuda`, `/trecho`, `/busca`, `/biblioteca`, `/desligar`, `/ligar`, `/baixar`, `/salvar`, `/desejo`, `/modelos` and `/sair` also work.

**Offline collections (ZIM).** ZIMs live in `recursos/`, and the search queries every ZIM that is on at the same time. `/download` lists the most popular ones in Portuguese, searches the Kiwix catalog for any other, or takes a `.zim` you downloaded yourself; the new ZIM joins the search right away, and an interrupted download resumes where it stopped. When a ZIM you have gets a new version, the menu says so ("há versão mais nova"): the new one takes the old one's place, on or off like it, and Alexandria offers to delete the old file.

**Web pages.** `/save address` saves a page in the `biblioteca/web` folder with only its text (headings, paragraphs, lists, tables and code), as clean HTML that also opens in a browser; answers cite it by its title, and its author when the page gives one. A link to a PDF, EPUB or DOCX saves the document itself, and saving the same address again updates the file. The page joins the search the next time Alexandria opens.

**Wish list.** `/wish` keeps what you want to find and download later. Right after a "not found", `/wish` alone adds the question; `/wish O Capital, de Karl Marx` adds anything, and `/wish remove 2` crosses item 2 out. The list shows up in `/download` and lives in `dados/desejos.txt`.

**Models by API.** Alexandria uses three AI models: the language model, which writes the answers; the embedding model, which finds the chunks closest to the question; and the reranker, which reads those chunks and picks the ones that answer it. Each one runs on your PC (free and offline) or by API, at a service on the internet: no GPU needed and usually faster, but it needs internet and a key, and paid models charge per use. `/models` (or `python alexandria.py models`) shows where each one runs and changes it: everything on your PC, everything at OpenRouter with a single key (it has free models for all three), or each one somewhere: OpenRouter, OpenAI, Google Gemini, Anthropic (Claude), Groq, DeepSeek, Mistral, Jina, Cohere, Ollama, LM Studio, or any other server that speaks the OpenAI API, where you type the address, the key and the model name. The menu suggests popular models and also lists every model of the service. The keys are kept in the `.env` file next to `Alexandria.bat` (outside git); environment variables like `OPENROUTER_API_KEY` also work. The new models apply the next time Alexandria opens.
- By API, the question and the chunks of your documents used in the answer are sent to the service. OpenRouter's free models have a limit of requests per minute and per day, and a popular one is sometimes congested for a while: then pick another one in `/models`.
- Changing the embedding model means preparing the library again for it: Alexandria does it by itself the next time it opens, recomputing only the vectors from the index, without reading the documents again (an interrupted run resumes where it stopped). By API, that takes about half a million tokens per thousand pages.

### For advanced users

- `dados/config.json` keeps the installer's choices: `modelo` (a `.gguf` in `recursos/`) and `gpu`; `desligados` lists the documents and ZIMs (by file name) turned off with `/off`. The `zim` key of earlier versions, which picked a single ZIM, is converted by itself: the other ZIMs in `recursos/` start turned off. One setting there is manual: `contexto_busca` (default 4096) is the context of the embedding and reranking servers. Each extra 4096 costs about 1 GB of video memory for the two together. Lower it if the language model doesn't fit in video memory; below 4096, the longest chunks may not fit and the search may fail.
- `dados/config.json` also keeps, under `modelos`, where each model runs: `linguagem`, `busca` and `selecao`, each with `provedor` (`local`, a service such as `openrouter`, or `personalizado` with its `url`) and `modelo`. The search thresholds were measured with the local models and with the free OpenRouter models the menu suggests; another model by API may bring its own, and `limiar` (the embedding model's minimum similarity for the documents, or the reranker's minimum score), `limiar_zim` and `dimensoes` (numbers kept from each vector: 512 for models trained for it, 0 for all) change them. `eval --verbose` shows the similarities and scores to choose them.
- `search` shows the chunks found and their similarity, without the language model; `ask --verbose` also shows the similarities, the chunks and the raw answer.
- `import --rebuild` reads every document again, from scratch.
- `logs/` keeps each server's log and `respostas.log`, with every model answer (question, chunks sent and raw text), to investigate odd answers.

## How it works

- **Formats:** PDFs are read page by page with PyMuPDF; EPUB, DOCX, TXT, Markdown and HTML with the standard library and Beautiful Soup, with no extra package.
- **Chapters:** each chunk keeps its chapter or section, taken from the PDF's bookmarks, the EPUB's table of contents or the headings of the other formats. The title goes into the chunk's embedding and into the citation.
- **Title, author and printed page:** the book's title and author come from the document's own properties (PDF, EPUB, Word or HTML); values that say nothing, like "Microsoft Word - doc1", a user name or the site the file came from, are ignored and the file name is used instead. A PDF's printed page comes from its page labels or, failing that, from the page numbers in its headers and footers, which only count when nearby pages agree; otherwise the PDF page is cited.
- **Hybrid retrieval:** SQLite FTS5 keyword search and embeddings (Qwen3-Embedding-0.6B), combined with Reciprocal Rank Fusion. The index keeps only the first 512 of the 1024 numbers of each vector (the model was trained for that), in 8 bits: 512 bytes per chunk instead of 4 KB, and the vectors stay in memory between questions. An index made by an older version is converted the first time it opens, without importing again. Questions like "lei 15" or "capítulo IV" also get exact-phrase matching, which puts the chunk first only in the book the question is about (the one of the best chunk the reranker approved).
- **Introductions and notes weigh less:** they summarize the book in the words of the question and used to crowd out the work itself. Sections titled introduction, preface, notes, table of contents, index or bibliography give at most 1 chunk per answer, and the model is told that this text may be by a translator or editor.
- **OCR fallback:** pages whose text can't be extracted go through Tesseract.
- **Reranking:** a reranker (Qwen3-Reranker-0.6B) reads the 8 best candidates and only the ones it approves, at most 4, reach the language model.
- **Grounded answers:** a small local model (Qwen3.5-4B by default) answers only from the retrieved chunks. Answers cite sources by number, like `[2]`, and end with a "Fontes" list like `O Príncipe (Niccolò Machiavelli), chapter, p. 97`, `book.epub, chapter` or the ZIM article; in gray come the file name and the PDF page, when the citation doesn't show them. In interactive mode, `/source N` shows the exact text behind source N.
- **Prompt-injection defense:** retrieved text is treated as data. It is wrapped in tags the content can't forge, the model only sees chunk ids, and citations it invents are dropped.
- **Models by API:** any provider that speaks the OpenAI API (`/chat/completions`, `/embeddings`, and `/rerank` in the Cohere and Jina format). The index records which embedding model made its vectors, so a new one is noticed. A request refused for being over the per-minute limit waits and tries again; a chunk the provider's content screening refuses is left out, and the others go on; errors become messages saying what to do, and keys never show up in messages or logs.
- **Process safety:** the servers (llama-server and kiwix-serve, ports 18080-18083) are tied to a Windows job object, so they shut down even if the program crashes. While the interactive mode is open, the other commands reuse its servers.

## For developers

```
python alexandria.py eval                 # measures retrieval with avaliacao.json (--full also generates answers, --verbose shows the scores)
python alexandria.py bench                # measures tokens/s (--ngl 0 uses only the CPU)
```

`avaliacao.json` lists questions and where the answer is: `"file.pdf:page"` (the PDF page, not the printed one), `"book.epub:word in the chapter title"` for files without pages, `"zim:word in the title"`, or `[]` when the right answer is "not found". `eval` checks retrieval; `eval --full` also checks that the model cited the right source.

`alexandria.py` also runs on Linux, without the installer (to test with models by API in the cloud, for example): copy `dados/config.json`, put the keys in `.env` and, for ZIMs, `kiwix-serve` and `kiwix-manage` in `bin/kiwix/` (on Linux, without `.exe`).

## Limitations

- The printed page is a best guess: a PDF without page labels or page numbers in its text (a scan the OCR read poorly, two book pages per PDF page) is cited by the PDF page. EPUB and the other formats have no fixed pages, so they are cited by chapter or section.
- Title and author depend on the document's properties: a file without them is cited by its name, and a wrong value in them shows up in the citation.
- A PDF without bookmarks has no chapters in its citations, and its introduction counts as ordinary text.
- EPUBs protected by DRM can't be read.
- The model can make mistakes when summarizing: check the cited source.
- Retrieval was tuned and evaluated with the Stack Overflow ZIM and checked with a small Wikipedia ZIM (chemistry articles), alone and together; the full Wikipedia hasn't been measured yet.
- Pages saved with `/save` keep only the text, without images. Pages that build their text with JavaScript or need a login can't be saved this way: save them from the browser (Ctrl+S, "HTML only") into the `biblioteca` folder.
