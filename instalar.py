"""Alexandria installer: installs the Python packages and downloads, verifies and organizes programs, models and
a ZIM. Uses only the standard library, so it runs before any package is installed. Safe to run again: it skips
whatever is already there. Messages are in Portuguese, like the rest of the user interface.

alexandria.py imports it for the ZIM menu, the Kiwix catalog and the downloads (/download), and for the models by
API: the providers, the API keys and the menu that chooses where each model runs (/models)."""
import argparse
import contextlib
import getpass
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import textwrap
import time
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
# API keys, as NAME=value lines. Outside git (.gitignore); a variable already set in the environment wins.
ENV_FILE = ROOT / ".env"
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

# The three models, by their key in config.json ("modelos"), with what the user reads about each one. Each runs on
# this PC (the llama-server, the default) or by API, at any provider that speaks the OpenAI API.
ROLES = {"linguagem": "modelo de linguagem", "busca": "modelo de busca (embeddings)",
         "selecao": "modelo de seleção de trechos (reranker)"}
ROLE_TASKS = {"linguagem": "escreve as respostas",
              "busca": "acha os trechos parecidos com a pergunta",
              "selecao": "lê os trechos achados e escolhe os que respondem à pergunta"}
LOCAL_NAMES = {"busca": "Qwen3-Embedding-0.6B", "selecao": "Qwen3-Reranker-0.6B"}
CUSTOM = "personalizado"  # any other server that speaks the OpenAI API: the user types its address
# Where the key of a custom server is kept, one per model, since each may be a different server.
CUSTOM_KEYS = {"linguagem": "ALEXANDRIA_LLM_KEY", "busca": "ALEXANDRIA_EMBEDDING_KEY",
               "selecao": "ALEXANDRIA_RERANK_KEY"}


def suggestion(model, note, **extra):
    """A model suggested in the menu. extra may carry what the search needs to know about it: "min_cos" and
    "min_cos_zim" (the similarity thresholds of an embedding model), "min_score" (a reranker's), "dims" (numbers of
    each vector kept; 0 keeps them all) and "query" or "passage" ({"prefix", "extra"}: how the question and the
    chunks are sent)."""
    return {"model": model, "note": note, **extra}


