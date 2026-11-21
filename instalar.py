"""Instalador do Alexandria: instala os pacotes Python e baixa, confere e organiza programas, modelos e o ZIM.
Usa só a biblioteca padrão, para rodar antes de qualquer pacote estar instalado. Pode rodar de novo: pula o que já existe."""
import argparse
import hashlib
import importlib.util
import json
import re
import subprocess
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RECURSOS = ROOT / "recursos"
BIN = ROOT / "bin"
DADOS = ROOT / "dados"
CONFIG = DADOS / "config.json"
CABECALHO = {"User-Agent": "Alexandria-instalador"}

# Módulo importado -> pacote do pip (o mesmo que está no requirements.txt).
PACOTES = {"numpy": "numpy", "pymupdf": "PyMuPDF", "rich": "rich", "prompt_toolkit": "prompt_toolkit",
           "win32api": "pywin32", "bs4": "beautifulsoup4"}


def hf(repo, revisao, arquivo, tamanho, sha256, **extra):
    """Arquivo do Hugging Face fixado numa revisão: o download é sempre o mesmo arquivo conferido."""
    return {"arquivo": arquivo, "url": f"https://huggingface.co/{repo}/resolve/{revisao}/{arquivo}",
            "tamanho": tamanho, "sha256": sha256, **extra}


PROGRAMAS = [
    {"nome": "llama.cpp b12032 (Vulkan)", "pasta": BIN / "llama", "versao": "b12032",
     "arquivo": "llama-b12032-bin-win-vulkan-x64.zip", "tamanho": 37523450,
     "url": "https://github.com/ggml-org/llama.cpp/releases/download/b12032/llama-b12032-bin-win-vulkan-x64.zip",
     "sha256": "19a8bbf269fa683ae7bc04f886c9c2a93e0655c2606f37d2b60069bf9e8bcc32"},
    {"nome": "kiwix-tools 3.7.0", "pasta": BIN / "kiwix", "versao": "3.7.0-2",
     "arquivo": "kiwix-tools_win-i686-3.7.0-2.zip", "tamanho": 11735149,
     "url": "https://download.kiwix.org/release/kiwix-tools/kiwix-tools_win-i686-3.7.0-2.zip",
     "sha256": "27c57e4c5f4c28746e721045e28713a2f2a82c92254b5c8eba1bcf269b6ca766"},
]
OCR = {"nome": "dados do OCR em português", "arquivo": "por.traineddata", "tamanho": 15336931,
       "url": "https://raw.githubusercontent.com/tesseract-ocr/tessdata/"
              "d87b3cbc75555bd3282e0cadab5e159e2d468396/por.traineddata",
       "sha256": "016c6a371bb1e4c48fe521908cf3ba3d751fade0ab846ad5d4086b563f5c528c"}
MODELOS = {
    "2b": hf("unsloth/Qwen3.5-2B-GGUF", "f6d5376be1edb4d416d56da11e5397a961aca8ae", "Qwen3.5-2B-Q4_K_M.gguf",
             1280835840, "aaf42c8b7c3cab2bf3d69c355048d4a0ee9973d48f16c731c0520ee914699223",
             nome="Qwen3.5-2B", descricao="para PCs sem GPU ou com pouca VRAM; respostas mais simples"),
    "4b": hf("unsloth/Qwen3.5-4B-GGUF", "e87f176479d0855a907a41277aca2f8ee7a09523", "Qwen3.5-4B-Q4_K_M.gguf",
             2740937888, "00fe7986ff5f6b463e62455821146049db6f9313603938a70800d1fb69ef11a4",
             nome="Qwen3.5-4B", descricao="o mais testado; cerca de 16 tokens/s numa GPU de 8 GB"),
    "9b": hf("unsloth/Qwen3.5-9B-GGUF", "3885219b6810b007914f3a7950a8d1b469d598a5", "Qwen3.5-9B-Q4_K_M.gguf",
             5680522464, "03b74727a860a56338e042c4420bb3f04b2fec5734175f4cb9fa853daf52b7e8",
             nome="Qwen3.5-9B", descricao="respostas melhores, mais lento; pede GPU com 8 GB ou mais (não testado)"),
}
EMBEDDINGS = hf("Qwen/Qwen3-Embedding-0.6B-GGUF", "370f27d7550e0def9b39c1f16d3fbaa13aa67728",
                "Qwen3-Embedding-0.6B-Q8_0.gguf", 639150592,
                "06507c7b42688469c4e7298b0a1e16deff06caf291cf0a5b278c308249c3e439", nome="modelo de embeddings")
