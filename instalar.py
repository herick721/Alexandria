"""Alexandria installer: installs the Python packages and downloads, verifies and organizes programs, models and
a ZIM. Uses only the standard library, so it runs before any package is installed. Safe to run again: it skips
whatever is already there. Messages are in Portuguese, like the rest of the user interface.

alexandria.py imports it for the ZIM menu, the Kiwix catalog and the downloads (/download)."""
import argparse
import contextlib
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import unicodedata
import urllib.error
import urllib.parse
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
OCR = {"name": "leitura de PDFs escaneados (OCR)", "file": "por.traineddata", "size": 15336931,
       "url": "https://raw.githubusercontent.com/tesseract-ocr/tessdata/"
              "d87b3cbc75555bd3282e0cadab5e159e2d468396/por.traineddata",
       "sha256": "016c6a371bb1e4c48fe521908cf3ba3d751fade0ab846ad5d4086b563f5c528c"}
MODELS = {
    "2b": hf("unsloth/Qwen3.5-2B-GGUF", "f6d5376be1edb4d416d56da11e5397a961aca8ae", "Qwen3.5-2B-Q4_K_M.gguf",
             1280835840, "aaf42c8b7c3cab2bf3d69c355048d4a0ee9973d48f16c731c0520ee914699223",
             name="Qwen3.5-2B", description="para PCs sem placa de vídeo ou com pouca memória nela; respostas mais "
                                           "simples"),
    "4b": hf("unsloth/Qwen3.5-4B-GGUF", "e87f176479d0855a907a41277aca2f8ee7a09523", "Qwen3.5-4B-Q4_K_M.gguf",
             2740937888, "00fe7986ff5f6b463e62455821146049db6f9313603938a70800d1fb69ef11a4",
             name="Qwen3.5-4B", description="o mais testado; responde em 20 a 40 s numa placa de vídeo de 8 GB"),
    "9b": hf("unsloth/Qwen3.5-9B-GGUF", "3885219b6810b007914f3a7950a8d1b469d598a5", "Qwen3.5-9B-Q4_K_M.gguf",
             5680522464, "03b74727a860a56338e042c4420bb3f04b2fec5734175f4cb9fa853daf52b7e8",
             name="Qwen3.5-9B", description="respostas melhores, mais lento; pede placa de vídeo com 8 GB ou mais "
                                           "(não testado)"),
}
EMBEDDINGS = hf("Qwen/Qwen3-Embedding-0.6B-GGUF", "370f27d7550e0def9b39c1f16d3fbaa13aa67728",
                "Qwen3-Embedding-0.6B-Q8_0.gguf", 639150592,
                "06507c7b42688469c4e7298b0a1e16deff06caf291cf0a5b278c308249c3e439",
                name="modelo de busca (embeddings)")
RERANKER = hf("ggml-org/Qwen3-Reranker-0.6B-Q8_0-GGUF", "a02f48bb4f057028298c21fa033da2b30d7742d5",
              "qwen3-reranker-0.6b-q8_0.gguf", 639153184,
              "22c9979ce4fbcdc5acdc310c6641c32797eff1aa980b8f7a2db8a8ea23429a48",
              name="modelo de seleção de trechos (reranking)")
# Video memory taken by the embedding and reranking servers and by the language model's context (rough estimate,
# with contexto_busca at 4096): a model file bigger than the GPU memory minus this may not fit.
VRAM_RESERVE = 2e9

CATALOG = "https://opds.library.kiwix.org/catalog/v2/entries"
ATOM = "{http://www.w3.org/2005/Atom}"
# ZIMs offered by the installer: the most popular ones in Portuguese, as (catalog name, flavour, description).
# Size and version come from the Kiwix catalog. "nopic" where there is a choice: Alexandria only reads the text.
POPULAR_ZIMS = [
    ("wikipedia_pt_top", "nopic", "Wikipédia: os artigos mais importantes, sem imagens"),
    ("wikipedia_pt_all", "nopic", "Wikipédia completa, sem imagens"),
    ("wiktionary_pt_all", "nopic", "Wikcionário: dicionário"),
    ("gutenberg_pt_all", "", "Projeto Gutenberg: livros em domínio público"),
    ("wikisource_pt_all", "nopic", "Wikisource: textos em domínio público"),
    ("wikibooks_pt_all", "nopic", "Wikilivros: livros didáticos e manuais"),
    ("wikipedia_pt_medicine", "nopic", "Wikipédia: medicina e saúde"),
    ("pt.stackoverflow.com_mul_all", "", "Stack Overflow em Português: perguntas e respostas de programação"),
]
RECOMMENDED_ZIM = "wikipedia_pt_top_nopic"
FLAVOURS = {"nopic": "sem imagens", "mini": "só o resumo de cada artigo", "maxi": "com imagens"}
FLAVOUR_ORDER = {"nopic": 0, "mini": 2, "maxi": 3}  # in search results, the text-only version comes first
VIDEO_CATEGORIES = {"ted"}  # video collections: Alexandria only reads text
LANGUAGES = {"eng": "inglês", "spa": "espanhol", "fra": "francês", "deu": "alemão", "ita": "italiano",
             "mul": "vários idiomas"}