# Providers reached by API, the most popular first. "key" is the environment variable (or line of .env) with the
# API key; None for programs on this PC that need none. Each model list holds suggestions, the first being the
# default; the menu also lists every model the provider offers, or takes any name typed. Model names change often:
# a suggestion that left the provider is reported by the API, and the user picks another one.
PROVIDERS = {
    "openrouter": {
        "name": "OpenRouter", "url": "https://openrouter.ai/api/v1", "key": "OPENROUTER_API_KEY",
        "site": "https://openrouter.ai/keys",
        "description": "centenas de modelos de várias empresas, vários grátis; uma chave só serve para os três",
        # Tested 2026-12 with eval --full: Nemotron Super 16 of 17, Nemotron Ultra 15 of 17 (both stricter than the
        # local model on a near answer: Docker "no Mint" for a question about Ubuntu). Gemma was congested at Google
        # (a limit shared by all its free users) for the whole test.
        "linguagem": [suggestion("nvidia/nemotron-3.5-super-vl:free", "grátis"),
                      suggestion("google/gemma-4-31b-it:free", "grátis; às vezes congestionado"),
                      suggestion("nvidia/nemotron-3-ultra-550b-a55b:free", "grátis, maior e mais lento")],
        # Thresholds measured with eval --verbose (2026-12): the expected chunks scored 0.46-0.76 in the documents
        # (the exact phrases, 0.33-0.41) and 0.62-0.68 in the ZIM; questions about something else scored at most
        # 0.27 and 0.39. The reranker gave 0.10-0.17 to the expected chunks and at most 0.07 to the others.
        "busca": [suggestion("nvidia/nemotron-3.5-embed-1b:free", "grátis", min_cos=0.35, min_cos_zim=0.50),
                  suggestion("qwen/qwen3-embedding-8b", "US$ 0,01 por milhão de tokens; da família do modelo local"),
                  suggestion("openai/text-embedding-3-small", "US$ 0,02 por milhão de tokens")],
        "selecao": [suggestion("nvidia/nemotron-3.5-rerank-8b:free", "grátis", min_score=0.085),
                    suggestion("cohere/rerank-5-fast", "US$ 0,02 por milhão de tokens"),
                    suggestion("qwen/qwen3-reranker-0.6b", "o mesmo modelo que roda no PC")]},
    "nvidia": {
        "name": "NVIDIA NIM", "url": "https://integrate.api.nvidia.com/v1", "key": "NVIDIA_API_KEY",
        "site": "https://build.nvidia.com/settings/api-keys",
        "description": "modelos abertos direto da NVIDIA, grátis para testar",
        "linguagem": [suggestion("nvidia/nemotron-3.5-super-vl-120b-a12b", "o mesmo do OpenRouter grátis"),
                      suggestion("nvidia/nemotron-3.5-lightning-30b-a3b", "menor")],
        "busca": [suggestion("nvidia/nemotron-3.5-embed-1b", "o mesmo do OpenRouter grátis", min_cos=0.35,
                             min_cos_zim=0.50)]},
    "openai": {
        "name": "OpenAI", "url": "https://api.openai.com/v1", "key": "OPENAI_API_KEY",
        "site": "https://platform.openai.com/api-keys", "description": "os modelos do ChatGPT; pago por uso",
        "linguagem": [suggestion("gpt-6-luna", "o mais barato"), suggestion("gpt-5.4-mini", "barato")],
        "busca": [suggestion("text-embedding-3-small", "barato"), suggestion("text-embedding-3-large", "melhor")]},
    "gemini": {
        "name": "Google Gemini", "url": "https://generativelanguage.googleapis.com/v1beta/openai",
        "key": "GEMINI_API_KEY", "site": "https://aistudio.google.com/apikey",
        "description": "os modelos Gemini, do Google; tem cota grátis",
        "linguagem": [suggestion("gemini-flash-latest", "o Flash mais novo"),
                      suggestion("gemini-flash-lite-latest", "mais rápido e mais barato")],
        "busca": [suggestion("gemini-embedding-001", "")]},
    "anthropic": {
        "name": "Anthropic (Claude)", "url": "https://api.anthropic.com/v1", "key": "ANTHROPIC_API_KEY",
        "site": "https://console.anthropic.com/settings/keys", "description": "os modelos Claude; pago por uso",
        "linguagem": [suggestion("claude-haiku-5-5", "rápido e barato"), suggestion("claude-sonnet-5-5", "melhor")]},
    "groq": {
        "name": "Groq", "url": "https://api.groq.com/openai/v1", "key": "GROQ_API_KEY",
        "site": "https://console.groq.com/keys", "description": "modelos abertos, muito rápidos; tem cota grátis",
        "linguagem": [suggestion("openai/gpt-oss-120b", ""), suggestion("llama-3.3-70b-versatile", "")]},
    "deepseek": {
        "name": "DeepSeek", "url": "https://api.deepseek.com/v1", "key": "DEEPSEEK_API_KEY",
        "site": "https://platform.deepseek.com/api_keys", "description": "barato",
        "linguagem": [suggestion("deepseek-chat", "")]},
    "mistral": {
        "name": "Mistral", "url": "https://api.mistral.ai/v1", "key": "MISTRAL_API_KEY",
        "site": "https://console.mistral.ai/api-keys", "description": "empresa europeia; tem cota grátis",
        "linguagem": [suggestion("mistral-small-latest", "barato"), suggestion("mistral-medium-latest", "melhor")],
        "busca": [suggestion("mistral-embed", "", dims=0)]},
    "jina": {
        "name": "Jina AI", "url": "https://api.jina.ai/v1", "key": "JINA_API_KEY",
        "site": "https://jina.ai/api-dashboard",
        "description": "especialista em busca; dá uma chave de teste grátis",
        # Thresholds measured with eval --verbose (2026-12): the expected chunks scored 0.52-0.80 in the documents
        # (an exact phrase, 0.36) and 0.71-0.75 in the ZIM; questions about something else, at most 0.33 and 0.47.
        # The reranker gave the best chunk of open questions ("O que Maquiavel diz sobre os ministros?") as little as
        # 0.15, so the few unanswerable ones that score 0.10-0.16 are left for the language model to refuse.
        "busca": [suggestion("jina-embeddings-v5.1-omni-nano", "pequeno e novo", min_cos=0.42, min_cos_zim=0.60,
                             query={"extra": {"task": "retrieval.query"}},
                             passage={"extra": {"task": "retrieval.passage"}}),
                  suggestion("jina-embeddings-v3", "", query={"extra": {"task": "retrieval.query"}},
                             passage={"extra": {"task": "retrieval.passage"}})],
        "selecao": [suggestion("jina-reranker-v3", "", min_score=0.1), suggestion("jina-reranker-v2-base-multilingual", "")]},
    "cohere": {
        "name": "Cohere", "url": "https://api.cohere.com/v2", "key": "COHERE_API_KEY",
        "site": "https://dashboard.cohere.com/api-keys",
        "description": "rerankers conhecidos; tem chave de teste grátis",
        "selecao": [suggestion("rerank-v3.5", "")], "models_url": "https://api.cohere.com/v1/models?endpoint=rerank"},
    "ollama": {
        "name": "Ollama", "url": "http://localhost:11434/v1", "key": None, "site": "https://ollama.com",
        "description": "programa que roda modelos no seu PC; precisa estar aberto",
        "linguagem": [], "busca": [suggestion("qwen3-embedding:0.6b", "da família do modelo local")]},
    "lmstudio": {
        "name": "LM Studio", "url": "http://localhost:1234/v1", "key": None, "site": "https://lmstudio.ai",
        "description": "programa que roda modelos no seu PC; ligue o servidor dele",
        "linguagem": [], "busca": []},
}
# Words in model names that tell what a model does, to list only the ones that fit (providers list all together).
ROLE_WORDS = {"busca": re.compile(r"embed", re.I), "selecao": re.compile(r"rerank", re.I)}
NOT_CHAT = re.compile(r"embed|rerank|whisper|tts|dall-e|image|moderation|audio|realtime|transcribe|speech|guard",
                      re.I)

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


