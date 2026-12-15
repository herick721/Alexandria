# Alexandria

*[English](README.md)*

Biblioteca offline com IA local. Responde perguntas sobre os seus documentos (PDF, EPUB, DOCX, TXT, Markdown e HTML), sobre páginas da web que você guardou e sobre cópias offline de sites, como a Wikipédia, citando a fonte e a página ou o capítulo. Tudo pode rodar no seu PC, sem nuvem e sem chave de API; se você preferir, cada um dos três modelos de IA pode rodar por API (OpenRouter, que tem modelos grátis, OpenAI, Gemini, Claude, Groq, Ollama ou qualquer servidor compatível com a API da OpenAI). Protótipo em Python, só linha de comando, para Windows (testado com Python 3.13). Os próximos passos estão no [roteiro](ROADMAP.md) (em inglês).

## Instalação

Com Python 3.11 ou mais novo, dê dois cliques em `Alexandria.bat`. Na primeira vez, ele roda o instalador; depois, abre o Alexandria. No terminal, o instalador é:

```
python instalar.py
```

O instalador mostra e instala os pacotes Python que faltam. Depois baixa e confere (SHA-256):
- os programas: llama.cpp (Vulkan), kiwix-tools e os dados do OCR;
- os modelos: o de linguagem, que você escolhe conforme a sua GPU (ou um `.gguf` que você mesmo baixou: escolha "Usar um modelo seu" e coloque o arquivo em `recursos/`), mais o de embeddings e o de reranking. Cada um dos três pode rodar por API (veja "Modelos por API" abaixo), e aí nada é baixado para ele;
- um ZIM, a cópia offline de um site: um dos mais populares em português (Wikipédia, Wikcionário, Projeto Gutenberg, Stack Overflow...), qualquer outro do catálogo do Kiwix, um `.zim` que você mesmo baixou para `recursos/`, ou nenhum.

Antes de baixar, ele mostra quanto espaço os downloads ocupam e quanto vai sobrar no disco. Se o download for interrompido, rodar de novo continua de onde parou. Para trocar de modelo, use `/models` dentro do Alexandria (ou rode o instalador outra vez); para baixar mais ZIMs, use `/download`.

Depois, coloque seus documentos na pasta `biblioteca`, ao lado do `Alexandria.bat` (pode usar subpastas), ou arraste arquivos e pastas para o `Alexandria.bat`. Os documentos novos e os alterados entram na busca sozinhos quando o Alexandria abre. Quem usava uma versão anterior não precisa fazer nada: os documentos de `recursos/pdfs` vão para lá sozinhos.

## Uso

Dê dois cliques em `Alexandria.bat` para abrir o modo interativo, ou arraste documentos e pastas para ele para importá-los. No terminal:

```
python alexandria.py                      # modo interativo (o mesmo que "start"): carrega tudo uma vez e responde perguntas
python alexandria.py import               # prepara para a busca os documentos da biblioteca (só os novos ou mudados)
python alexandria.py import "livro.epub"  # copia um documento, ou uma pasta deles, para a biblioteca e importa
python alexandria.py ask "pergunta"       # uma pergunta só, com as fontes no fim
python alexandria.py search "consulta"    # trechos mais próximos, sem o modelo
python alexandria.py zim "termo"          # busca nos ZIMs ligados: título + trecho
python alexandria.py download             # baixa ZIMs do catálogo do Kiwix (o mesmo que /download)
python alexandria.py save "endereço"      # guarda uma página da web na biblioteca (o mesmo que /save)
python alexandria.py wish                 # mostra a lista de desejos; com um texto, anota mais um
python alexandria.py models               # mostra onde roda cada modelo e troca (o mesmo que /models)
```

Os comandos e a ajuda estão em inglês, e cada comando também aceita o nome em português: `iniciar`, `importar`, `perguntar`, `buscar`, `baixar`, `salvar`, `desejo`, `modelos`, `avaliar` e `medir`, além de `--limite`, `--completo` e as outras opções antigas. `python alexandria.py -h` lista os comandos, e `python alexandria.py ask -h` explica as opções de um deles.

A busca junta palavras-chave e embeddings; depois um modelo de reranking lê os 8 melhores candidatos e só os 4 que ele aprovar vão para o modelo de linguagem. O índice guarda só os primeiros 512 dos 1024 números de cada vetor (o modelo foi treinado para isso), em 8 bits: 512 bytes por trecho em vez de 4 KB, e os vetores ficam na memória entre uma pergunta e outra. Um índice feito por uma versão anterior é convertido na primeira vez que abre, sem importar de novo. Perguntas como "lei 15" ou "capítulo IV" também buscam a frase exata, que só passa na frente no livro de que a pergunta trata.