ASSUME_YES = False  # --sim: accepts the default answers without asking
ALWAYS_ASK = False  # set by alexandria.py: inside the program, the menus always wait for an answer


class CorruptDownload(Exception):
    """The downloaded file is not the one expected (its SHA-256 does not match)."""


def readable(n):
    if n >= 1e9:
        return f"{n / 1e9:.1f} GB".replace(".", ",")
    return f"{n / 1e6:.0f} MB" if n >= 1e6 else f"{max(n / 1e3, 1):.0f} KB"


def plain(text):
    """Lowercase and without accents, to compare search terms."""
    return "".join(c for c in unicodedata.normalize("NFD", text.lower()) if unicodedata.category(c) != "Mn")


def interactive():
    return ALWAYS_ASK or (not ASSUME_YES and sys.stdin.isatty())


def ask(text, default):
    if not interactive():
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
        raise CorruptDownload(item["file"])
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
    print("Procurando a placa de vídeo…", flush=True)
    try:
        output = subprocess.run([str(BIN / "llama" / "llama-server.exe"), "--list-devices"],
                                capture_output=True, text=True, timeout=120).stdout
    except (OSError, subprocess.TimeoutExpired):
        return None
    gpus = [(name, int(mib)) for name, mib in re.findall(r"^\s*\w+\d+: (.+?) \((\d+) MiB", output, re.M)]
    return max(gpus, key=lambda g: g[1], default=None)


def is_gguf(path):
    """GGUF files start with these 4 bytes; anything else is another format or an incomplete download."""
    with open(path, "rb") as f:
        return f.read(4) == b"GGUF"


def own_models():
    """Language models the user put in recursos/ (.gguf files that are not ours, nor embedding, reranking,
    vision or the later parts of a split model)."""
    known = {m["file"] for m in (*MODELS.values(), EMBEDDINGS, RERANKER)}
    others = r"mmproj|embed|rerank|-0000[2-9]-of-|-000[1-9]\d-of-"
    return [{"file": p.name, "name": p.stem, "size": p.stat().st_size, "own": True}
            for p in sorted(RESOURCES.glob("*.gguf"))
            if p.name not in known and not re.search(others, p.name, re.I) and is_gguf(p)]


def wait_own_model(gpu):
    """Explains how to use a model of one's own, opens recursos/ and waits for the file. Returns the model, or None
    to go back to the menu (also when several new files appeared: the menu lists them)."""
    if not interactive():
        return None
    before = {m["file"] for m in own_models()}
    print("\nPara usar um modelo seu:\n"
          "  1. Baixe um modelo de linguagem no formato GGUF (por exemplo, no Hugging Face). A versão Q4_K_M\n"
          "     costuma ser um bom equilíbrio entre qualidade e tamanho.\n"
          f"  2. Coloque o arquivo .gguf nesta pasta, que abri para você:\n     {RESOURCES}")
    limit = gpu[1] * 2**20 - VRAM_RESERVE if gpu else 0
    if limit >= 1.5e9:
        print(f"  Com a sua placa de vídeo de {gpu[1] / 1024:.0f} GB, prefira arquivos de até {readable(limit)}.")
    else:
        print("  Prefira modelos pequenos (até uns 2 GB): sem uma placa de vídeo com memória de sobra, os grandes\n"
              "  ficam muito lentos.")
    RESOURCES.mkdir(parents=True, exist_ok=True)
    try:
        os.startfile(RESOURCES)
    except OSError:
        pass
    while ask("Aperte Enter quando o arquivo estiver lá (ou v para voltar): ", "") != "v":
        new = [m for m in own_models() if m["file"] not in before]
        if len(new) == 1:
            print(f"Encontrei {new[0]['file']}.")
            return new[0]
        if new:
            return None
        broken = [p.name for p in RESOURCES.glob("*.gguf") if not is_gguf(p)]
        print("Ainda não encontrei nenhum modelo novo em recursos." +
              (f" Não parecem modelos GGUF completos: {', '.join(broken)}." if broken else ""))
    return None