def say(text):
    """Prints a line wrapped between words, the continuation under the text that follows the option's number."""
    width = shutil.get_terminal_size().columns - 1
    indent = re.match(r"\s*(\S{1,2}\s{1,2})?", text).end() if text.startswith(" ") else 0
    print(textwrap.fill(text, max(width, 40), subsequent_indent=" " * indent, break_on_hyphens=False,
                        break_long_words=False))


def section(title):
    """The title of a step, with a line across the screen."""
    width = min(shutil.get_terminal_size().columns, 100)
    print(f"\n── {title} {'─' * max(width - len(title) - 5, 3)}")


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
    # Interrupted after the last byte: asking for more would be refused (error 416), so it only checks and renames.
    complete = done == item["size"]
    with contextlib.nullcontext() if complete else open_url(item["url"], done) as resp:
        if done and not complete and resp.status != 206:  # the server did not resume: start over
            done, digest = 0, hashlib.sha256()
        with open(partial, "ab" if done else "wb") as f:
            last, start, t0 = -1, done, time.time()
            while not complete and (block := resp.read(1 << 20)):
                f.write(block)
                digest.update(block)
                done += len(block)
                pct = done * 100 // item["size"]
                if pct != last:
                    speed = (done - start) / max(time.time() - t0, 0.1)
                    left = (item["size"] - done) / speed
                    left = f"{left / 60:.0f} min" if left >= 60 else f"{left:.0f} s"
                    text = (f"  {'█' * (pct // 5)}{'░' * (20 - pct // 5)} {pct:>3}% de {readable(item['size'])} · "
                            f"{readable(speed)}/s · falta {left}")
                    print(f"\r{text:<78}", end="", flush=True)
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
            say(f"  {key:>2}  {m['name']} ({readable(m['size'])}): {description}"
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


def load_env():
    """Reads the API keys of .env into the environment, without replacing a variable that is already set."""
    if not ENV_FILE.exists():
        return
    for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        name, sep, value = line.strip().partition("=")
        if sep and name and not name.startswith("#"):
            os.environ.setdefault(name.strip(), value.strip().strip("\"'"))


def save_key(name, value):
    """Saves an API key in .env, replacing an older one, and in the environment of this run."""
    lines = ENV_FILE.read_text(encoding="utf-8").splitlines() if ENV_FILE.exists() else []
    lines = [line for line in lines if line.partition("=")[0].strip() != name] + [f"{name}={value}"]
    ENV_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    with contextlib.suppress(OSError):
        ENV_FILE.chmod(0o600)
    os.environ[name] = value


def role_setup(config, role):
    """How one of the three models runs, from config.json's "modelos": {"local": True} for the llama-server on this
    PC (the default), or the provider's name, address, model and the variable with its key ("key", None when it
    needs none). What config.json sets for the role ("limiar", "limiar_zim", "dimensoes") comes along, over what
    the suggestion of that model says."""
    choice = (config.get("modelos") or {}).get(role) or {}
    provider = choice.get("provedor", "local")
    setup = {"role": role, "provider": provider, "local": provider == "local"}
    if not setup["local"]:
        known = PROVIDERS.get(provider, {})
        url = (choice.get("url") or known.get("url") or "").rstrip("/")
        model = choice.get("modelo") or ""
        setup.update(url=url, model=model, key=choice.get("chave", known.get("key")), site=known.get("site"),
                     name=known.get("name") or urllib.parse.urlsplit(url).netloc or url or provider,
                     models_url=known.get("models_url"))
        # The paid version of a free model (the same name without ":free") is the same model, with the same
        # thresholds.
        same = model.removesuffix(":free")
        setup.update({k: v for k, v in next((m for m in known.get(role, [])
                                             if m["model"].removesuffix(":free") == same), {}).items()
                      if k not in ("model", "note")})
        setup["label"] = f"{setup['name']}: {model}"
    own = {"limiar": "min_score" if role == "selecao" else "min_cos", "limiar_zim": "min_cos_zim", "dimensoes": "dims"}
    setup.update({ours: choice[theirs] for theirs, ours in own.items() if theirs in choice})
    return setup


def api_key(setup):
    """The API key of a model by API, from the environment or .env; None when it needs none or it is missing."""
    return os.environ.get(setup["key"]) if setup.get("key") else None


def api_headers(setup, key=None):
    """Headers of a request to a provider: the key as a bearer token (Anthropic also wants it in its own header)."""
    key = key or api_key(setup)
    headers = {"User-Agent": "Alexandria", "X-Title": "Alexandria"}
    if key:
        headers["Authorization"] = f"Bearer {key}"
        if setup.get("provider") == "anthropic":
            headers.update({"x-api-key": key, "anthropic-version": "2023-06-01"})
    return headers


def api_get(setup, url, key=None, timeout=30):
    with urllib.request.urlopen(urllib.request.Request(url, headers=api_headers(setup, key)), timeout=timeout) as r:
        return json.load(r)


def provider_models(setup, role):
    """The provider's models that can do the role, for the menu, as [(name, note)]: on OpenRouter the free ones
    first, marked. Providers list all their models together, so the names tell which ones fit. Raises OSError
    (urllib's errors) or ValueError when the list can't be read."""
    if setup["provider"] == "openrouter":
        path = {"linguagem": "models", "busca": "embeddings/models", "selecao": "models?output_modalities=rerank"}
        items = api_get(setup, f"{setup['url']}/{path[role]}")["data"]

        def fits(m):
            outputs = (m.get("architecture") or {}).get("output_modalities") or []
            if role == "linguagem":
                return "text" in outputs and not NOT_CHAT.search(m["id"])
            return role == "busca" or "rerank" in outputs or ROLE_WORDS[role].search(m["id"])

        def free(m):
            prices = [v for k, v in (m.get("pricing") or {}).items() if k in ("prompt", "completion", "request")]
            return bool(prices) and all(float(v or 0) == 0 for v in prices)
        models = [(m["id"], "grátis" if free(m) else "") for m in items if fits(m)]
        return sorted(models, key=lambda m: not m[1])
    data = api_get(setup, setup.get("models_url") or f"{setup['url']}/models")
    names = [m.get("id") or m.get("name") or "" for m in data.get("data") or data.get("models") or []]
    names = [n.removeprefix("models/") for n in names if n]  # Gemini names its models "models/gemini-..."
    if role == "linguagem":
        return [(n, "") for n in names if not NOT_CHAT.search(n)]
    if setup["provider"] == "cohere":
        return [(n, "") for n in names]
    fit = [(n, "") for n in names if ROLE_WORDS[role].search(n)]
    return fit or [(n, "") for n in names]  # a server of one model may not say what it does


def check_key(setup, key):
    """Checks a key with the provider, when it can be checked for free. Returns what is wrong with it, or ''."""
    url = (f"{setup['url']}/key" if setup["provider"] == "openrouter"
           else setup.get("models_url") or f"{setup['url']}/models")
    try:
        api_get(setup, url, key)
    except urllib.error.HTTPError as error:
        if error.code in (401, 403):
            return f"{setup['name']} recusou essa chave. Confira se copiou a chave inteira."
    except (OSError, ValueError):
        print(f"Não consegui conferir a chave agora ({setup['url']} não respondeu); vou guardá-la assim mesmo.")
    return ""


def model_problem(setup):
    """Asks a model by API for something tiny, to know before using it whether it answers. Returns what is wrong, or
    ''."""
    path, payload = {
        "linguagem": ("chat/completions", {"messages": [{"role": "user", "content": "Oi"}], "max_tokens": 50}),
        "busca": ("embeddings", {"input": ["Oi"]}),
        "selecao": ("rerank", {"query": "Oi", "documents": ["Oi"], "top_n": 1})}[setup["role"]]
    request = urllib.request.Request(f"{setup['url']}/{path}", json.dumps({"model": setup["model"], **payload}).encode(),
                                     {"Content-Type": "application/json", **api_headers(setup)})
    try:
        with urllib.request.urlopen(request, timeout=60) as resp:
            error = json.load(resp).get("error")
        return "respondeu com um erro" if error else ""
    except urllib.error.HTTPError as error:
        return "congestionado ou no limite de uso" if error.code == 429 else f"erro {error.code}"
    except (OSError, ValueError, AttributeError) as error:
        return f"sem resposta: {getattr(error, 'reason', error)}"


def check_models(models):
    """After the choice: tells which models by API are not answering now and what Alexandria does without them."""
    without = {"linguagem": "sem ele não há respostas", "busca": "até ele voltar, a busca vai só pelas palavras",
               "selecao": "até ele voltar, valem os primeiros trechos da busca"}
    setups = [setup for role in ROLES if not (setup := role_setup({"modelos": models}, role))["local"]]
    if setups:
        print("Testando os modelos por API…", flush=True)
    for setup in setups:
        problem = model_problem(setup)
        say(f"  {'!' if problem else '✓'} {ROLES[setup['role']]}: {setup['model']}"
              + (f" não está funcionando agora ({problem}); {without[setup['role']]}. Espere ou escolha outro com "
                 "/models." if problem else ""))


def ask_key(setup):
    """Makes sure a model by API has its key: the one already saved (in .env or the environment), or a new one,
    checked with the provider and saved in .env. Returns False when there is none."""
    var = setup.get("key")
    if not var:
        return True
    if os.environ.get(var) and (not interactive() or confirm(f"Usar a chave de {setup['name']} que já está salva?")):
        return True
    if not interactive():
        print(f"Falta a chave de {setup['name']}: coloque {var}=sua-chave no arquivo .env, ao lado do "
              "Alexandria.bat, ou rode o instalador num terminal.")
        return False
    if setup.get("site"):
        print(f"Crie uma chave de {setup['name']} em: {setup['site']}")
    while True:
        key = getpass.getpass("Cole a chave aqui (ela não aparece na tela; Enter volta): ").strip()
        if not key:
            return False
        if problem := check_key(setup, key):
            print(problem)
            continue
        save_key(var, key)
        print("Chave guardada no arquivo .env, ao lado do Alexandria.bat: fica só neste PC.")
        return True


def browse_models(setup, role):
    """Every model the provider offers for the role, 30 at a time, filtered by part of the name. Returns the one
    chosen, or None."""
    try:
        models = provider_models(setup, role)
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"Não consegui listar os modelos de {setup['name']} ({error}).")
        return None
    if not models:
        print(f"{setup['name']} não listou nenhum modelo para isso. Digite o nome, se souber.")
        return None
    shown = models
    while True:
        results = {str(n): m for n, m in enumerate(shown[:30], 1)}
        for key, (name, note) in results.items():
            say(f"  {key:>2}  {name}" + (f" ({note})" if note else ""))
        if len(shown) > 30:
            print(f"      … e mais {len(shown) - 30}")
        choice = ask("Escolha um número, ou digite parte do nome para filtrar (Enter volta): ", "")
        if not choice:
            return None
        if choice in results:
            return results[choice][0]
        found = [m for m in models if plain(choice) in plain(m[0])]
        if found:
            shown = found
        else:
            print("Nenhum modelo com esse nome.")