Cada trecho guarda o capítulo ou a seção de onde veio: dos marcadores do PDF, do sumário do EPUB ou dos títulos nos outros formatos. Introdução, prefácio, notas, sumário, índice e bibliografia pesam menos: entra no máximo 1 trecho deles por resposta, e o modelo é avisado de que esse texto pode ser do tradutor ou do editor, não do autor.

As respostas citam as fontes por número, como `[2]`, e terminam com a lista "Fontes", que traz `[2] O Príncipe (Niccolò Machiavelli), capítulo, p. 97`, `livro.epub, capítulo` ou o artigo do ZIM; em cinza vêm o nome do arquivo e a página do PDF, quando a citação não os mostra. Trechos da mesma página ou do mesmo artigo contam como uma fonte só.

O título e o autor vêm das propriedades do próprio documento (PDF, EPUB, Word ou HTML); valores que não dizem nada, como "Microsoft Word - doc1", um nome de usuário ou o site de onde o arquivo veio, são ignorados, e a citação usa o nome do arquivo. A página impressa de um PDF vem da numeração de páginas dele ou, se ele não tiver, dos números no cabeçalho e no rodapé, que só valem quando as páginas vizinhas concordam; senão, a citação usa a página do PDF.

No modo interativo, `/help` lista os comandos, `/source N` mostra o texto da fonte N da última resposta, `/search` lista os trechos mais próximos e `/exit` encerra. `/library` numera seus documentos e os ZIMs; `/off 2` tira o item 2 das respostas e `/on 2` traz de volta (também valem um intervalo como `1-3`, uma pasta ou parte do nome, e `/on all` liga tudo). A escolha fica salva para a próxima vez. `/ajuda`, `/trecho`, `/busca`, `/biblioteca`, `/desligar`, `/ligar`, `/baixar`, `/salvar`, `/desejo`, `/modelos` e `/sair` também funcionam.

**Acervos offline (ZIM).** Os ZIMs ficam em `recursos/`, e a busca consulta todos os ligados ao mesmo tempo. `/download` mostra os mais populares em português, busca qualquer outro no catálogo do Kiwix ou usa um `.zim` que você mesmo baixou; o ZIM novo entra na busca na hora, e um download interrompido continua de onde parou. Quando sai uma versão nova de um ZIM que você tem, o menu avisa ("há versão mais nova"): a nova entra no lugar da antiga, ligada ou desligada como ela, e o Alexandria oferece apagar a antiga.

**Páginas da web.** `/save endereço` guarda uma página na pasta `biblioteca/web` só com o texto (títulos, parágrafos, listas, tabelas e código), num HTML limpo que também abre no navegador; as respostas a citam pelo título, e pelo autor quando a página informa. Um link para um PDF, EPUB ou DOCX guarda o próprio documento, e salvar o mesmo endereço de novo atualiza o arquivo. A página entra na busca na próxima vez que o Alexandria abrir.

**Lista de desejos.** `/wish` guarda o que você quer encontrar e baixar depois. Logo depois de um "não achei", `/wish` sozinho anota a pergunta; `/wish O Capital, de Karl Marx` anota qualquer coisa, e `/wish remove 2` risca o item 2. A lista aparece no `/download` e fica em `dados/desejos.txt`.

**Modelos por API.** O Alexandria usa três modelos de IA: o de linguagem, que escreve as respostas; o de busca (embeddings), que acha os trechos parecidos com a pergunta; e o de seleção de trechos (reranker), que lê esses trechos e escolhe os que respondem à pergunta. Cada um roda no seu PC (grátis e sem internet) ou por API, num serviço na internet: não precisa de placa de vídeo e costuma ser mais rápido, mas precisa de internet e de uma chave, e os modelos pagos cobram pelo uso. `/models` (ou `python alexandria.py models`) mostra onde cada um roda e troca: tudo no seu PC, tudo pelo OpenRouter com uma chave só (ele tem modelos grátis para os três), ou cada um num lugar: OpenRouter, OpenAI, Google Gemini, Anthropic (Claude), Groq, DeepSeek, Mistral, Jina, Cohere, Ollama, LM Studio ou qualquer outro servidor compatível com a API da OpenAI, em que você digita o endereço, a chave e o nome do modelo. O menu sugere modelos populares e também lista todos os do serviço. As chaves ficam no arquivo `.env`, ao lado do `Alexandria.bat` (fora do git); variáveis de ambiente como `OPENROUTER_API_KEY` também valem. Os modelos novos valem a partir da próxima vez que o Alexandria abrir.
- Por API, a pergunta e os trechos dos seus documentos usados na resposta vão para o serviço. Os modelos grátis do OpenRouter têm limite de pedidos por minuto e por dia, e um modelo popular às vezes fica congestionado por um tempo: aí escolha outro no `/models`.
- Trocar o modelo de busca exige preparar a biblioteca de novo para ele: o Alexandria faz isso sozinho na próxima vez que abrir, recalculando só os vetores a partir do índice, sem ler os documentos de novo (se for interrompido, continua de onde parou). Por API, isso gasta cerca de meio milhão de tokens a cada mil páginas.

