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
- [x] Interactive mode (`iniciar`) with streaming and `/trecho N`
- [x] Stack Overflow ZIM in the answers
- [x] `eval` with `avaliacao.json`
- [x] Numbered citations, grouped by page

## 1. Easy install

- [x] `requirements.txt`
- [x] `python instalar.py`: installs the packages and downloads, verifies and resumes llama.cpp, kiwix-tools, models, OCR data and the ZIM, skipping what is already there
- [x] Choose the model in the installer, with a recommendation based on VRAM and the option of using your own `.gguf`
- [x] Without a GPU, use the CPU (not yet tested on a machine without a GPU)

## 2. A growing library

- [ ] `biblioteca/` folder with incremental indexing: only new or changed files
- [ ] EPUB (PyMuPDF already opens it), TXT, Markdown and HTML
- [ ] Title, author, chapters and printed page, to cite "O Príncipe (Maquiavel), cap. XVII, p. 97"
- [ ] Smaller vectors (fewer dimensions, 8 bits), so a large collection fits in memory, still with SQLite and numpy

## 3. A better assistant

- [x] Reranker (Qwen3-Reranker-0.6B): reorders 8 candidates and sends the best 4 to the model
- [ ] Conversation memory: follow-up questions like "e sobre os ministros?"
- [ ] Chapter and book summaries, generated while the PC is idle, for questions about a whole book
- [ ] Cross-language search: keywords translated to search English ZIMs
- [ ] Multi-step research mode for comparisons and broad questions (optional, slower)
- [x] Test a 9B model (Qwen3.5-9B based): 17/17 in the eval, but ~25% slower; the 4B stays the default. It only fits next to the search servers with `contexto_busca` at 4096

## 4. Offline browser

- [ ] Several ZIMs (Wikipedia, Wiktionary, DevDocs...) searched in parallel
- [ ] Download and update ZIMs from the Kiwix catalog when online
- [ ] Save web pages into the library
- [ ] Wish list: what the assistant couldn't find, to download later

## 5. Interface

- [ ] Local web app served by Python itself and opened in the browser; usable from a phone on the home network
- [ ] Split the core (index, search, answers) from the CLI, so both use the same code
- [ ] One search box for the whole collection, with a reader for PDF, EPUB and ZIM articles
- [ ] Clickable citations that open the source with the passage highlighted; "ask about this page"
- [ ] Bookmarks, history and notes

## Out of scope, to stay lightweight

Docker (which rules out saving whole sites with zimit), vector databases, agent frameworks, Electron and cloud services.