def choose_api_model(setup, role, current=None):
    """Menu of the models of a provider for the role: the suggestions, the whole list of the provider and any name
    typed. Returns the model, or None to go back."""
    options = {str(n): m for n, m in enumerate(PROVIDERS.get(setup["provider"], {}).get(role, []), 1)}
    keep = current and all(m["model"] != current for m in options.values())
    default = "m" if keep else next((k for k, m in options.items() if m["model"] == current), "1" if options else "l")
    while True:
        for key, m in options.items():
            say(f"  {key:>2}  {m['model']}" + (f" ({m['note']})" if m["note"] else "")
                  + " [em uso]" * (m["model"] == current))
        if keep:
            print(f"   m  Manter {current} [em uso]")
        free_first = " (grátis primeiro)" * (setup["provider"] == "openrouter")
        print(f"   l  Ver todos os modelos de {setup['name']}{free_first}")
        print("   d  Digitar o nome de outro modelo")
        choice = ask(f"Escolha [{default}] (v volta): ", default)
        if choice in options:
            return options[choice]["model"]
        if choice == "m" and keep:
            return current
        if choice == "l":
            if model := browse_models(setup, role):
                return model
        elif choice == "d":
            if model := ask("Nome do modelo, como o serviço escreve (Enter volta): ", ""):
                return model
        elif choice == "v":
            return None
        else:
            print("Responda um número da lista, l, d ou v.")


