"""Quick end-to-end test of Alexandria, for developers: python testes.py

Runs the real program in a temporary folder, with a small made-up library, against a pretend provider of models on
this PC: no internet, no key, no AI model and nothing of the user's library is touched. It checks that the program
works; how good the answers are is measured by "python alexandria.py eval"."""
import hashlib
import http.server
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STATE = {"search_down": False}  # what the pretend provider does; the tests change it
PAGE = ("<html><head><title>O farol de Zorbonia</title></head><body><main><h1>O farol de Zorbonia</h1><p>"
        + "O farol de Zorbonia foi aceso pela primeira vez por Teodora Lume, que cuidou da lanterna por trinta anos. "
        * 5 + "</p></main></body></html>")
CAPITAL = "A capital do reino de Zorbonia é a cidade de Velthar, fundada por mercadores de sal."


def words(text):
    return [w for w in re.findall(r"\w+", text.lower()) if len(w) > 3]


def vector(text):
    """Texts with words in common get similar vectors."""
    v = [0.01] * 64
    for w in words(text):
        v[int(hashlib.md5(w.encode()).hexdigest(), 16) % 64] += 1
    return v


def reply(messages):
    """The pretend language model: completes a follow-up, or answers with the first passage it was given."""
    user = messages[-1]["content"]
    if "<conversa>" in user:
        return "Quem fundou a cidade de Velthar, capital de Zorbonia?"
    return re.search(r"Fonte:[^\n]*\n(.*?)\n</trecho>", user, re.S)[1][:300] + " [T1]"


class Provider(http.server.BaseHTTPRequestHandler):
    def send(self, code, kind, body):
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self.send(200, "text/html; charset=utf-8", PAGE.encode())

    def do_POST(self):
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path.endswith("/chat/completions"):
            text = reply(data["messages"])
            events = [{"choices": [{"delta": {"content": text[i:i + 20]}}]} for i in range(0, len(text), 20)]
            lines = [json.dumps(e) for e in events] + ["[DONE]"]
            self.send(200, "text/event-stream", "".join(f"data: {line}\n\n" for line in lines).encode())
            return
        if STATE["search_down"]:
            self.send(400, "application/json", b'{"error": {"message": "DEGRADED function cannot be invoked"}}')
            return
        if self.path.endswith("/embeddings"):
            result = {"data": [{"index": i, "embedding": vector(t)} for i, t in enumerate(data["input"])]}
        else:
            query = set(words(data["query"]))
            result = {"results": [{"index": i, "relevance_score": len(query & set(words(d))) / max(len(query), 1)}
                                  for i, d in enumerate(data["documents"])]}
        self.send(200, "application/json", json.dumps(result).encode())

    def log_message(self, *args):
        pass


def main():
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Provider)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}"
    failures = 0

    def check(name, output, *expected, absent=()):
        nonlocal failures
        flat = " ".join(output.split())  # the lines wrap at the width of the terminal
        problems = ([f"falta {text!r}" for text in expected if text not in flat]
                    + [f"não devia aparecer {text!r}" for text in (*absent, "Traceback") if text in flat])
        print(f"{'FALHOU' if problems else 'ok'}  {name}" + "".join(f"\n        {p}" for p in problems))
        if problems:
            failures += 1
            print("        | " + output.replace("\n", "\n        | "))

    with tempfile.TemporaryDirectory() as folder:
        base = Path(folder)
        for name in ("alexandria.py", "instalar.py"):
            shutil.copy(ROOT / name, base)
        for name in ("biblioteca", "dados"):
            (base / name).mkdir()
        role = {"provedor": "personalizado", "url": f"{url}/v1", "modelo": "teste", "limiar": 0.2}
        (base / "dados" / "config.json").write_text(
            json.dumps({"modelos": {"linguagem": role, "busca": role, "selecao": role}}), encoding="utf-8")
        (base / "biblioteca" / "zorbonia.txt").write_text(CAPITAL, encoding="utf-8")

        def run(*args, lines=()):
            env = {**os.environ, "COLUMNS": "100", "PYTHONIOENCODING": "utf-8"}
            done = subprocess.run([sys.executable, "alexandria.py", *args], cwd=base, env=env, timeout=120,
                                  input="".join(f"{line}\n" for line in lines), stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, encoding="utf-8")
            return done.stdout

        check("versão", run("--version"), "Alexandria")
        check("pergunta única", run("ask", "Qual é a capital de Zorbonia?"), "ainda fora da busca")
        check("importar", run("import"), "1 documento na biblioteca")
        check("resposta com fonte", run("ask", "Qual é a capital de Zorbonia?"), "Velthar", "Fontes", "zorbonia.txt")
        check("não achei", run("ask", "Receita: bolo, cenoura, chocolate?"), "Não achei", absent=["Velthar"])
        check("conversa", run(lines=["/chat", "Qual é a capital de Zorbonia?", "e quem fundou?", "/chat off", "/exit"]),
              "Conversa ligada", "Entendi: Quem fundou a cidade de Velthar", "mercadores de sal", "Você saiu da conversa",
              "Até mais.")
        check("fora da conversa, cada pergunta vale sozinha",
              run(lines=["Qual é a capital de Zorbonia?", "e quem fundou Velthar?"]), "mercadores", absent=["Entendi:"])
        check("página salva entra na hora", run(lines=[f"/save {url}/farol", "Quem acendeu o farol de Zorbonia?"]),
              "Página salva", "Já está na busca", "Teodora Lume")
        check("comandos", run(lines=["/help", "/sorce 1", "/library", "/import"]), "/chat", "Você quis dizer /source?",
              "zorbonia.txt", "Nada novo")
        STATE["search_down"] = True
        (base / "biblioteca" / "ponte.txt").write_text("A ponte de Quindim liga as duas margens do rio Aurélio.",
                                                       encoding="utf-8")
        check("modelos de busca fora do ar", run(lines=["Onde fica a ponte de Quindim?"]), "está fora do ar",
              "entram só na busca por palavras", "rio Aurélio")
        STATE["search_down"] = False
        check("modelos de busca de volta", run(lines=["Onde fica a ponte de Quindim?"]), "a busca voltou a ser completa",
              "rio Aurélio", absent=["fora do ar"])
    server.shutdown()
    print(f"\n{failures} falha{'s' * (failures != 1)}." if failures else "\nTudo certo.")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