RERANKER = hf("ggml-org/Qwen3-Reranker-0.6B-Q8_0-GGUF", "a02f48bb4f057028298c21fa033da2b30d7742d5",
              "qwen3-reranker-0.6b-q8_0.gguf", 639153184,
              "22c9979ce4fbcdc5acdc310c6641c32797eff1aa980b8f7a2db8a8ea23429a48", nome="modelo de reranking")
ZIM_NOME = "pt.stackoverflow.com_mul_all"
CATALOGO = f"https://opds.library.kiwix.org/catalog/v2/entries?name={ZIM_NOME}"

SIM = False  # --sim: aceita as respostas padrão sem perguntar


def legivel(n):
    return f"{n / 1e9:.1f} GB".replace(".", ",") if n >= 1e9 else f"{n / 1e6:.0f} MB"


def perguntar(texto, padrao):
    if SIM or not sys.stdin.isatty():
        print(f"{texto}{padrao}")
        return padrao
    return input(texto).strip().lower() or padrao


def confirmar(texto, padrao=True):
    resposta = perguntar(f"{texto} [{'S/n' if padrao else 's/N'}] ", "s" if padrao else "n")
    return resposta.startswith("s")


def abrir(url, inicio=0):
    cabecalho = dict(CABECALHO, **({"Range": f"bytes={inicio}-"} if inicio else {}))
    return urllib.request.urlopen(urllib.request.Request(url, headers=cabecalho), timeout=60)


