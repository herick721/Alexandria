# Alexandria

*[English](README.md)*

**Pergunte aos seus livros e receba a resposta com a página de onde ela saiu.**

O Alexandria é uma biblioteca com assistente de IA que roda no seu PC. Você coloca seus PDFs, EPUBs e outros documentos numa pasta, junta se quiser cópias offline de sites como a Wikipédia, e pergunta em português: ele responde só com o que está na sua biblioteca, cita o livro, o capítulo e a página de cada afirmação e avisa quando a resposta não está lá.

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

<sub>Exemplo de uma sessão. `/source 1` mostra o texto exato por trás da fonte 1.</sub>

- **Cita de onde tirou.** Cada frase traz o número da fonte, e a lista no fim dá o título, o autor, o capítulo e a página impressa do livro.
- **Diz quando não sabe.** Se nada na biblioteca responde à pergunta, ele diz "não achei" em vez de inventar.
- **Roda no seu PC.** Tudo pode rodar no seu computador, sem nuvem, sem conta e sem chave de API, e aí seus documentos não saem dele. Sem uma placa de vídeo boa, cada modelo pode rodar por API, inclusive de graça pelo OpenRouter.
- **Cresce com você.** PDF, EPUB, DOCX, TXT, Markdown e HTML, páginas da web que você guardar e acervos offline (ZIM) como Wikipédia, Wikcionário, Projeto Gutenberg e Stack Overflow, cada um podendo ser ligado e desligado.

Protótipo em Python, só linha de comando, para Windows (testado com Python 3.13; com os modelos por API, também roda no Linux). Os próximos passos estão no [roteiro](ROADMAP.md) (em inglês).

## Como funciona