def custom_setup(role, current):
    """A server of one's own that speaks the OpenAI API (vLLM, llama.cpp, LocalAI, another service...): the address,
    the key (if it asks for one) and the model. Returns the role's config, or None to go back."""
    before = current if current["provider"] == CUSTOM else {}
    print("Endereço da API, terminando em /v1 na maioria dos servidores (por exemplo http://localhost:8000/v1).")
    url = ask(f"Endereço [{before['url']}]: " if before else "Endereço (Enter volta): ", before.get("url", ""))
    if not url:
        return None
    if not re.match(r"https?://", url):
        url = "http://" + url
    var = CUSTOM_KEYS[role]
    if os.environ.get(var) and confirm("Usar a chave que já está salva para este modelo?"):
        key = os.environ[var]
    else:
        key = getpass.getpass("Chave da API (não aparece na tela; Enter se o servidor não pede): ").strip()
        if key:
            save_key(var, key)
    setup = role_setup({"modelos": {role: {"provedor": CUSTOM, "url": url, "chave": var if key else None}}}, role)
    model = choose_api_model(setup, role, before.get("model"))
    if not model:
        return None
    return {"provedor": CUSTOM, "url": url.rstrip("/"), "modelo": model, **({"chave": var} if key else {})}


def provider_line(provider, role):
    if provider == "local":
        return "No seu PC: grátis e sem internet " + (
            "(escolha o tamanho a seguir)" if role == "linguagem" else f"({LOCAL_NAMES[role]})")
    info = PROVIDERS[provider]
    return f"{info['name']}: {info['description']}"