def choose_model(gpu, current, requested):
    if gpu:
        print(f"Placa de vídeo: {gpu[0]} ({gpu[1] / 1024:.0f} GB)")
        recommended = MODELS["9b" if gpu[1] >= 11000 else "4b" if gpu[1] >= 5000 else "2b"]
    else:
        print("Não encontrei placa de vídeo compatível: o modelo vai rodar no processador, bem mais devagar.")
        recommended = MODELS["2b"]
    if requested:
        return MODELS[requested]
    while True:
        options = {str(n): m for n, m in enumerate([*MODELS.values(), *own_models()], 1)}
        default = next((k for k, m in options.items() if m["file"] == current),
                       next(k for k, m in options.items() if m is recommended))
        for key, m in options.items():
            tags = [tag for tag, on in (
                ("recomendado", m is recommended),
                ("já baixado", not m.get("own") and (RESOURCES / m["file"]).exists()),
                ("em uso", m["file"] == current),
                ("pode não caber na placa de vídeo",
                 m.get("own") and gpu and m["size"] > gpu[1] * 2**20 - VRAM_RESERVE)) if on]
            description = "baixado por você, não testado" if m.get("own") else m["description"]
            print(f"  {key:>2}  {m['name']} ({readable(m['size'])}): {description}"
                  + (f" [{', '.join(tags)}]" if tags else ""))
        print("   o  Usar um modelo seu: um arquivo .gguf que você mesmo baixou")
        choice = ask(f"Escolha [{default}]: ", default)
        if choice == "o":
            if model := wait_own_model(gpu):
                return model
        elif choice in options:
            return options[choice]
        else:
            print(f"Responda um número de 1 a {len(options)}, ou o.")


def zim_base(file):
    """'wikipedia_pt_top_nopic_2026-10.zim' -> 'wikipedia_pt_top_nopic': the same ZIM in any version."""
    return re.sub(r"_\d{4}-\d{2}\.zim$", "", file)


def zim_date(file):
    return m.group(0) if (m := re.search(r"\d{4}-\d{2}(?=\.zim$)", file)) else ""


def is_zim(path):
    """ZIM files start with these 4 bytes; anything else is another format or an incomplete download."""
    with open(path, "rb") as f:
        return f.read(4) == b"ZIM\x04"


def downloaded_zims():
    """ZIMs in recursos as {base name: file}, only the newest version of each: an older version left behind by an
    update stays out."""
    return {zim_base(p.name): p.name for p in sorted(RESOURCES.glob("*.zim"))}


def adopt_zim_choice(config):
    """config.json used to name the one ZIM in use ("zim", null for none). Now every ZIM in recursos joins the
    answers unless it is turned off, so the others found there are turned off, once, to keep that choice. Returns
    True when the config changed."""
    if "zim" not in config:
        return False
    chosen = zim_base(config.pop("zim") or "")
    others = [file for base, file in downloaded_zims().items() if base != chosen]
    config["desligados"] = sorted(set(config.get("desligados", [])) | set(others))
    return True


def zim_label(z):
    """'Wikipédia, sem imagens', or 'Wikipedia, sem imagens (inglês)' when it is not in Portuguese."""
    label = z["title"] + (f", {FLAVOURS.get(z['flavour'], z['flavour'])}" if z["flavour"] else "")
    languages = z["language"].split(",")
    if "por" not in languages:
        label += f" ({', '.join(LANGUAGES.get(lang, lang) for lang in languages[:3])})"
    return label


def catalog(**query):
    """ZIMs of the Kiwix catalog that match the query, newest version of each. None when offline."""
    try:
        with open_url(f"{CATALOG}?{urllib.parse.urlencode(query)}") as resp:
            feed = ET.fromstring(resp.read())
    except (OSError, ET.ParseError):
        return None
    zims = []
    for entry in feed.iter(f"{ATOM}entry"):
        link = next((l for l in entry.iter(f"{ATOM}link") if l.get("type") == "application/x-zim"), None)
        if link is None:
            continue
        zims.append({"title": entry.findtext(f"{ATOM}title", ""), "name": entry.findtext(f"{ATOM}name", ""),
                     "flavour": entry.findtext(f"{ATOM}flavour") or "",
                     "summary": entry.findtext(f"{ATOM}summary") or "",
                     "category": entry.findtext(f"{ATOM}category") or "",
                     "language": entry.findtext(f"{ATOM}language") or "",
                     "size": int(link.get("length") or 0), "meta4": link.get("href"),
                     "file": link.get("href").rsplit("/", 1)[-1].removesuffix(".meta4")})
    return zims


