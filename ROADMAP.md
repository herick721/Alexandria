# Roteiro

O Alexandria tem dois lados que usam o mesmo acervo: um **assistente** que vasculha uma biblioteca grande por você e um **navegador offline** para tudo o que você baixou.

## Princípios

- **Fácil de instalar:** Python e um comando (`python instalar.py`) para o resto.
- **Leve:** roda num PC comum (8 GB de VRAM, ou só CPU, mais devagar). Nada de Docker, banco de dados à parte ou framework pesado.
- **O modelo pequeno recebe menos texto, e mais bem escolhido:** o programa faz o trabalho pesado antes e depois dele.
- **Medir antes de manter:** cada mudança no assistente passa pelo `eval`.

## Feito

- [x] llama-server (Vulkan) e kiwix-serve
- [x] Índice dos PDFs com OCR, busca por palavra-chave e por embeddings
- [x] `ask` com citações e "não achei" quando não há resposta
- [x] Modo interativo (`iniciar`) com streaming e `/trecho N`
- [x] ZIM do Stack Overflow nas respostas
- [x] `eval` com `avaliacao.json`
- [x] Citações numeradas, agrupadas por página

## 1. Instalação fácil

- [x] `requirements.txt`
- [x] `python instalar.py`: instala os pacotes e baixa, confere e continua downloads de llama.cpp, kiwix-tools, modelos, dados do OCR e ZIM, pulando o que já existe
- [x] Escolher o modelo no instalador, com recomendação pela VRAM e opção de usar um `.gguf` próprio
- [x] Sem GPU, usar a CPU (falta testar numa máquina sem GPU)

## 2. Biblioteca que cresce

- [ ] Pasta `biblioteca/` com indexação incremental: só arquivos novos ou alterados
- [ ] EPUB (o PyMuPDF já abre), TXT, Markdown e HTML
- [ ] Título, autor, capítulos e página impressa, para citar "O Príncipe (Maquiavel), cap. XVII, p. 97"
- [ ] Vetores menores (menos dimensões, 8 bits), para um acervo grande caber na memória, ainda com SQLite e numpy

## 3. Assistente melhor

- [x] Reranker (Qwen3-Reranker-0.6B): reordena 8 candidatos e manda ao modelo os 4 melhores
- [ ] Conversa com memória: perguntas de seguimento como "e sobre os ministros?"
- [ ] Resumos por capítulo e por livro, gerados com o PC ocioso, para perguntas sobre o livro inteiro
- [ ] Busca entre idiomas: palavras-chave traduzidas para buscar em ZIMs em inglês
- [ ] Modo pesquisa em etapas para comparações e perguntas amplas (opcional, mais lento)
- [ ] Testar o Qwen3.5-9B

## 4. Navegador offline

- [ ] Vários ZIMs (Wikipédia, Wikcionário, DevDocs...) com busca em paralelo
- [ ] Baixar e atualizar ZIMs do catálogo do Kiwix quando houver internet
- [ ] Salvar páginas da web na biblioteca
- [ ] Lista de pendências: o que o assistente não achou, para baixar depois

## 5. Interface

- [ ] App web local servido pelo próprio Python e aberto no navegador; dá para usar pelo celular na rede de casa
- [ ] Separar o núcleo (índice, busca, respostas) do CLI, para os dois usarem o mesmo código
- [ ] Busca única em todo o acervo, com leitor de PDF, EPUB e artigos do ZIM
- [ ] Citações clicáveis que abrem a fonte com o trecho destacado; "pergunte sobre esta página"
- [ ] Favoritos, histórico e anotações

## Fora do escopo, para continuar leve

Docker (o que exclui salvar sites inteiros com o zimit), bancos vetoriais, frameworks de agentes, Electron e serviços na nuvem.
