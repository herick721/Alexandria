# Roadmap

Alexandria has two sides that share the same collection: an **assistant** that searches a large library for you, and an **offline browser** for everything you downloaded.

## Principles

- **Easy to install:** Python plus one command (`python instalar.py`) for everything else.
- **Lightweight:** runs on an ordinary PC (8 GB of VRAM, or CPU only, slower). No Docker, separate database or heavy framework.
- **The small model gets less text, better chosen:** the program does the heavy lifting before and after it.
- **Measure before keeping:** every change to the assistant goes through `eval`.

## Done

- [x] llama-server (Vulkan) and kiwix-serve
- [x] PDF index with OCR, keyword and embedding search
- [x] `ask` with citations, and "not found" when there is no answer
- [x] Interactive mode (`start`) with streaming and `/source N`
- [x] Commands and help in English, with the Portuguese names (`iniciar`, `importar`, `/ajuda`...) still accepted
- [x] Stack Overflow ZIM in the answers
- [x] `eval` with `avaliacao.json`
- [x] Numbered citations, grouped by page

## 1. Easy install

- [ ] Test the whole install on a clean Windows PC, and `eval --full` with the local models after the latest changes
- [x] `requirements.txt`
- [x] `python instalar.py`: installs the packages and downloads, verifies and resumes llama.cpp, kiwix-tools, models, OCR data and the ZIM, skipping what is already there
- [x] Choose the model in the installer, with a recommendation based on VRAM and the option of using your own `.gguf`
- [x] Choose the ZIM in the installer: the most popular ones in Portuguese, any other from the Kiwix catalog, or your own `.zim`
- [x] Without a GPU, use the CPU (not yet tested on a machine without a GPU)
- [x] `Alexandria.bat`: double-click to install the first time and to open Alexandria afterwards
- [x] Show the disk space the downloads take before downloading
- [x] Models by API, as an option: each of the three models (language, embeddings, reranker) runs on the PC or at a provider: OpenRouter (free models for all three, one key), OpenAI, Gemini, Claude, Groq, DeepSeek, Mistral, Jina, Cohere, Ollama, LM Studio or any OpenAI-compatible server (address, key and model typed in). `/models` suggests popular models and lists the provider's whole catalog; keys in `.env`; a new embedding model recomputes only the vectors, from the index, resuming if interrupted
- [x] Thresholds measured for the free OpenRouter models (`eval --verbose`): 17 of 17 retrieved; with the answers (`eval --full`), 16 of 17. Other models by API still have none: the reranker alone filters

## 2. A growing library

- [x] Incremental import: only new or changed PDFs, subfolders included, automatically when Alexandria opens or when PDFs are dropped on `Alexandria.bat`
- [x] A `biblioteca/` folder at the top, easier to find than `recursos/pdfs`
- [x] Turn documents and the ZIM on and off (`/library`, `/on`, `/off` in `start`, by number, folder or part of the name), remembered between sessions, with no re-import
- [x] EPUB, DOCX, TXT, Markdown and HTML, with no extra package
- [x] Chapter or section of each chunk, from the PDF bookmarks, the EPUB table of contents or the headings, in the citation and in the embedding
- [x] Title, author and printed page, to cite "O Príncipe (Maquiavel), cap. XVII, p. 97": title and author from the document's properties, ignoring the ones that say nothing; the printed page only in PDFs, from their page labels or the numbers in headers and footers, else the PDF page
- [x] Smaller vectors (512 of the 1024 dimensions, 8 bits: 8 times smaller), kept in memory between questions, still with SQLite and numpy; an older index is converted the first time it opens, without importing again

## 3. A better assistant

- [x] Reranker (Qwen3-Reranker-0.6B): reorders 8 candidates and sends the best 4 to the model
- [x] The text around each chosen chunk (the one before and the one after) goes to the model with it, within what fits in the local model's 8192 tokens: the search keeps small chunks and an answer cut by a page break arrives whole
- [x] When the embedding or the reranking model fails, the search goes on without it (by the words, or with the first chunks) instead of stopping
- [x] When the embedding model by API is down, new documents come in anyway, found by their words; the missing vectors are made the next time Alexandria opens
- [x] Whole book as an option (`/book`), off by default: only for a language model by API with a very large context
- [x] Optional chat mode (`/chat` in `start`): follow-up questions like "e sobre os ministros?" are rewritten as full questions before the search; the default mode stays one question at a time
- [ ] Chapter and book summaries, generated while the PC is idle, for questions about a whole book
- [ ] Cross-language search: keywords translated to search English ZIMs
- [ ] Multi-step research mode for comparisons and broad questions (optional, slower)
- [x] Less weight for introductions and translator notes, found by the section titles: at most 1 such chunk per answer, labeled as commentary for the model (in one book, the introduction filled almost a quarter of the chunks sent)
- [x] Exact-phrase hits come first only in the book the question is about: "Livro I" in a question pulled chunks from another book that scored 0
- [x] Test a 9B model (Qwen3.5-9B based): 17/17 in the eval, but ~25% slower; the 4B stays the default. It only fits next to the search servers with `contexto_busca` at 4096

## 4. Offline browser

- [x] Several ZIMs (Wikipedia, Wiktionary, DevDocs...) searched in parallel, each one turned on and off like the books
- [x] Download and update ZIMs from the Kiwix catalog when online (`/download`): the popular ones in Portuguese, a catalog search or a `.zim` of one's own
- [x] Save web pages into the library (`/save`), as clean HTML with only the text; a link to a PDF or EPUB saves the document
- [x] Import a saved page right away, without reopening Alexandria (`/save`, and `/import` for files put in the folder)
- [x] Wish list (`/wish`): what the assistant couldn't find, or any book or ZIM, to download later

## 5. Interface

- [x] Terminal: opening, help by group, command completion, progress bars, a status bar, errors that say what to do
- [ ] Local web app served by Python itself and opened in the browser; usable from a phone on the home network
- [ ] Split the core (index, search, answers) from the CLI, so both use the same code
- [ ] One search box for the whole collection, with a reader for PDF, EPUB and ZIM articles
- [ ] Clickable citations that open the source with the passage highlighted; "ask about this page"
- [ ] Bookmarks, history and notes

## Out of scope, to stay lightweight

Docker (which rules out saving whole sites with zimit), vector databases, agent frameworks and Electron. Cloud services only as an option: everything keeps working offline on the PC.