def zim_download(z, name=None):
    """What to download for a catalog ZIM, with the exact size and the SHA-256 of its metalink. None when offline."""
    try:
        with open_url(z["meta4"]) as resp:
            meta = ET.fromstring(resp.read())
    except (OSError, ET.ParseError):
        return None
    ns = {"m": "urn:ietf:params:xml:ns:metalink"}
    entry = meta.find("m:file", ns)
    if entry is None:
        return None
    return {"name": name or zim_label(z), "file": entry.get("name"), "url": z["meta4"].removesuffix(".meta4"),
            "size": int(entry.findtext("m:size", namespaces=ns)),
            "sha256": entry.findtext("m:hash[@type='sha-256']", namespaces=ns)}


def take_zim(z, local, name=None):
    """Turns a choice into (whether it is settled, item to download or None). A ZIM already downloaded is kept,
    unless the user wants the newer version from the catalog. Not settled when the download data could not be
    read: the menu comes back."""
    if local and (z is None or zim_date(local) >= zim_date(z["file"])):
        print(f"Esse já está baixado ({local}).")
        return True, None
    if local and not confirm(f"Há uma versão mais nova ({z['file']}, {readable(z['size'])}). Baixar?"):
        return True, None
    item = zim_download(z, name)
    if item is None:
        print("Não consegui ler os dados de download desse ZIM; tente de novo mais tarde.")
    return item is not None, item


def search_zims(portuguese):
    """Searches the ZIMs in Portuguese by title, name and description, plus the catalog's own search (which also
    finds the other languages, but understands English words better). Returns the chosen ZIM or None."""
    while term := ask("Buscar (por exemplo: história, futebol, python; Enter volta): ", ""):
        words = plain(term)
        found = sorted((z for z in portuguese
                        if words in plain(" ".join((z["title"], z["name"], z["summary"], z["category"])))),
                       key=lambda z: (z["title"], FLAVOUR_ORDER.get(z["flavour"], 1)))
        seen = {z["file"] for z in found}
        found += [z for z in catalog(q=term, count=20) or [] if z["file"] not in seen]
        found = [z for z in found if z["category"] not in VIDEO_CATEGORIES]
        if not found:
            print("Nada encontrado. Tente outra palavra; nos outros idiomas, a busca entende melhor o inglês.")
            continue
        results = {str(n): z for n, z in enumerate(found[:15], 1)}
        for key, z in results.items():
            print(f"  {key:>2}  {zim_label(z)} ({readable(z['size'])})")
        if (choice := ask("Escolha um número (Enter busca de novo): ", "")) in results:
            return results[choice]
    return None


def wait_own_zim():
    """Explains how to use a ZIM downloaded elsewhere, opens recursos and waits for the file. Returns True when a new
    one arrived."""
    if not interactive():
        return False
    before = {p.name for p in RESOURCES.glob("*.zim")}
    print("\nPara usar um ZIM que você mesmo baixou:\n"
          "  1. Baixe o arquivo .zim, por exemplo em https://library.kiwix.org\n"
          f"  2. Coloque-o nesta pasta, que abri para você:\n     {RESOURCES}")
    RESOURCES.mkdir(parents=True, exist_ok=True)
    with contextlib.suppress(OSError):
        os.startfile(RESOURCES)
    while ask("Aperte Enter quando o arquivo estiver lá (ou v para voltar): ", "") != "v":
        new = sorted({p.name for p in RESOURCES.glob("*.zim")} - before)
        good = [name for name in new if is_zim(RESOURCES / name)]
        if good:
            print(f"Encontrei {', '.join(good)}.")
            return True
        print("Ainda não encontrei nenhum ZIM novo em recursos."
              + (f" Não parecem ZIMs completos: {', '.join(new)}." if new else ""))
    return False


