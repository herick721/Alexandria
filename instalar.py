"""Alexandria installer: installs the Python packages and downloads, verifies and organizes programs, models and
the ZIM. Uses only the standard library, so it runs before any package is installed. Safe to run again: it skips
whatever is already there. Messages are in Portuguese, like the rest of the user interface."""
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
RESOURCES = ROOT / "recursos"
BIN = ROOT / "bin"
DATA = ROOT / "dados"
CONFIG_FILE = DATA / "config.json"
HEADERS = {"User-Agent": "Alexandria-instalador"}

# Imported module -> pip package (the same ones as in requirements.txt).
PACKAGES = {"numpy": "numpy", "pymupdf": "PyMuPDF", "rich": "rich", "prompt_toolkit": "prompt_toolkit",
            "win32api": "pywin32", "bs4": "beautifulsoup4"}


def hf(repo, revision, file, size, sha256, **extra):
    """Hugging Face file pinned to a revision: the download is always the same verified file."""
    return {"file": file, "url": f"https://huggingface.co/{repo}/resolve/{revision}/{file}",
            "size": size, "sha256": sha256, **extra}


PROGRAMS = [
    {"name": "llama.cpp b12032 (Vulkan)", "folder": BIN / "llama", "version": "b12032",
     "file": "llama-b12032-bin-win-vulkan-x64.zip", "size": 37523450,
     "url": "https://github.com/ggml-org/llama.cpp/releases/download/b12032/llama-b12032-bin-win-vulkan-x64.zip",
     "sha256": "19a8bbf269fa683ae7bc04f886c9c2a93e0655c2606f37d2b60069bf9e8bcc32"},
    {"name": "kiwix-tools 3.7.0", "folder": BIN / "kiwix", "version": "3.7.0-2",
     "file": "kiwix-tools_win-i686-3.7.0-2.zip", "size": 11735149,
     "url": "https://download.kiwix.org/release/kiwix-tools/kiwix-tools_win-i686-3.7.0-2.zip",
     "sha256": "27c57e4c5f4c28746e721045e28713a2f2a82c92254b5c8eba1bcf269b6ca766"},
]
OCR = {"name": "dados do OCR em português", "file": "por.traineddata", "size": 15336931,
       "url": "https://raw.githubusercontent.com/tesseract-ocr/tessdata/"
              "d87b3cbc75555bd3282e0cadab5e159e2d468396/por.traineddata",
       "sha256": "016c6a371bb1e4c48fe521908cf3ba3d751fade0ab846ad5d4086b563f5c528c"}
MODELS = {
    "2b": hf("unsloth/Qwen3.5-2B-GGUF", "f6d5376be1edb4d416d56da11e5397a961aca8ae", "Qwen3.5-2B-Q4_K_M.gguf",
             1280835840, "aaf42c8b7c3cab2bf3d69c355048d4a0ee9973d48f16c731c0520ee914699223",
             name="Qwen3.5-2B", description="para PCs sem GPU ou com pouca VRAM; respostas mais simples"),
    "4b": hf("unsloth/Qwen3.5-4B-GGUF", "e87f176479d0855a907a41277aca2f8ee7a09523", "Qwen3.5-4B-Q4_K_M.gguf",
             2740937888, "00fe7986ff5f6b463e62455821146049db6f9313603938a70800d1fb69ef11a4",
             name="Qwen3.5-4B", description="o mais testado; cerca de 16 tokens/s numa GPU de 8 GB"),
    "9b": hf("unsloth/Qwen3.5-9B-GGUF", "3885219b6810b007914f3a7950a8d1b469d598a5", "Qwen3.5-9B-Q4_K_M.gguf",
             5680522464, "03b74727a860a56338e042c4420bb3f04b2fec5734175f4cb9fa853daf52b7e8",
             name="Qwen3.5-9B", description="respostas melhores, mais lento; pede GPU com 8 GB ou mais (não testado)"),
}
EMBEDDINGS = hf("Qwen/Qwen3-Embedding-0.6B-GGUF", "370f27d7550e0def9b39c1f16d3fbaa13aa67728",
                "Qwen3-Embedding-0.6B-Q8_0.gguf", 639150592,
                "06507c7b42688469c4e7298b0a1e16deff06caf291cf0a5b278c308249c3e439", name="modelo de embeddings")
RERANKER = hf("ggml-org/Qwen3-Reranker-0.6B-Q8_0-GGUF", "a02f48bb4f057028298c21fa033da2b30d7742d5",
              "qwen3-reranker-0.6b-q8_0.gguf", 639153184,
              "22c9979ce4fbcdc5acdc310c6641c32797eff1aa980b8f7a2db8a8ea23429a48", name="modelo de reranking")
ZIM_NAME = "pt.stackoverflow.com_mul_all"
CATALOG = f"https://opds.library.kiwix.org/catalog/v2/entries?name={ZIM_NAME}"

ASSUME_YES = False  # --sim: accepts the default answers without asking