def choose_role(role, config, gpu, requested):
    """Where one model runs: this PC, a provider or a server of one's own. Returns the role's config and, for the
    language model on this PC, the model to download (else None)."""
    current = role_setup(config, role)
    print(f"\n{ROLES[role][0].upper()}{ROLES[role][1:]}: {ROLE_TASKS[role]}.")
    providers = ["local"] + [p for p, info in PROVIDERS.items() if role in info]
    options = {str(n): p for n, p in enumerate(providers, 1)}
    default = next((k for k, p in options.items() if p == current["provider"]), "o" if current["provider"] == CUSTOM
                   else "1")
    while True:
        for key, p in options.items():
            say(f"  {key:>2}  {provider_line(p, role)}" + " [em uso]" * (p == current["provider"]))
        say("   o  Outro servidor compatível com a API da OpenAI: você digita o endereço, a chave e o modelo"
              + " [em uso]" * (current["provider"] == CUSTOM))
        choice = ask(f"Escolha [{default}]: ", default)
        picked = None
        if choice == "o":
            picked = custom_setup(role, current)
        elif options.get(choice) == "local":
            if role == "linguagem":
                return {"provedor": "local"}, choose_model(gpu, config.get("modelo"), requested)
            return {"provedor": "local"}, None
        elif choice in options:
            setup = role_setup({"modelos": {role: {"provedor": options[choice]}}}, role)
            if ask_key(setup):
                same = current["provider"] == options[choice]
                if model := choose_api_model(setup, role, current.get("model") if same else None):
                    picked = {"provedor": options[choice], "modelo": model}
        else:
            print(f"Responda um número de 1 a {len(options)}, ou o.")
        if picked:
            return picked, None