def choose_zim(program=False):
    """Menu of ZIMs: the most popular ones in Portuguese, the ones already downloaded, a search of the Kiwix catalog
    and a ZIM of one's own. Returns the item to download, or None. In the installer the recommended ZIM is the
    default while there is none; inside the program (/download), Enter goes back."""
    downloaded = downloaded_zims()
    portuguese = catalog(lang="por", count=-1)
    if portuguese is None:
        print("Não consegui consultar o catálogo do Kiwix (sem internet?)"
              + ("; mostro só os ZIMs já baixados." if downloaded else "."))
    by_base = {zim_base(z["file"]): z for z in portuguese or []}
    listed = []
    for name, flavour, description in POPULAR_ZIMS:
        base = f"{name}_{flavour}" if flavour else name
        if base in by_base or base in downloaded:
            listed.append({"base": base, "description": description})
    popular = {o["base"] for o in listed}
    listed += [{"base": base,
                "description": zim_label(by_base[base]) if base in by_base else f"{file}, baixado por você"}
               for base, file in downloaded.items() if base not in popular]
    options = {str(n): dict(o, zim=by_base.get(o["base"]), local=downloaded.get(o["base"]))
               for n, o in enumerate(listed, 1)}
    answers = ([f"um número de 1 a {len(options)}"] * bool(options) + ["b"] * (portuguese is not None) + ["o"]
               + ["n"] * (not program))
    if program:
        none, prompt = "", "Escolha (Enter volta): "
    else:
        none = "n"
        recommended = next((k for k, o in options.items() if o["base"] == RECOMMENDED_ZIM), none)
        default = none if downloaded else recommended
        prompt = f"Escolha [{default}]: "
    while True:
        for key, o in options.items():
            z, local = o["zim"], o["local"]
            tags = [tag for tag, on in (
                ("recomendado", o["base"] == RECOMMENDED_ZIM and not local),
                ("já baixado", local),
                ("há versão mais nova", local and z and zim_date(z["file"]) > zim_date(local))) if on]
            size = z["size"] if z else (RESOURCES / local).stat().st_size
            print(f"  {key:>2}  {o['description']} ({readable(size)})" + (f" [{', '.join(tags)}]" if tags else ""))
        if portuguese is not None:
            print("   b  Buscar outro no catálogo do Kiwix")
        print("   o  Usar um ZIM seu: um .zim que você mesmo baixou")
        if not program:
            print("   n  " + ("Nenhum novo" if downloaded else "Nenhum por enquanto: usar só os seus documentos"))
        choice = ask(prompt, none if program else default)
        settled, item = False, None
        if choice == none:
            return None
        if choice == "o":
            settled = wait_own_zim()
        elif choice == "b" and portuguese is not None:
            if z := search_zims(portuguese):
                settled, item = take_zim(z, downloaded.get(zim_base(z["file"])))
        elif choice in options:
            o = options[choice]
            settled, item = take_zim(o["zim"], o["local"], o["description"])
        else:
            print("Responda " + f"{', '.join(answers[:-1])} ou " * (len(answers) > 1) + f"{answers[-1]}.")
        if settled:
            return item


def folder_size(path):
    return sum(f.stat().st_size for f in path.rglob("*") if f.is_file()) if path.exists() else 0


def show_disk(download):
    """Draws the disk as a bar: other programs, Alexandria's essential files (programs, models, index), the user's
    files (documents and ZIMs), this download and the space left. Returns False when the download does not fit."""
    disk = shutil.disk_usage(ROOT)
    yours = (folder_size(ROOT / "biblioteca") + folder_size(RESOURCES / "pdfs")  # pdfs: before biblioteca
             + sum(p.stat().st_size for p in RESOURCES.glob("*.zim")))
    essential = folder_size(ROOT) - yours
    free_after = disk.free - download
    parts = [("█", max(disk.used - essential - yours, 0)), ("▓", essential), ("▒", yours), ("+", download),
             ("░", max(free_after, 0))]
    width = 50
    cells = [max(round(size / disk.total * width), 1) if size else 0 for _, size in parts]
    cells[0] = max(width - sum(cells[1:]), 0)  # the other programs absorb the rounding
    print(f"Disco {ROOT.anchor}  {''.join(char * n for (char, _), n in zip(parts, cells))}  {readable(disk.total)}")
    print(f"  ▓ Alexandria: {readable(essential)} (programas e modelos)   ▒ seus documentos e ZIMs: {readable(yours)}")
    print(f"  + este download: {readable(download)}   ░ livre depois: {readable(max(free_after, 0))}" if download
          else f"  ░ livre: {readable(disk.free)}")
    if free_after < 0:
        print(f"Não cabe: faltam {readable(-free_after)} no disco {ROOT.anchor}")
    elif download and free_after < 5e9:
        print("Atenção: o disco vai ficar quase cheio.")
    return free_after >= 0