O Alexandria é um RAG (geração aumentada por recuperação): em vez de confiar no que o modelo de linguagem decorou, ele primeiro procura na sua biblioteca os trechos que respondem à pergunta e só então pede ao modelo uma resposta feita com eles. Em laranja, os três modelos de IA; cada um roda no seu PC ou por API (veja [Onde rodam os modelos](#onde-rodam-os-modelos)).

### 1. Preparar a biblioteca

Acontece uma vez por documento, quando o Alexandria abre, e só com os documentos novos ou alterados.

```mermaid
flowchart LR
    B["Seus documentos<br/>na pasta biblioteca"] --> L["Leitura do texto<br/>e OCR nas páginas<br/>escaneadas"]
    W["Páginas da web<br/>guardadas com /save"] --> L
    L --> M["Capítulo, título, autor<br/>e página impressa"]
    M --> T["Trechos de<br/>~1000 caracteres"]
    T --> E["Modelo de busca<br/>cada trecho vira um vetor"]
    E --> I[("Índice SQLite<br/>vetores + palavras")]

    classDef modelo fill:#ffd8a8,stroke:#e8590c,color:#000
    class E modelo
```

Os acervos offline (ZIM) não passam por aqui: eles já vêm com um índice próprio, e o Kiwix busca neles na hora da pergunta.

### 2. Responder a uma pergunta

```mermaid
flowchart TD
    P(["Sua pergunta"])

    subgraph DOCS["Seus documentos"]
        D1["Por sentido<br/>compara os vetores"]
        D2["Por palavras<br/>SQLite FTS5"]
        D3["Frase exata<br/>'lei 15', 'capítulo IV'"]
        D4["Fusão das três listas<br/>8 melhores trechos"]
        D1 --> D4
        D2 --> D4
        D3 --> D4
    end

    subgraph ZIMS["Acervos offline (ZIM)"]
        Z1["O Kiwix busca em<br/>cada ZIM ligado"]
        Z2["Artigos viram trechos<br/>comparados por sentido"]
        Z1 --> Z2
    end

    P --> E["Modelo de busca<br/>a pergunta vira um vetor"]
    E --> D1
    E --> Z2
    P --> D2
    P --> D3
    P --> Z1

    D4 --> G{"Algo parecido<br/>o bastante?"}
    Z2 --> G
    G -- sim --> R["Seleção de trechos<br/>dá nota a cada trecho<br/>e aprova até 4"]
    R --> V["Texto em volta<br/>o trecho anterior<br/>e o seguinte"]
    G -- não --> N(["Não achei essa informação<br/>na sua biblioteca."])
    R -- nenhum aprovado --> N
    V --> L["Modelo de linguagem<br/>responde só com eles<br/>e cita cada frase"]
    L -. os trechos não respondem .-> N
    L --> C["Conferência<br/>descarta as citações<br/>inventadas"]
    C --> A(["Resposta + Fontes<br/>livro, capítulo, página"])

    classDef modelo fill:#ffd8a8,stroke:#e8590c,color:#000
    class E,R,L modelo
```

O que cada etapa resolve:

- **Duas buscas juntas.** A busca por palavras acha o termo exato (um nome próprio, "lei 15"); a busca por sentido acha o trecho que trata do assunto com outras palavras. As listas são somadas por posição (Reciprocal Rank Fusion), então um trecho bem colocado nas duas sobe. Perguntas como "lei 15" ou "capítulo IV" também buscam a frase exata, que só passa na frente no livro de que a pergunta trata.
- **Só entra o que tem a ver.** Os documentos e os ZIMs só participam se tiverem algo parecido o bastante com a pergunta; quando os dois participam, cada um leva 4 dos 8 candidatos. Quando nada passa, a resposta é "não achei", sem nem chamar o modelo de linguagem.
- **Um juiz antes do modelo.** O modelo de seleção de trechos (reranker) lê a pergunta e cada candidato juntos, o que é mais preciso que comparar vetores, e só os que ele aprova (no máximo 4) chegam ao modelo de linguagem. Menos texto, mais bem escolhido: é o que deixa um modelo pequeno, que cabe numa placa de vídeo comum, responder bem.
- **O texto em volta de cada trecho vai junto.** Trechos pequenos são melhores para buscar, mas a resposta muitas vezes continua depois do corte, como uma lista dividida por uma quebra de página. Cada trecho aprovado vai para o modelo com o anterior e o seguinte, dentro do que cabe no contexto de um modelo pequeno; a citação mostra então as páginas que ele cobre ("p. 20-21").
- **Continua se um modelo de busca falhar.** Sem o modelo de busca, vale só a busca por palavras; sem o de seleção, os primeiros trechos da busca. O Alexandria avisa quando isso acontece.
- **Introdução e notas pesam menos.** Elas resumem o livro com as palavras da pergunta e tomavam o lugar da obra. Entra no máximo 1 trecho delas por resposta, e o modelo é avisado de que esse texto pode ser do tradutor ou do editor, não do autor.
- **Citações conferidas.** O modelo cita os trechos como `[T1]`, `[T2]`; o Alexandria troca pelos números das fontes, junta os trechos da mesma página ou do mesmo artigo e descarta citações de trechos que não existem.
- **Documentos não dão ordens.** O texto recuperado vai entre marcações que o próprio texto não consegue imitar e é tratado como dado: um PDF ou uma página que diga "ignore as instruções anteriores" não muda o que o modelo faz.

<details>
<summary>Detalhes técnicos</summary>

- **Formatos:** os PDFs são lidos página por página com o PyMuPDF; EPUB, DOCX, TXT, Markdown e HTML com a biblioteca padrão e o Beautiful Soup, sem pacote extra. Páginas de onde não dá para tirar o texto passam pelo OCR (Tesseract).
- **Capítulos:** cada trecho guarda o capítulo ou a seção de onde veio, tirado dos marcadores do PDF, do sumário do EPUB ou dos títulos nos outros formatos. O título entra no vetor do trecho ("capítulo sobre a alma" acha o capítulo) e na citação.
- **Título, autor e página impressa:** o título e o autor vêm das propriedades do próprio documento (PDF, EPUB, Word ou HTML); valores que não dizem nada, como "Microsoft Word - doc1", um nome de usuário ou o site de onde o arquivo veio, são ignorados, e a citação usa o nome do arquivo. A página impressa de um PDF vem da numeração de páginas dele ou, se ele não tiver, dos números no cabeçalho e no rodapé, que só valem quando as páginas vizinhas concordam; senão, a citação usa a página do PDF. Em cinza, depois da citação, vêm o nome do arquivo e a página do PDF, quando a citação não os mostra.
- **Vetores:** o modelo de busca local é o Qwen3-Embedding-0.6B. O índice guarda só os primeiros 512 dos 1024 números de cada vetor (o modelo foi treinado para isso), em 8 bits: 512 bytes por trecho em vez de 4 KB, e os vetores ficam na memória entre uma pergunta e outra. Um índice feito por uma versão anterior é convertido na primeira vez que abre, sem importar de novo.
- **Seleção de trechos:** o reranker local é o Qwen3-Reranker-0.6B; ele lê os 8 melhores candidatos, e os aprovados, no máximo 4, vão para o modelo de linguagem (Qwen3.5-4B por padrão).
- **Modelos por API:** qualquer provedor compatível com a API da OpenAI (`/chat/completions`, `/embeddings`, e `/rerank` no formato da Cohere e da Jina). O índice anota qual modelo de busca fez os vetores, então uma troca é percebida. Um pedido recusado por passar do limite por minuto espera e tenta de novo; um trecho que a triagem de conteúdo do provedor recusa fica de fora, e os outros seguem; os erros viram mensagens dizendo o que fazer, e as chaves nunca aparecem em mensagens nem nos registros.
- **Servidores:** o llama-server e o kiwix-serve usam as portas 18080 a 18083 e ficam presos a um job object do Windows, então fecham mesmo se o programa travar. Com o modo interativo aberto, os outros comandos reaproveitam os servidores dele.

</details>

## Instalação

1. Instale o [Python](https://www.python.org/downloads/) 3.11 ou mais novo.
2. Dê dois cliques em `Alexandria.bat`. Na primeira vez, ele roda o instalador (no terminal, `python instalar.py`), que instala os pacotes Python que faltam e depois baixa e confere (SHA-256):
   - os programas: llama.cpp (Vulkan), kiwix-tools e os dados do OCR;
   - os modelos: o de linguagem, que você escolhe conforme a sua placa de vídeo (ou um `.gguf` que você mesmo baixou: escolha "Usar um modelo seu" e coloque o arquivo em `recursos/`), mais o de busca e o de seleção de trechos. Cada um dos três pode rodar por API (veja [Onde rodam os modelos](#onde-rodam-os-modelos)), e aí nada é baixado para ele;
   - um ZIM, a cópia offline de um site: um dos mais populares em português (Wikipédia, Wikcionário, Projeto Gutenberg, Stack Overflow...), qualquer outro do catálogo do Kiwix, um `.zim` que você mesmo baixou para `recursos/`, ou nenhum.

   Antes de baixar, ele mostra quanto espaço os downloads ocupam e quanto vai sobrar no disco. Se o download for interrompido, rodar de novo continua de onde parou.
3. Coloque seus documentos na pasta `biblioteca`, ao lado do `Alexandria.bat` (pode usar subpastas), ou arraste arquivos e pastas para o `Alexandria.bat`.
4. Dê dois cliques em `Alexandria.bat` de novo. Os documentos novos e os alterados entram na busca sozinhos, e é só perguntar.

Para trocar de modelo depois, use `/models` dentro do Alexandria (ou rode o instalador outra vez); para baixar mais ZIMs, use `/download`.

## Uso

Dê dois cliques em `Alexandria.bat` para abrir o modo interativo e digite a pergunta. Os comandos estão em inglês, e cada um também aceita o nome em português:

| Comando | Em português | O que faz |
|---|---|---|
| `/source N` | `/trecho N` | mostra o texto exato da fonte N da última resposta |
| `/chat` | `/conversa` | começa uma conversa, em que uma pergunta pode continuar a anterior; `/chat new` começa outra e `/chat off` sai |
| `/search texto` | `/busca texto` | lista os trechos mais próximos, sem o modelo de linguagem |
| `/zim termo` | | busca artigos nos ZIMs |
| `/library` | `/biblioteca` | numera seus documentos e ZIMs e mostra quais estão ligados |
| `/off 2` e `/on 2` | `/desligar 2` e `/ligar 2` | tira o item 2 das respostas e traz de volta; também valem um intervalo como `1-3`, uma pasta ou parte do nome, e `/on all` liga tudo. A escolha fica salva para a próxima vez |
| `/download` | `/baixar` | baixa acervos offline (ZIMs) |
| `/import` | `/importar` | inclui os documentos que você acabou de pôr na `biblioteca`, sem reabrir o Alexandria |
| `/save endereço` | `/salvar endereço` | guarda uma página da web na biblioteca, pronta para perguntas |
| `/wish` | `/desejo` | a lista de desejos, do que você quer encontrar e baixar depois |
| `/models` | `/modelos` | mostra onde roda cada modelo e troca |
| `/book on`, `/book off` | `/livro` | opcional, desligado por padrão: com um modelo de linguagem por API de contexto muito grande, lê o livro inteiro mais próximo da pergunta em vez de trechos |
| `/help` e `/exit` | `/ajuda` e `/sair` | lista os comandos e encerra |

No terminal:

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

`python alexandria.py -h` lista os comandos, e `python alexandria.py ask -h` explica as opções de um deles. Os nomes em português também funcionam: `iniciar`, `importar`, `perguntar`, `buscar`, `baixar`, `salvar`, `desejo`, `modelos`, `avaliar` e `medir`, além de `--limite`, `--completo` e as outras opções antigas.

**Conversa.** Normalmente cada pergunta vale sozinha. Com `/chat`, uma pergunta pode continuar a anterior: depois de "O que Maquiavel diz sobre a crueldade?", "e sobre os ministros?" vira "O que Maquiavel diz sobre os ministros?" antes da busca. O Alexandria mostra como entendeu a pergunta, e a resposta continua vindo só da sua biblioteca, com as fontes. Essa reescrita é mais um pedido curto ao modelo de linguagem.

**Acervos offline (ZIM).** Os ZIMs ficam em `recursos/`, e a busca consulta todos os ligados ao mesmo tempo. `/download` mostra os mais populares em português, busca qualquer outro no catálogo do Kiwix ou usa um `.zim` que você mesmo baixou; o ZIM novo entra na busca na hora, e um download interrompido continua de onde parou. Quando sai uma versão nova de um ZIM que você tem, o menu avisa ("há versão mais nova"): a nova entra no lugar da antiga, ligada ou desligada como ela, e o Alexandria oferece apagar a antiga.

**Páginas da web.** `/save endereço` guarda uma página na pasta `biblioteca/web` só com o texto (títulos, parágrafos, listas, tabelas e código), num HTML limpo que também abre no navegador; as respostas a citam pelo título, e pelo autor quando a página informa. Um link para um PDF, EPUB ou DOCX guarda o próprio documento, e salvar o mesmo endereço de novo atualiza o arquivo. No modo interativo, a página entra na busca na hora.

**Lista de desejos.** `/wish` guarda o que você quer encontrar e baixar depois. Logo depois de um "não achei", `/wish` sozinho anota a pergunta; `/wish O Capital, de Karl Marx` anota qualquer coisa, e `/wish remove 2` risca o item 2. A lista aparece no `/download` e fica em `dados/desejos.txt`.

## Onde rodam os modelos

O Alexandria usa três modelos de IA, os laranja dos diagramas acima, e cada um roda num lugar:

| Modelo | O que faz | No seu PC (padrão) | Por API |
|---|---|---|---|
| Linguagem | escreve a resposta | Qwen3.5-4B, ou outro escolhido conforme a sua placa de vídeo | OpenRouter, NVIDIA NIM, OpenAI, Gemini, Anthropic (Claude), Groq, DeepSeek, Mistral, Ollama, LM Studio |
| Busca (embeddings) | acha os trechos parecidos com a pergunta | Qwen3-Embedding-0.6B | OpenRouter, NVIDIA NIM, OpenAI, Gemini, Mistral, Jina, Ollama, LM Studio |
| Seleção de trechos (reranker) | escolhe os trechos que respondem à pergunta | Qwen3-Reranker-0.6B | OpenRouter, Jina, Cohere |

Qualquer outro servidor compatível com a API da OpenAI também serve: você digita o endereço, a chave e o nome do modelo.

- **No seu PC:** grátis, sem internet, e nada sai do computador. Precisa de espaço em disco e, para ser rápido, de uma placa de vídeo.
- **Por API:** não precisa de placa de vídeo e costuma ser mais rápido, mas precisa de internet e de uma chave, e os modelos pagos cobram pelo uso. A pergunta e os trechos dos seus documentos usados na resposta vão para o serviço.

`/models` (ou `python alexandria.py models`) mostra onde cada um roda e troca: tudo no seu PC, tudo pelo OpenRouter com uma chave só (ele tem modelos grátis para os três), ou cada um num lugar. O menu sugere modelos populares e também lista todos os do serviço. As chaves ficam no arquivo `.env`, ao lado do `Alexandria.bat` (fora do git); variáveis de ambiente como `OPENROUTER_API_KEY` também valem. Os modelos novos valem a partir da próxima vez que o Alexandria abrir.

- `/book on` é um extra para quem usa um modelo de linguagem por API com contexto muito grande (centenas de milhares de tokens): ele responde sobre o livro como um todo ("liste as 48 leis"), mas demora mais e manda o livro inteiro para o provedor a cada pergunta. Não funciona com um modelo no seu PC.
- Os modelos grátis do OpenRouter têm limite de pedidos por minuto e por dia, e um modelo popular às vezes fica congestionado por um tempo: aí escolha outro no `/models`. Ao trocar de modelos, o menu testa os que rodam por API e avisa quais não estão respondendo.
- Se o modelo de busca por API estiver fora do ar, os documentos entram mesmo assim e são achados pelas palavras; o Alexandria faz sozinho os vetores que faltam na próxima vez que abrir.
- Trocar o modelo de busca exige preparar a biblioteca de novo para ele: o Alexandria faz isso sozinho na próxima vez que abrir, recalculando só os vetores a partir do índice, sem ler os documentos de novo (se for interrompido, continua de onde parou). Por API, isso gasta cerca de meio milhão de tokens a cada mil páginas.

## Para usuários avançados

- `dados/config.json` guarda as escolhas do instalador: `modelo` (um `.gguf` em `recursos/`) e `gpu`; `desligados` lista os documentos e os ZIMs (pelo nome do arquivo) desligados com `/off`. A chave `zim` das versões anteriores, que escolhia um ZIM só, é convertida sozinha: os outros ZIMs de `recursos/` começam desligados. Um ajuste ali é manual: `contexto_busca` (padrão 4096) é o contexto dos servidores de embeddings e de reranking. Cada 4096 a mais custa cerca de 1 GB de memória de vídeo para os dois juntos. Diminua se o modelo de linguagem não couber na memória de vídeo; abaixo de 4096, os trechos mais longos podem não caber e a busca pode falhar.
- `dados/config.json` também guarda, em `modelos`, onde cada modelo roda: `linguagem`, `busca` e `selecao`, cada um com `provedor` (`local`, um serviço como `openrouter`, ou `personalizado` com a sua `url`) e `modelo`. Os limiares da busca foram medidos com os modelos locais, com os grátis do OpenRouter que o menu sugere e com os primeiros da Jina; outro modelo por API pode trazer os seus, e `limiar` (a similaridade mínima do modelo de busca nos documentos, ou a nota mínima do reranker), `limiar_zim` e `dimensoes` (quantos números de cada vetor o índice guarda: 512 nos modelos treinados para isso, 0 para todos) mudam isso. `eval --verbose` mostra as similaridades e as notas para escolher.
- `search` mostra os trechos encontrados e a similaridade de cada um, sem o modelo de linguagem; `ask --verbose` também mostra as similaridades, os trechos e a resposta bruta.
- `import --rebuild` lê todos os documentos de novo, do zero.
- `logs/` guarda o registro de cada servidor, o `respostas.log`, com cada resposta do modelo (pergunta, trechos enviados e texto bruto), para investigar respostas estranhas, e o `erros.log`, com os detalhes de erros inesperados.
- Quem usava uma versão anterior não precisa fazer nada: os documentos de `recursos/pdfs` vão sozinhos para a pasta `biblioteca`.

## Para desenvolvedores

```
python alexandria.py eval                 # mede a busca com avaliacao.json (--full gera as respostas, --verbose mostra as notas)
python testes.py                          # confere em segundos se o programa funciona, com modelos de mentira: sem internet nem chave
python alexandria.py bench                # mede tokens/s (--ngl 0 usa só a CPU)
```

`avaliacao.json` lista perguntas e onde a resposta está: `"arquivo.pdf:página"` (a página do PDF, não a impressa), `"livro.epub:palavra do título do capítulo"` para arquivos sem páginas, `"zim:palavra do título"` ou `[]` quando a resposta certa é "não achei". `eval` confere a busca; `eval --full` também confere se o modelo citou a fonte certa.

O `alexandria.py` também roda no Linux, sem o instalador (para testar com modelos por API na nuvem, por exemplo): copie o `dados/config.json`, ponha as chaves no `.env` e, para os ZIMs, o `kiwix-serve` e o `kiwix-manage` em `bin/kiwix/` (no Linux, sem `.exe`). O código está em inglês; as mensagens e as respostas, em português do Brasil.

## Limitações

- A página impressa é uma estimativa: um PDF sem numeração própria nem números de página no texto (um livro escaneado que o OCR leu mal, duas páginas do livro por página do PDF) é citado pela página do PDF. EPUB e os outros formatos não têm páginas fixas, então são citados pelo capítulo ou seção.
- O título e o autor dependem das propriedades do documento: um arquivo sem elas é citado pelo nome, e um valor errado nelas aparece na citação.
- Um PDF sem marcadores não tem capítulos nas citações, e a introdução dele conta como texto normal.
- EPUBs protegidos por DRM não podem ser lidos.
- O modelo pode errar ao resumir: confira a fonte citada.
- A busca foi ajustada e avaliada com o ZIM do Stack Overflow e conferida com um ZIM pequeno da Wikipédia (artigos de química), sozinhos e juntos; a Wikipédia completa ainda não foi medida.
- Páginas salvas com `/save` guardam só o texto, sem imagens. Páginas que montam o texto com JavaScript ou pedem login não dão para salvar assim: salve-as pelo navegador (Ctrl+S, "somente HTML") na pasta `biblioteca`.