### Para usuários avançados

- `dados/config.json` guarda as escolhas do instalador: `modelo` (um `.gguf` em `recursos/`) e `gpu`; `desligados` lista os documentos e os ZIMs (pelo nome do arquivo) desligados com `/off`. A chave `zim` das versões anteriores, que escolhia um ZIM só, é convertida sozinha: os outros ZIMs de `recursos/` começam desligados. Um ajuste ali é manual: `contexto_busca` (padrão 4096) é o contexto dos servidores de embeddings e de reranking. Cada 4096 a mais custa cerca de 1 GB de memória de vídeo para os dois juntos. Diminua se o modelo de linguagem não couber na memória de vídeo; abaixo de 4096, os trechos mais longos podem não caber e a busca pode falhar.
- `dados/config.json` também guarda, em `modelos`, onde cada modelo roda: `linguagem`, `busca` e `selecao`, cada um com `provedor` (`local`, um serviço como `openrouter`, ou `personalizado` com a sua `url`) e `modelo`. Os limiares da busca foram medidos com os modelos locais e com os grátis do OpenRouter que o menu sugere; outro modelo por API pode trazer os seus, e `limiar` (a similaridade mínima do modelo de busca nos documentos, ou a nota mínima do reranker), `limiar_zim` e `dimensoes` (quantos números de cada vetor o índice guarda: 512 nos modelos treinados para isso, 0 para todos) mudam isso. `eval --verbose` mostra as similaridades e as notas para escolher.
- `search` mostra os trechos encontrados e a similaridade de cada um, sem o modelo de linguagem; `ask --verbose` também mostra as similaridades, os trechos e a resposta bruta.
- `import --rebuild` lê todos os documentos de novo, do zero.
- `logs/` guarda o registro de cada servidor e o `respostas.log`, com cada resposta do modelo (pergunta, trechos enviados e texto bruto), para investigar respostas estranhas.

Os servidores usam as portas 18080 a 18083. Com o modo interativo aberto, os outros comandos reaproveitam os servidores dele.

## Para desenvolvedores

```
python alexandria.py eval                 # mede a busca com avaliacao.json (--full gera as respostas, --verbose mostra as notas)
python alexandria.py bench                # mede tokens/s (--ngl 0 usa só a CPU)
```

`avaliacao.json` lista perguntas e onde a resposta está: `"arquivo.pdf:página"` (a página do PDF, não a impressa), `"livro.epub:palavra do título do capítulo"` para arquivos sem páginas, `"zim:palavra do título"` ou `[]` quando a resposta certa é "não achei".

O `alexandria.py` também roda no Linux, sem o instalador (para testar com modelos por API na nuvem, por exemplo): copie o `dados/config.json`, ponha as chaves no `.env` e, para os ZIMs, o `kiwix-serve` e o `kiwix-manage` em `bin/kiwix/` (no Linux, sem `.exe`).

## Limitações

- A página impressa é uma estimativa: um PDF sem numeração própria nem números de página no texto (um livro escaneado que o OCR leu mal, duas páginas do livro por página do PDF) é citado pela página do PDF. EPUB e os outros formatos não têm páginas fixas, então são citados pelo capítulo ou seção.
- O título e o autor dependem das propriedades do documento: um arquivo sem elas é citado pelo nome, e um valor errado nelas aparece na citação.
- Um PDF sem marcadores não tem capítulos nas citações, e a introdução dele conta como texto normal.
- EPUBs protegidos por DRM não podem ser lidos.
- O modelo pode errar ao resumir: confira a fonte citada.
- A busca foi ajustada e avaliada com o ZIM do Stack Overflow e conferida com um ZIM pequeno da Wikipédia (artigos de química), sozinhos e juntos; a Wikipédia completa ainda não foi medida.
- Páginas salvas com `/save` guardam só o texto, sem imagens. Páginas que montam o texto com JavaScript ou pedem login não dão para salvar assim: salve-as pelo navegador (Ctrl+S, "somente HTML") na pasta `biblioteca`.
