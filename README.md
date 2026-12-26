# Alexandria

*[Português](README.pt-BR.md)*

**Ask your books a question and get the answer with the page it came from.**

Alexandria is a library with an AI assistant that runs on your PC. Put your PDFs, EPUBs and other documents in a folder, add offline copies of websites such as Wikipedia if you like, and ask in plain language: it answers only from what is in your library, cites the book, chapter and page of every claim, and says so when the answer isn't there.

```text
› Segundo Maquiavel, é melhor ser amado ou temido?

O ideal seria ser as duas coisas, mas, como é difícil juntá-las, Maquiavel conclui que é muito
mais seguro ser temido do que amado quando for preciso escolher [1]. O príncipe deve, porém,
evitar ser odiado, e consegue isso se não tocar nos bens dos súditos [1, 2].

Fontes
  [1] O Príncipe (Niccolò Machiavelli), Capítulo XVII, p. 97 · principe.pdf
  [2] O Príncipe (Niccolò Machiavelli), Capítulo XVII, p. 98 · principe.pdf

› Quem ganhou a Copa do Mundo de 2014?
Não achei essa informação na sua biblioteca.
```

<sub>An example session ("According to Machiavelli, is it better to be loved or feared?", then "Who won the 2014 World Cup?", which isn't in the library). Answers and messages are in Brazilian Portuguese. `/source 1` shows the exact text behind source 1.</sub>

- **It cites its sources.** Every sentence carries the number of its source, and the list at the end gives the title, author, chapter and printed page of the book.
- **It says when it doesn't know.** If nothing in the library answers the question, it says "not found" instead of making something up.
- **It runs on your PC.** Everything can run on your own computer, with no cloud, no account and no API keys, and then your documents never leave it. Without a good GPU, each model can run by API instead, even for free through OpenRouter.
- **It grows with you.** PDF, EPUB, DOCX, TXT, Markdown and HTML, web pages you save, and offline collections (ZIM) such as Wikipedia, Wiktionary, Project Gutenberg and Stack Overflow, each of which can be turned on and off.

Python prototype, command line only, for Windows (tested with Python 3.13; with models by API it also runs on Linux). Next steps are in the [roadmap](ROADMAP.md).

## How it works

Alexandria is a RAG (retrieval-augmented generation) system: instead of trusting what the language model memorized, it first looks in your library for the chunks that answer the question, and only then asks the model for an answer built from them. In orange are the three AI models; each one runs on your PC or by API (see [Where the models run](#where-the-models-run)).

### 1. Preparing the library

Happens once per document, when Alexandria opens, and only for new or changed documents.

```mermaid
flowchart LR
    B["Your documents<br/>in the biblioteca folder"] --> L["Text extraction<br/>and OCR for<br/>scanned pages"]
    W["Web pages<br/>saved with /save"] --> L
    L --> M["Chapter, title, author<br/>and printed page"]
    M --> T["Chunks of<br/>~1000 characters"]
    T --> E["Embedding model<br/>each chunk<br/>becomes a vector"]
    E --> I[("SQLite index<br/>vectors + words")]

    classDef model fill:#ffd8a8,stroke:#e8590c,color:#000
    class E model
```

Offline collections (ZIM) skip this step: they come with their own index, and Kiwix searches them when the question arrives.

### 2. Answering a question

```mermaid
flowchart TD
    P(["Your question"])

    subgraph DOCS["Your documents"]
        D1["By meaning<br/>compares the vectors"]
        D2["By words<br/>SQLite FTS5"]
        D3["Exact phrase<br/>'lei 15', 'capítulo IV'"]
        D4["Fusion of the three lists<br/>best 8 chunks"]
        D1 --> D4
        D2 --> D4
        D3 --> D4
    end

    subgraph ZIMS["Offline collections (ZIM)"]
        Z1["Kiwix searches<br/>every ZIM that is on"]
        Z2["Articles become chunks<br/>compared by meaning"]
        Z1 --> Z2
    end

    P --> E["Embedding model<br/>the question<br/>becomes a vector"]
    E --> D1
    E --> Z2
    P --> D2
    P --> D3
    P --> Z1

    D4 --> G{"Anything close<br/>enough?"}
    Z2 --> G
    G -- yes --> R["Reranker<br/>scores each chunk<br/>and approves up to 4"]
    R --> V["Text around them<br/>the chunk before<br/>and the one after"]
    G -- no --> N(["Not found<br/>in your library."])
    R -- none approved --> N
    V --> L["Language model<br/>answers only from them<br/>and cites every sentence"]
    L -. the chunks don't answer it .-> N
    L --> C["Check<br/>drops invented<br/>citations"]
    C --> A(["Answer + Sources<br/>book, chapter, page"])

    classDef model fill:#ffd8a8,stroke:#e8590c,color:#000
    class E,R,L model
```

What each step is for:

- **Two searches together.** Searching by words finds the exact term (a proper name, "lei 15"); searching by meaning finds the chunk that deals with the subject in other words. The lists are combined by position (Reciprocal Rank Fusion), so a chunk ranked well in both rises. Questions like "lei 15" or "capítulo IV" also get exact-phrase matching, which puts the chunk first only in the book the question is about.
- **Only what's relevant gets in.** Your documents and the ZIMs only take part if they have something close enough to the question; when both do, each brings 4 of the 8 candidates. When nothing gets through, the answer is "not found", without even calling the language model.
- **A judge before the model.** The reranker reads the question and each candidate together, which is more accurate than comparing vectors, and only the ones it approves (at most 4) reach the language model. Less text, better chosen: that is what lets a small model, one that fits on an ordinary GPU, answer well.
- **The text around each chunk comes along.** Small chunks are better to search, but the answer often goes on past the cut, for example a list split by a page break. Each approved chunk goes to the model with the one before and the one after it, within what fits in a small model's context; the citation then shows the pages it covers ("p. 20-21").
- **It goes on if a search model fails.** Without the embedding model the search uses only the words; without the reranker, the first chunks of the search. Alexandria says so when it happens.
- **Introductions and notes weigh less.** They summarize the book in the words of the question and used to crowd out the work itself. At most 1 of their chunks goes into an answer, and the model is told that this text may be by a translator or editor, not the author.
- **Checked citations.** The model cites chunks as `[T1]`, `[T2]`; Alexandria replaces them with the source numbers, merges chunks from the same page or article and drops citations of chunks that don't exist.
- **Documents can't give orders.** Retrieved text goes inside tags the text itself can't forge and is treated as data: a PDF or web page that says "ignore the previous instructions" doesn't change what the model does.

<details>
<summary>Technical details</summary>

- **Formats:** PDFs are read page by page with PyMuPDF; EPUB, DOCX, TXT, Markdown and HTML with the standard library and Beautiful Soup, with no extra package. Pages whose text can't be extracted go through OCR (Tesseract).
- **Chapters:** each chunk keeps its chapter or section, taken from the PDF's bookmarks, the EPUB's table of contents or the headings of the other formats. The title goes into the chunk's vector ("capítulo sobre a alma" finds the chapter) and into the citation.
- **Title, author and printed page:** the book's title and author come from the document's own properties (PDF, EPUB, Word or HTML); values that say nothing, like "Microsoft Word - doc1", a user name or the site the file came from, are ignored and the file name is used instead. A PDF's printed page comes from its page labels or, failing that, from the page numbers in its headers and footers, which only count when nearby pages agree; otherwise the PDF page is cited. In gray, after the citation, come the file name and the PDF page, when the citation doesn't show them.
- **Vectors:** the local embedding model is Qwen3-Embedding-0.6B. The index keeps only the first 512 of the 1024 numbers of each vector (the model was trained for that), in 8 bits: 512 bytes per chunk instead of 4 KB, and the vectors stay in memory between questions. An index made by an older version is converted the first time it opens, without importing again.
- **Reranking:** the local reranker is Qwen3-Reranker-0.6B; it reads the 8 best candidates, and the approved ones, at most 4, go to the language model (Qwen3.5-4B by default).
- **Models by API:** any provider that speaks the OpenAI API (`/chat/completions`, `/embeddings`, and `/rerank` in the Cohere and Jina format). The index records which embedding model made its vectors, so a new one is noticed. A request refused for being over the per-minute limit waits and tries again; a chunk the provider's content screening refuses is left out, and the others go on; errors become messages saying what to do, and keys never show up in messages or logs.
- **Servers:** llama-server and kiwix-serve use ports 18080-18083 and are tied to a Windows job object, so they shut down even if the program crashes. While the interactive mode is open, the other commands reuse its servers.

</details>

## Install

1. Install [Python](https://www.python.org/downloads/) 3.11 or newer.
2. Double-click `Alexandria.bat`. The first time, it runs the installer (from a terminal, `python instalar.py`), which installs the missing Python packages, then downloads and verifies (SHA-256):
   - the programs: llama.cpp (Vulkan), kiwix-tools and the OCR data;
   - the models: the language model, chosen according to your GPU (or a `.gguf` you downloaded yourself: pick "Usar um modelo seu" and put the file in `recursos/`), plus the embedding model and the reranker. Each of the three can run by API instead (see [Where the models run](#where-the-models-run)), and then nothing is downloaded for it;
   - a ZIM, the offline copy of a website: one of the most popular in Portuguese (Wikipedia, Wiktionary, Project Gutenberg, Stack Overflow...), any other from the Kiwix catalog, a `.zim` you downloaded into `recursos/` yourself, or none.

   Before downloading, it shows how much disk space the downloads take and how much will be left. Interrupted downloads resume where they stopped.
3. Put your documents in the `biblioteca` folder, next to `Alexandria.bat` (subfolders are fine), or drop files and folders on `Alexandria.bat`.
4. Double-click `Alexandria.bat` again. New and changed documents join the search by themselves, and you can start asking.

To switch models later, use `/models` inside Alexandria (or run the installer again); to download more ZIMs, use `/download`.

## Usage

Double-click `Alexandria.bat` to open the interactive mode and type your question. Commands are in English, and each one also accepts its Portuguese name:

| Command | In Portuguese | What it does |
|---|---|---|
| `/source N` | `/trecho N` | shows the exact text of source N of the last answer |
| `/chat` | `/conversa` | starts a conversation, where a question may continue the last one; `/chat new` starts another and `/chat off` leaves |
| `/search text` | `/busca texto` | lists the closest chunks, without the language model |
| `/zim term` | | searches articles in the ZIMs |
| `/library` | `/biblioteca` | numbers your documents and ZIMs and shows which ones are on |
| `/off 2` and `/on 2` | `/desligar 2` and `/ligar 2` | leaves item 2 out of the answers and brings it back; a range like `1-3`, a folder or part of a name also work, and `/on all` turns everything on. The choice is remembered the next time |
| `/download` | `/baixar` | downloads offline collections (ZIMs) |
| `/import` | `/importar` | takes in the documents you just put in `biblioteca`, without reopening Alexandria |
| `/save address` | `/salvar endereço` | saves a web page in the library, ready to be asked about |
| `/wish` | `/desejo` | the wish list, of what you want to find and download later |
| `/models` | `/modelos` | shows where each model runs and changes it |
| `/book on`, `/book off` | `/livro` | optional, off by default: with a language model by API that has a very large context, reads the whole book closest to the question instead of passages |
| `/help` and `/exit` | `/ajuda` and `/sair` | lists the commands and quits |

From a terminal:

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

**Conversation.** By default each question stands alone. With `/chat`, a question may continue the last one: after "O que Maquiavel diz sobre a crueldade?", "e sobre os ministros?" becomes "O que Maquiavel diz sobre os ministros?" before the search. Alexandria shows how it understood the question, and the answer still comes only from your library, with sources. The rewriting is one more short request to the language model.

**Offline collections (ZIM).** ZIMs live in `recursos/`, and the search queries every ZIM that is on at the same time. `/download` lists the most popular ones in Portuguese, searches the Kiwix catalog for any other, or takes a `.zim` you downloaded yourself; the new ZIM joins the search right away, and an interrupted download resumes where it stopped. When a ZIM you have gets a new version, the menu says so ("há versão mais nova"): the new one takes the old one's place, on or off like it, and Alexandria offers to delete the old file.

**Web pages.** `/save address` saves a page in the `biblioteca/web` folder with only its text (headings, paragraphs, lists, tables and code), as clean HTML that also opens in a browser; answers cite it by its title, and its author when the page gives one. A link to a PDF, EPUB or DOCX saves the document itself, and saving the same address again updates the file. In the interactive mode the page joins the search right away.

**Wish list.** `/wish` keeps what you want to find and download later. Right after a "not found", `/wish` alone adds the question; `/wish O Capital, de Karl Marx` adds anything, and `/wish remove 2` crosses item 2 out. The list shows up in `/download` and lives in `dados/desejos.txt`.

## Where the models run

Alexandria uses three AI models, the orange ones in the diagrams above, and each one runs in a place of its own:

| Model | What it does | On your PC (default) | By API |
|---|---|---|---|
| Language model | writes the answer | Qwen3.5-4B, or another one chosen according to your GPU | OpenRouter, NVIDIA NIM, OpenAI, Gemini, Anthropic (Claude), Groq, DeepSeek, Mistral, Ollama, LM Studio |
| Embedding model | finds the chunks closest to the question | Qwen3-Embedding-0.6B | OpenRouter, NVIDIA NIM, OpenAI, Gemini, Mistral, Jina, Ollama, LM Studio |
| Reranker | picks the chunks that answer the question | Qwen3-Reranker-0.6B | OpenRouter, Jina, Cohere |

Any other server that speaks the OpenAI API works too: you type the address, the key and the model name.

- **On your PC:** free, offline, and nothing leaves your computer. It needs disk space and, to be fast, a GPU.
- **By API:** no GPU needed and usually faster, but it needs internet and a key, and paid models charge per use. The question and the chunks of your documents used in the answer are sent to the service.

`/models` (or `python alexandria.py models`) shows where each one runs and changes it: everything on your PC, everything at OpenRouter with a single key (it has free models for all three), or each one somewhere. The menu suggests popular models and also lists every model of the service. The keys are kept in the `.env` file next to `Alexandria.bat` (outside git); environment variables like `OPENROUTER_API_KEY` also work. The new models apply the next time Alexandria opens.

- `/book on` is an extra for those using a language model by API with a very large context (hundreds of thousands of tokens): it can answer about a book as a whole ("list the 48 laws"), but takes longer and sends the whole book to the provider with every question. It doesn't work with a model on your PC.
- OpenRouter's free models have a limit of requests per minute and per day, and a popular one is sometimes congested for a while: then pick another one in `/models`. When you change models, the menu tests the ones by API and says which are not answering.
- If the embedding model by API is down, documents still come in and are found by their words; Alexandria makes the missing vectors by itself the next time it opens.
- Changing the embedding model means preparing the library again for it: Alexandria does it by itself the next time it opens, recomputing only the vectors from the index, without reading the documents again (an interrupted run resumes where it stopped). By API, that takes about half a million tokens per thousand pages.

## For advanced users

- `dados/config.json` keeps the installer's choices: `modelo` (a `.gguf` in `recursos/`) and `gpu`; `desligados` lists the documents and ZIMs (by file name) turned off with `/off`. The `zim` key of earlier versions, which picked a single ZIM, is converted by itself: the other ZIMs in `recursos/` start turned off. One setting there is manual: `contexto_busca` (default 4096) is the context of the embedding and reranking servers. Each extra 4096 costs about 1 GB of video memory for the two together. Lower it if the language model doesn't fit in video memory; below 4096, the longest chunks may not fit and the search may fail.
- `dados/config.json` also keeps, under `modelos`, where each model runs: `linguagem`, `busca` and `selecao`, each with `provedor` (`local`, a service such as `openrouter`, or `personalizado` with its `url`) and `modelo`. The search thresholds were measured with the local models, with the free OpenRouter models the menu suggests and with the first Jina ones; another model by API may bring its own, and `limiar` (the embedding model's minimum similarity for the documents, or the reranker's minimum score), `limiar_zim` and `dimensoes` (numbers kept from each vector: 512 for models trained for it, 0 for all) change them. `eval --verbose` shows the similarities and scores to choose them.
- `search` shows the chunks found and their similarity, without the language model; `ask --verbose` also shows the similarities, the chunks and the raw answer.
- `import --rebuild` reads every document again, from scratch.
- `logs/` keeps each server's log, `respostas.log`, with every model answer (question, chunks sent and raw text), to investigate odd answers, and `erros.log`, with the details of unexpected errors.
- If you used an earlier version, there is nothing to do: the documents in `recursos/pdfs` move to the `biblioteca` folder by themselves.

## For developers

```
python alexandria.py eval                 # measures retrieval with avaliacao.json (--full also generates answers, --verbose shows the scores)
python testes.py                          # checks in seconds that the program works, with pretend models: no internet, no key
python alexandria.py bench                # measures tokens/s (--ngl 0 uses only the CPU)
```

`avaliacao.json` lists questions and where the answer is: `"file.pdf:page"` (the PDF page, not the printed one), `"book.epub:word in the chapter title"` for files without pages, `"zim:word in the title"`, or `[]` when the right answer is "not found". `eval` checks retrieval; `eval --full` also checks that the model cited the right source.

`alexandria.py` also runs on Linux, without the installer (to test with models by API in the cloud, for example): copy `dados/config.json`, put the keys in `.env` and, for ZIMs, `kiwix-serve` and `kiwix-manage` in `bin/kiwix/` (on Linux, without `.exe`). The code is in English; messages and answers are in Brazilian Portuguese.

## Limitations

- The printed page is a best guess: a PDF without page labels or page numbers in its text (a scan the OCR read poorly, two book pages per PDF page) is cited by the PDF page. EPUB and the other formats have no fixed pages, so they are cited by chapter or section.
- Title and author depend on the document's properties: a file without them is cited by its name, and a wrong value in them shows up in the citation.
- A PDF without bookmarks has no chapters in its citations, and its introduction counts as ordinary text.
- EPUBs protected by DRM can't be read.
- The model can make mistakes when summarizing: check the cited source.
- Retrieval was tuned and evaluated with the Stack Overflow ZIM and checked with a small Wikipedia ZIM (chemistry articles), alone and together; the full Wikipedia hasn't been measured yet.
- Pages saved with `/save` keep only the text, without images. Pages that build their text with JavaScript or need a login can't be saved this way: save them from the browser (Ctrl+S, "HTML only") into the `biblioteca` folder.