def readable(n):
    return f"{n / 1e9:.1f} GB".replace(".", ",") if n >= 1e9 else f"{n / 1e6:.0f} MB"


def ask(text, default):
    if ASSUME_YES or not sys.stdin.isatty():
        print(f"{text}{default}")
        return default
    return input(text).strip().lower() or default


def confirm(text, default=True):
    answer = ask(f"{text} [{'S/n' if default else 's/N'}] ", "s" if default else "n")
    return answer.startswith("s")


def open_url(url, start=0):
    headers = dict(HEADERS, **({"Range": f"bytes={start}-"} if start else {}))
    return urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60)


def download(item, dest):
    """Downloads to .part (resuming where it stopped if interrupted), verifies the SHA-256 and only then renames."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    partial = dest.with_name(dest.name + ".part")
    done = partial.stat().st_size if partial.exists() else 0
    digest = hashlib.sha256()
    if done:
        with open(partial, "rb") as f:
            while block := f.read(1 << 22):
                digest.update(block)
    with open_url(item["url"], done) as resp:
        if done and resp.status != 206:  # the server did not resume: start over
            done, digest = 0, hashlib.sha256()
        with open(partial, "ab" if done else "wb") as f:
            last = -1
            while block := resp.read(1 << 20):
                f.write(block)
                digest.update(block)
                done += len(block)
                pct = done * 100 // item["size"]
                if pct != last:
                    print(f"\r  {item['file']}: {pct}% de {readable(item['size'])}", end="", flush=True)
                    last = pct
    print()
    if digest.hexdigest() != item["sha256"]:
        partial.unlink()
        sys.exit(f"O arquivo {item['file']} veio corrompido ou diferente do esperado. Rode o instalador de novo.")
    partial.replace(dest)


def verify(path, item):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest() == item["sha256"]


def install_packages():
    missing = [pip for module, pip in PACKAGES.items() if importlib.util.find_spec(module) is None]
    if not missing:
        print("Pacotes Python: já instalados.")
        return
    print(f"Pacotes Python que faltam: {', '.join(missing)}")
    command = [sys.executable, "-m", "pip", "install", "-r", str(ROOT / "requirements.txt")]
    if not confirm("Instalar agora com o pip?"):
        sys.exit("Instale com: " + " ".join(command))
    subprocess.run(command, check=True)


def install_program(p):
    marker = p["folder"] / ".versao"
    if marker.exists() and marker.read_text().strip() == p["version"]:
        print(f"{p['name']}: já instalado.")
        return
    local = RESOURCES / p["file"]  # a zip the user already downloaded by hand is reused
    if local.exists() and local.stat().st_size == p["size"] and verify(local, p):
        archive = local
        print(f"{p['name']}: usando {local.relative_to(ROOT)}")
    else:
        archive = DATA / p["file"]
        print(f"{p['name']}: baixando")
        download(p, archive)
    with zipfile.ZipFile(archive) as z:
        z.extractall(p["folder"])
    if archive != local:
        archive.unlink()
    marker.write_text(p["version"])


def install_file(item, folder):
    dest = folder / item["file"]
    if dest.exists() and dest.stat().st_size == item["size"]:
        return
    print(f"{item.get('name', item['file'])}: baixando")
    download(item, dest)


def detect_gpu():
    """Largest GPU that llama.cpp sees, as (name, MiB), or None."""
    try:
        output = subprocess.run([str(BIN / "llama" / "llama-server.exe"), "--list-devices"],
                                capture_output=True, text=True, timeout=120).stdout
    except (OSError, subprocess.TimeoutExpired):
        return None
    gpus = [(name, int(mib)) for name, mib in re.findall(r"^\s*\w+\d+: (.+?) \((\d+) MiB", output, re.M)]
    return max(gpus, key=lambda g: g[1], default=None)


def own_models():
    """Other .gguf files the user put in recursos/, which can also be chosen."""
    known = {m["file"] for m in (*MODELS.values(), EMBEDDINGS, RERANKER)}
    return {str(n): {"file": p.name, "name": p.stem, "size": p.stat().st_size}
            for n, p in enumerate((p for p in sorted(RESOURCES.glob("*.gguf")) if p.name not in known
                                   and not re.search(r"mmproj|embed|rerank", p.name, re.I)), 1)}


def choose_model(gpu, current, requested):
    if gpu:
        print(f"GPU: {gpu[0]} ({gpu[1] / 1024:.0f} GB)")
        recommended = "9b" if gpu[1] >= 11000 else "4b" if gpu[1] >= 5000 else "2b"
    else:
        print("Nenhuma GPU encontrada: o modelo vai rodar na CPU, bem mais devagar.")
        recommended = "2b"
    if requested:
        return MODELS[requested]
    options = MODELS | own_models()
    default = next((k for k, m in options.items() if m["file"] == current), recommended)
    print("Modelo de linguagem:")
    for key, m in options.items():
        description = m.get("description", "baixado por você, não testado")
        tags = (" [recomendado]" if key == recommended else "") + (
            " [já baixado]" if key in MODELS and (RESOURCES / m["file"]).exists() else "")
        print(f"  {key:>2}  {m['name']} ({readable(m['size'])}): {description}{tags}")
    while (choice := ask(f"Escolha [{default}]: ", default)) not in options:
        print(f"Responda {', '.join(options)}.")
    return options[choice]


def latest_zim():
    """Newest version of the ZIM in the Kiwix catalog, with size and SHA-256 taken from the metalink.
    None when offline."""
    try:
        with open_url(CATALOG) as resp:
            feed = ET.fromstring(resp.read())
        link = next(l.get("href") for l in feed.iter("{http://www.w3.org/2005/Atom}link")
                    if l.get("rel") == "http://opds-spec.org/acquisition/open-access")
        with open_url(link) as resp:
            meta = ET.fromstring(resp.read())
    except (OSError, ET.ParseError, StopIteration):
        return None
    ns = {"m": "urn:ietf:params:xml:ns:metalink"}
    entry = meta.find("m:file", ns)
    return {"name": "ZIM do Stack Overflow em Português", "file": entry.get("name"),
            "url": link.removesuffix(".meta4"), "size": int(entry.findtext("m:size", namespaces=ns)),
            "sha256": entry.findtext("m:hash[@type='sha-256']", namespaces=ns)}


def choose_zim():
    """Returns (ZIM file to use or None, item to download or None)."""
    existing = sorted(RESOURCES.glob(f"{ZIM_NAME}_*.zim"))
    newest = latest_zim()
    if newest is None:
        print("Não consegui consultar o catálogo do Kiwix" +
              (f"; mantendo {existing[-1].name}." if existing else "; o ZIM fica para depois."))
        return (existing[-1].name if existing else None), None
    if (RESOURCES / newest["file"]).exists():
        return newest["file"], None
    if existing:
        if confirm(f"Há uma versão mais nova do ZIM ({newest['file']}, {readable(newest['size'])}). Baixar?",
                   default=False):
            return newest["file"], newest
        return existing[-1].name, None
    if confirm(f"Baixar o ZIM do Stack Overflow em Português ({readable(newest['size'])})?"):
        return newest["file"], newest
    return None, None


def main():
    global ASSUME_YES
    parser = argparse.ArgumentParser(description="Instala o que o Alexandria precisa.")
    parser.add_argument("--sim", action="store_true", help="aceita as opções padrão sem perguntar")
    parser.add_argument("--modelo", choices=MODELS, help="modelo de linguagem, sem perguntar")
    args = parser.parse_args()
    ASSUME_YES = args.sim
    if sys.platform != "win32":
        sys.exit("Por enquanto o Alexandria só roda no Windows.")
    if sys.version_info < (3, 11):
        sys.exit("O Alexandria precisa do Python 3.11 ou mais novo.")
    # Config keys stay in Portuguese so existing installs keep working.
    config = json.loads(CONFIG_FILE.read_text(encoding="utf-8")) if CONFIG_FILE.exists() else {}

    print("== Pacotes Python")
    install_packages()
    print("\n== Programas")
    for p in PROGRAMS:
        install_program(p)
    install_file(OCR, BIN / "tessdata")
    print(f"{OCR['name']}: ok")

    print("\n== Modelos e acervo")
    gpu = detect_gpu()
    model = choose_model(gpu, config.get("modelo"), args.modelo)
    zim, new_zim = choose_zim()
    pending = [m for m in (model, EMBEDDINGS, RERANKER, new_zim)
               if m and not ((RESOURCES / m["file"]).exists() and (RESOURCES / m["file"]).stat().st_size == m["size"])]
    if pending:
        total = sum(m["size"] for m in pending)
        print("Para baixar: " + ", ".join(f"{m['name']} ({readable(m['size'])})" for m in pending))
        if not confirm(f"Baixar {readable(total)} agora?"):
            sys.exit("Nada foi baixado. Rode o instalador de novo quando quiser.")
        for item in pending:
            install_file(item, RESOURCES)
    else:
        print("Modelos e ZIM: já baixados.")

    DATA.mkdir(exist_ok=True)
    config.update(modelo=model["file"], zim=zim, gpu=gpu is not None)
    config.setdefault("contexto_busca", 4096)  # manual setting, see the README
    CONFIG_FILE.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
    (RESOURCES / "pdfs").mkdir(parents=True, exist_ok=True)
    print(f"\nPronto. Modelo: {model['name']}. ZIM: {zim or 'nenhum'}.")
    print("Coloque seus PDFs em recursos\\pdfs e rode:\n  python alexandria.py index\n  python alexandria.py iniciar")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit("\nInterrompido. Rode de novo para continuar: os downloads seguem de onde pararam.")
    except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
        sys.exit(f"\nFalha de rede: {error}. Rode de novo para continuar: os downloads seguem de onde pararam.")