def models_summary(config):
    """'modelo de linguagem: OpenRouter: google/...' for each model, one per line."""
    lines = []
    for role, name in ROLES.items():
        setup = role_setup(config, role)
        where = "no seu PC" if setup["local"] else setup["label"]
        if setup["local"] and role == "linguagem":
            where += f" ({Path(config.get('modelo', MODELS['4b']['file'])).stem})"
        elif setup["local"]:
            where += f" ({LOCAL_NAMES[role]})"
        lines.append(f"  {name}: {where}")
    return "\n".join(lines)


def current_local_model(config, gpu, requested):
    """The local language model in use, to check its file; asks when it is unknown."""
    known = {m["file"]: m for m in (*MODELS.values(), *own_models())}
    return known.get(config.get("modelo")) or choose_model(gpu, config.get("modelo"), requested)


def choose_models(config, gpu, requested=None):
    """Where the three models run: all on this PC (the default), all at OpenRouter with one key, or each one
    somewhere. Returns config's new "modelos" and the language model to download for this PC (None when it runs by
    API)."""
    models = dict(config.get("modelos") or {})
    if requested:  # --modelo: the language model on this PC, without asking
        models["linguagem"] = {"provedor": "local"}
        return models, MODELS[requested]
    by_api = [role for role in ROLES if not role_setup(config, role)["local"]]
    if config.get("modelo") or by_api:
        print(f"Agora:\n{models_summary(config)}")
    print("O Alexandria usa três modelos de IA:")
    for role, name in ROLES.items():
        say(f"  - o {name}, que {ROLE_TASKS[role]}")
    print("Cada um pode rodar no seu PC, grátis e sem internet, ou por API, num serviço na internet: não precisa de\n"
          "placa de vídeo e costuma ser mais rápido, mas precisa de internet e de uma chave do serviço, e os modelos\n"
          "pagos cobram pelo uso. Por API, a pergunta e os trechos dos seus documentos usados na resposta vão para o\n"
          "serviço escolhido.")
    options = {"1": "Tudo no seu PC" + " [recomendado]" * bool(gpu),
               "2": "Tudo pelo OpenRouter, com uma chave só: tem modelos grátis para os três"
                    + " [recomendado sem placa de vídeo]" * (not gpu),
               "3": "Escolher onde roda cada um: no seu PC, OpenRouter, OpenAI, Gemini, Claude, Groq, Ollama, outro "
                    "servidor..."}
    if by_api:
        options["m"] = "Manter como está"
    # Without a GPU the API is the comfortable choice; with nobody to type a key (--sim), this PC.
    default = "m" if by_api else "1" if gpu or not interactive() else "2"
    before = {role: role_setup(config, role) for role in ROLES}
    while True:
        for key, text in options.items():
            say(f"  {key:>2}  {text}")
        choice = ask(f"Escolha [{default}]: ", default)
        model = None
        if choice == "m" and by_api:
            if role_setup(config, "linguagem")["local"]:
                model = current_local_model(config, gpu, requested)
            return models, model
        if choice == "1":
            models = {}
            model = choose_model(gpu, config.get("modelo"), requested)
            break
        if choice == "2":
            setup = role_setup({"modelos": {"linguagem": {"provedor": "openrouter"}}}, "linguagem")
            if not ask_key(setup):
                continue
            free = {role: PROVIDERS["openrouter"][role][0]["model"] for role in ROLES}
            print("Sugestões grátis:\n" + "\n".join(f"  {ROLES[r]}: {m}" for r, m in free.items()))
            if confirm("Usar essas?"):
                models = {role: {"provedor": "openrouter", "modelo": m} for role, m in free.items()}
                break
            picked = {}
            for role in ROLES:
                print(f"\n{ROLES[role][0].upper()}{ROLES[role][1:]}: {ROLE_TASKS[role]}.")
                same = before[role]["provider"] == "openrouter"
                picked[role] = choose_api_model(setup, role, before[role].get("model") if same else None)
            if all(picked.values()):
                models = {role: {"provedor": "openrouter", "modelo": m} for role, m in picked.items()}
                break
            continue
        if choice == "3":
            models = {}
            for role in ROLES:
                models[role], local = choose_role(role, config, gpu, requested)
                model = model or local
            break
        print("Responda 1, 2, 3 ou m." if by_api else "Responda 1, 2 ou 3.")
    check_models(models)
    after = role_setup({"modelos": models}, "busca")
    if (after["local"], after.get("model")) != (before["busca"]["local"], before["busca"].get("model")) \
            and (DATA / "indice.sqlite").exists():
        print("Você trocou o modelo de busca: na próxima vez que abrir, o Alexandria prepara a biblioteca de novo\n"
              "para ele (lê os trechos do índice, sem abrir os documentos de novo). Por API, isso usa a cota ou os\n"
              "créditos do serviço: cerca de meio milhão de tokens a cada mil páginas.")
    return models, model