def baixar(item, destino):
    """Baixa para .part (continua de onde parou se for interrompido), confere o SHA-256 e só então renomeia."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    parcial = destino.with_name(destino.name + ".part")
    feito = parcial.stat().st_size if parcial.exists() else 0
    soma = hashlib.sha256()
    if feito:
        with open(parcial, "rb") as f:
            while bloco := f.read(1 << 22):
                soma.update(bloco)
    with abrir(item["url"], feito) as resp:
        if feito and resp.status != 206:  # o servidor não continuou: recomeça
            feito, soma = 0, hashlib.sha256()
        with open(parcial, "ab" if feito else "wb") as f:
            ultimo = -1
            while bloco := resp.read(1 << 20):
                f.write(bloco)
                soma.update(bloco)
                feito += len(bloco)
                pct = feito * 100 // item["tamanho"]
                if pct != ultimo:
                    print(f"\r  {item['arquivo']}: {pct}% de {legivel(item['tamanho'])}", end="", flush=True)
                    ultimo = pct
    print()
    if soma.hexdigest() != item["sha256"]:
        parcial.unlink()
        sys.exit(f"O arquivo {item['arquivo']} veio corrompido ou diferente do esperado. Rode o instalador de novo.")
    parcial.replace(destino)


def conferir(caminho, item):
    with open(caminho, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest() == item["sha256"]


def instalar_pacotes():
    faltam = [pip for modulo, pip in PACOTES.items() if importlib.util.find_spec(modulo) is None]
    if not faltam:
        print("Pacotes Python: já instalados.")
        return
    print(f"Pacotes Python que faltam: {', '.join(faltam)}")
    comando = [sys.executable, "-m", "pip", "install", "-r", str(ROOT / "requirements.txt")]
    if not confirmar("Instalar agora com o pip?"):
        sys.exit("Instale com: " + " ".join(comando))
    subprocess.run(comando, check=True)


def instalar_programa(p):
    marca = p["pasta"] / ".versao"
    if marca.exists() and marca.read_text().strip() == p["versao"]:
        print(f"{p['nome']}: já instalado.")
        return
    local = RECURSOS / p["arquivo"]  # um zip já baixado à mão é reaproveitado
    if local.exists() and local.stat().st_size == p["tamanho"] and conferir(local, p):
        zip_ = local
        print(f"{p['nome']}: usando {local.relative_to(ROOT)}")
    else:
        zip_ = DADOS / p["arquivo"]
        print(f"{p['nome']}: baixando")
        baixar(p, zip_)
    with zipfile.ZipFile(zip_) as z:
        z.extractall(p["pasta"])
    if zip_ != local:
        zip_.unlink()
    marca.write_text(p["versao"])


def instalar_arquivo(item, pasta):
    destino = pasta / item["arquivo"]
    if destino.exists() and destino.stat().st_size == item["tamanho"]:
        return
    print(f"{item.get('nome', item['arquivo'])}: baixando")
    baixar(item, destino)


def detectar_gpu():
    """Maior GPU que o llama.cpp enxerga, como (nome, MiB), ou None."""
    try:
        saida = subprocess.run([str(BIN / "llama" / "llama-server.exe"), "--list-devices"],
                               capture_output=True, text=True, timeout=120).stdout
    except (OSError, subprocess.TimeoutExpired):
        return None
    gpus = [(nome, int(mib)) for nome, mib in re.findall(r"^\s*\w+\d+: (.+?) \((\d+) MiB", saida, re.M)]
    return max(gpus, key=lambda g: g[1], default=None)


def modelos_proprios():
    """Outros .gguf que o usuário pôs em recursos/, que também podem ser escolhidos."""
    conhecidos = {m["arquivo"] for m in (*MODELOS.values(), EMBEDDINGS, RERANKER)}
    return {str(n): {"arquivo": p.name, "nome": p.stem, "tamanho": p.stat().st_size}
            for n, p in enumerate((p for p in sorted(RECURSOS.glob("*.gguf")) if p.name not in conhecidos
                                   and not re.search(r"mmproj|embed|rerank", p.name, re.I)), 1)}


def escolher_modelo(gpu, atual, pedido):
    if gpu:
        print(f"GPU: {gpu[0]} ({gpu[1] / 1024:.0f} GB)")
        recomendado = "9b" if gpu[1] >= 11000 else "4b" if gpu[1] >= 5000 else "2b"
    else:
        print("Nenhuma GPU encontrada: o modelo vai rodar na CPU, bem mais devagar.")
        recomendado = "2b"
    if pedido:
        return MODELOS[pedido]
    opcoes = MODELOS | modelos_proprios()
    padrao = next((k for k, m in opcoes.items() if m["arquivo"] == atual), recomendado)
    print("Modelo de linguagem:")
    for chave, m in opcoes.items():
        descricao = m.get("descricao", "baixado por você, não testado")
        marcas = (" [recomendado]" if chave == recomendado else "") + (
            " [já baixado]" if chave in MODELOS and (RECURSOS / m["arquivo"]).exists() else "")
        print(f"  {chave:>2}  {m['nome']} ({legivel(m['tamanho'])}): {descricao}{marcas}")
    while (escolha := perguntar(f"Escolha [{padrao}]: ", padrao)) not in opcoes:
        print(f"Responda {', '.join(opcoes)}.")
    return opcoes[escolha]


def zim_mais_recente():
    """Versão mais nova do ZIM no catálogo do Kiwix, com tamanho e SHA-256 tirados do metalink. None se offline."""
    try:
        with abrir(CATALOGO) as resp:
            feed = ET.fromstring(resp.read())
        link = next(l.get("href") for l in feed.iter("{http://www.w3.org/2005/Atom}link")
                    if l.get("rel") == "http://opds-spec.org/acquisition/open-access")
        with abrir(link) as resp:
            meta = ET.fromstring(resp.read())
    except (OSError, ET.ParseError, StopIteration):
        return None
    ns = {"m": "urn:ietf:params:xml:ns:metalink"}
    arquivo = meta.find("m:file", ns)
    return {"nome": "ZIM do Stack Overflow em Português", "arquivo": arquivo.get("name"),
            "url": link.removesuffix(".meta4"), "tamanho": int(arquivo.findtext("m:size", namespaces=ns)),
            "sha256": arquivo.findtext("m:hash[@type='sha-256']", namespaces=ns)}


def escolher_zim():
    """Devolve (arquivo do ZIM a usar ou None, item a baixar ou None)."""
    existentes = sorted(RECURSOS.glob(f"{ZIM_NOME}_*.zim"))
    novo = zim_mais_recente()
    if novo is None:
        print("Não consegui consultar o catálogo do Kiwix" +
              (f"; mantendo {existentes[-1].name}." if existentes else "; o ZIM fica para depois."))
        return (existentes[-1].name if existentes else None), None
    if (RECURSOS / novo["arquivo"]).exists():
        return novo["arquivo"], None
    if existentes:
        if confirmar(f"Há uma versão mais nova do ZIM ({novo['arquivo']}, {legivel(novo['tamanho'])}). Baixar?",
                     padrao=False):
            return novo["arquivo"], novo
        return existentes[-1].name, None
    if confirmar(f"Baixar o ZIM do Stack Overflow em Português ({legivel(novo['tamanho'])})?"):
        return novo["arquivo"], novo
    return None, None


def main():
    global SIM
    parser = argparse.ArgumentParser(description="Instala o que o Alexandria precisa.")
    parser.add_argument("--sim", action="store_true", help="aceita as opções padrão sem perguntar")
    parser.add_argument("--modelo", choices=MODELOS, help="modelo de linguagem, sem perguntar")
    args = parser.parse_args()
    SIM = args.sim
    if sys.platform != "win32":
        sys.exit("Por enquanto o Alexandria só roda no Windows.")
    if sys.version_info < (3, 11):
        sys.exit("O Alexandria precisa do Python 3.11 ou mais novo.")
    config = json.loads(CONFIG.read_text(encoding="utf-8")) if CONFIG.exists() else {}

    print("== Pacotes Python")
    instalar_pacotes()
    print("\n== Programas")
    for p in PROGRAMAS:
        instalar_programa(p)
    instalar_arquivo(OCR, BIN / "tessdata")
    print(f"{OCR['nome']}: ok")

    print("\n== Modelos e acervo")
    gpu = detectar_gpu()
    modelo = escolher_modelo(gpu, config.get("modelo"), args.modelo)
    zim, zim_novo = escolher_zim()
    pendentes = [(m, RECURSOS) for m in (modelo, EMBEDDINGS, RERANKER, zim_novo)
                 if m and not ((RECURSOS / m["arquivo"]).exists()
                               and (RECURSOS / m["arquivo"]).stat().st_size == m["tamanho"])]
    if pendentes:
        total = sum(m["tamanho"] for m, _ in pendentes)
        print("Para baixar: " + ", ".join(f"{m['nome']} ({legivel(m['tamanho'])})" for m, _ in pendentes))
        if not confirmar(f"Baixar {legivel(total)} agora?"):
            sys.exit("Nada foi baixado. Rode o instalador de novo quando quiser.")
        for item, pasta in pendentes:
            instalar_arquivo(item, pasta)
    else:
        print("Modelos e ZIM: já baixados.")

    DADOS.mkdir(exist_ok=True)
    config.update(modelo=modelo["arquivo"], zim=zim, gpu=gpu is not None)
    CONFIG.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
    (RECURSOS / "pdfs").mkdir(parents=True, exist_ok=True)
    print(f"\nPronto. Modelo: {modelo['nome']}. ZIM: {zim or 'nenhum'}.")
    print("Coloque seus PDFs em recursos\\pdfs e rode:\n  python alexandria.py index\n  python alexandria.py iniciar")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit("\nInterrompido. Rode de novo para continuar: os downloads seguem de onde pararam.")
    except (urllib.error.URLError, TimeoutError, ConnectionError) as erro:
        sys.exit(f"\nFalha de rede: {erro}. Rode de novo para continuar: os downloads seguem de onde pararam.")