def main():
    global ASSUME_YES
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # the disk bar uses block characters
    parser = argparse.ArgumentParser(description="Instala o que o Alexandria precisa.")
    parser.add_argument("--sim", action="store_true", help="aceita as opções padrão sem perguntar")
    parser.add_argument("--modelo", choices=MODELS, help="modelo de linguagem, sem perguntar")
    args = parser.parse_args()
    ASSUME_YES = args.sim
    if sys.platform != "win32":
        sys.exit("Por enquanto o Alexandria só roda no Windows.")
    if sys.version_info < (3, 11):
        sys.exit("O Alexandria precisa do Python 3.11 ou mais novo.")
    config = load_config()
    if adopt_zim_choice(config):  # before any download, so a new ZIM is not taken for an old one
        save_config(config)

    print("== Pacotes Python")
    install_packages()
    print("\n== Programas")
    for p in PROGRAMS:
        install_program(p)
    install_file(OCR, BIN / "tessdata")
    print(f"{OCR['name']}: ok")

    print("\n== Modelo de linguagem")
    gpu = detect_gpu()
    model = choose_model(gpu, config.get("modelo"), args.modelo)
    print("\n== Acervo offline (ZIM)")
    print("Um ZIM é a cópia offline de um site, como a Wikipédia. O Alexandria pesquisa nos ZIMs junto com os seus\n"
          "documentos. " + ("Os que você já tem continuam; escolha outro se quiser." if downloaded_zims() else
                            "Escolha um para começar.") + " Depois, dentro do Alexandria, /download baixa outros.")
    new_zim = choose_zim()

    print("\n== Downloads")
    pending = [m for m in (model, EMBEDDINGS, RERANKER, new_zim)
               if m and not ((RESOURCES / m["file"]).exists() and (RESOURCES / m["file"]).stat().st_size == m["size"])]
    total = sum(m["size"] for m in pending)
    fits = show_disk(total)
    if pending:
        print("Para baixar: " + ", ".join(f"{m['name']} ({readable(m['size'])})" for m in pending))
        if not fits:
            sys.exit("Nada foi baixado: libere espaço no disco ou escolha um modelo ou um ZIM menor.")
        if not confirm(f"Baixar {readable(total)} agora?"):
            sys.exit("Nada foi baixado. Rode o instalador de novo quando quiser.")
        for item in pending:
            install_file(item, RESOURCES)
    else:
        print("Modelos e ZIM: já baixados.")

    config.update(modelo=model["file"], gpu=gpu is not None)
    config.setdefault("contexto_busca", 4096)  # manual setting, see the README
    save_config(config)
    (ROOT / "biblioteca").mkdir(exist_ok=True)
    zims = list(downloaded_zims().values())
    print(f"\nPronto. Modelo: {model['name']}. Acervos offline (ZIM): {', '.join(zims) or 'nenhum'}.")
    print("Para abrir o Alexandria, dê dois cliques em Alexandria.bat (ou rode: python alexandria.py).\n"
          "Coloque seus documentos (PDF, EPUB, DOCX, TXT, Markdown, HTML) na pasta biblioteca, ou arraste-os para o\n"
          "Alexandria.bat: os novos entram na busca sozinhos quando o Alexandria abre.")
    print("Para trocar de modelo, rode o instalador de novo. Para baixar mais acervos offline, use /download dentro\n"
          "do Alexandria.")


def load_config():
    # Config keys stay in Portuguese so existing installs keep working.
    return json.loads(CONFIG_FILE.read_text(encoding="utf-8")) if CONFIG_FILE.exists() else {}


def save_config(config):
    DATA.mkdir(exist_ok=True)
    CONFIG_FILE.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    try:
        main()
    except CorruptDownload as error:
        sys.exit(f"O arquivo {error} veio corrompido ou diferente do esperado. Rode o instalador de novo.")
    except KeyboardInterrupt:
        sys.exit("\nInterrompido. Rode de novo para continuar: os downloads seguem de onde pararam.")
    except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
        sys.exit(f"\nFalha de rede: {error}. Rode de novo para continuar: os downloads seguem de onde pararam.")