def local_downloads(models, model):
    """The model files that run on this PC with this choice: the language model, the embedding and the reranking
    ones."""
    config = {"modelos": models}
    return [m for m in (model, EMBEDDINGS if role_setup(config, "busca")["local"] else None,
                        RERANKER if role_setup(config, "selecao")["local"] else None) if m]


def change_models():
    """/models and the models command of alexandria.py: the installer's model menu, the download of the models
    that will run on this PC and the new config. Returns True when the choice changed."""
    config = load_config()
    gpu = detect_gpu()
    models, model = choose_models(config, gpu)
    missing = [m for m in local_downloads(models, model)
               if not ((RESOURCES / m["file"]).exists() and (RESOURCES / m["file"]).stat().st_size == m["size"])]
    if missing:
        total = sum(m["size"] for m in missing)
        print("Para baixar: " + ", ".join(f"{m['name']} ({readable(m['size'])})" for m in missing))
        if not show_disk(total):
            print("Libere espaço no disco ou escolha um modelo menor.")
            return False
        if not confirm(f"Baixar {readable(total)} agora?"):
            return False
        for item in missing:
            install_file(item, RESOURCES)
    changed = models != (config.get("modelos") or {}) or bool(model and model["file"] != config.get("modelo"))
    if model:
        config["modelo"] = model["file"]
    config["modelos"] = models
    save_config(config)
    return changed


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
            say(f"  {key:>2}  {zim_label(z)} ({readable(z['size'])})")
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
            say(f"  {key:>2}  {o['description']} ({readable(size)})" + (f" [{', '.join(tags)}]" if tags else ""))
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

    print("Instalador do Alexandria")
    section("1 de 5 · Pacotes Python")
    install_packages()
    section("2 de 5 · Programas")
    for p in PROGRAMS:
        install_program(p)
    install_file(OCR, BIN / "tessdata")
    print(f"{OCR['name']}: ok")

    section("3 de 5 · Modelos de IA")
    gpu = detect_gpu()
    models, model = choose_models(config, gpu, args.modelo)
    section("4 de 5 · Acervo offline (ZIM)")
    print("Um ZIM é a cópia offline de um site, como a Wikipédia. O Alexandria pesquisa nos ZIMs junto com os seus\n"
          "documentos. " + ("Os que você já tem continuam; escolha outro se quiser." if downloaded_zims() else
                            "Escolha um para começar.") + " Depois, dentro do Alexandria, /download baixa outros.")
    new_zim = choose_zim()

    section("5 de 5 · Downloads")
    pending = [m for m in (*local_downloads(models, model), new_zim)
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

    if model:
        config["modelo"] = model["file"]
    config.update(modelos=models, gpu=gpu is not None)
    config.setdefault("contexto_busca", 4096)  # manual setting, see the README
    save_config(config)
    (ROOT / "biblioteca").mkdir(exist_ok=True)
    zims = list(downloaded_zims().values())
    section("Pronto")
    print(f"Modelos:\n{models_summary(config)}\nAcervos offline (ZIM): {', '.join(zims) or 'nenhum'}.")
    print("Para abrir o Alexandria, dê dois cliques em Alexandria.bat (ou rode: python alexandria.py).\n"
          "Coloque seus documentos (PDF, EPUB, DOCX, TXT, Markdown, HTML) na pasta biblioteca, ou arraste-os para o\n"
          "Alexandria.bat: os novos entram na busca sozinhos quando o Alexandria abre.")
    print("Para trocar de modelo, use /models dentro do Alexandria (ou rode o instalador de novo). Para baixar mais\n"
          "acervos offline, use /download.")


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
