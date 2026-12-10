#!/usr/bin/env python3
"""painel/painel.py — servidor do painel da apresentação (roda no gw, TCP 8080).

Só biblioteca padrão do Python (nada de pip). Cada tela é um módulo em telas/
(Python: estado e ações) com um script em static/telas/ (a página da tela).

Rotas:
  GET  /                          página (static/index.html)
  GET  /static/<arquivo>          CSS, JS e o script de cada tela
  GET  /api/telas                 lista das telas: título, arquivos de configuração e ações
  GET  /api/<tela>/estado         dados da tela (JSON)
  GET  /api/<tela>/arquivo/<n>    conteúdo do n-ésimo arquivo de configuração, lido da VM
  POST /api/<tela>/<ação>         roda a ação; a resposta chega aos poucos, um JSON por linha
  GET  /arquivos/<nome>           download (capturas .pcapng)

Uso: python3 painel.py [--porta 8080]
"""

import argparse
import importlib
import json
import mimetypes
import os
import pkgutil
import re
import sys
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)

import nucleo  # noqa: E402
import telas  # noqa: E402

ESTATICOS = os.path.join(AQUI, "static")


def carregar_telas():
    """Importa cada módulo de telas/. Um módulo com erro não derruba o painel."""
    encontradas = {}
    for mod in pkgutil.iter_modules(telas.__path__):
        try:
            m = importlib.import_module(f"telas.{mod.name}")
        except Exception:
            print(f"ERRO ao carregar a tela {mod.name}:\n{traceback.format_exc()}", file=sys.stderr)
            continue
        encontradas[mod.name] = m
    return dict(sorted(encontradas.items(), key=lambda kv: getattr(kv[1], "ORDEM", 99)))


TELAS = carregar_telas()


def descrever(nome, m):
    return {
        "id": nome,
        "titulo": getattr(m, "TITULO", nome),
        "vm": getattr(m, "VM", ""),
        "arquivos": [{"vm": vm, "caminho": caminho, "repo": repo}
                     for vm, caminho, repo in getattr(m, "ARQUIVOS", [])],
        "acoes": {aid: {"titulo": a.titulo, "descricao": a.descricao, "params": list(a.params)}
                  for aid, a in getattr(m, "ACOES", {}).items()},
    }


class Pedido(BaseHTTPRequestHandler):
    server_version = "CardealPainel/1.0"

    def log_message(self, formato, *args):        # log curto no journal
        sys.stderr.write("%s %s\n" % (self.address_string(), formato % args))

    # ------------------------------------------------------------ respostas

    def _cabecalhos(self, codigo, tipo, tamanho=None, extra=None):
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Cache-Control", "no-store")
        if tamanho is not None:
            self.send_header("Content-Length", str(tamanho))
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()

    def _json(self, dados, codigo=200):
        corpo = json.dumps(dados, ensure_ascii=False).encode("utf-8")
        self._cabecalhos(codigo, "application/json; charset=utf-8", len(corpo))
        self.wfile.write(corpo)

    def _erro(self, codigo, mensagem):
        self._json({"erro": mensagem}, codigo)

    def _arquivo(self, caminho, download=False):
        if not os.path.isfile(caminho):
            return self._erro(404, "não encontrado")
        tipo = mimetypes.guess_type(caminho)[0] or "application/octet-stream"
        if tipo.startswith("text/") or tipo in ("application/javascript",):
            tipo += "; charset=utf-8"
        extra = {"Content-Disposition": f'attachment; filename="{os.path.basename(caminho)}"'} if download else None
        with open(caminho, "rb") as f:
            corpo = f.read()
        self._cabecalhos(200, tipo, len(corpo), extra)
        self.wfile.write(corpo)

    # ------------------------------------------------------------ rotas

    def do_GET(self):
        caminho = urlparse(self.path).path
        try:
            if caminho in ("/", "/index.html"):
                return self._arquivo(os.path.join(ESTATICOS, "index.html"))
            if caminho.startswith("/static/"):
                rel = caminho[len("/static/"):]
                if not re.fullmatch(r"[A-Za-z0-9_-]+(/[A-Za-z0-9_-]+)*\.(html|css|js|png|svg)", rel):
                    return self._erro(404, "não encontrado")
                return self._arquivo(os.path.join(ESTATICOS, rel))
            if caminho == "/api/telas":
                return self._json([descrever(n, m) for n, m in TELAS.items()])
            if caminho.startswith("/arquivos/"):
                nome = caminho[len("/arquivos/"):]
                if not re.fullmatch(r"[A-Za-z0-9._-]{1,60}", nome):
                    return self._erro(404, "não encontrado")
                return self._arquivo(os.path.join(nucleo.ARQUIVOS, nome), download=True)
            m = re.fullmatch(r"/api/([a-z0-9_]+)/estado", caminho)
            if m and m.group(1) in TELAS:
                tela = TELAS[m.group(1)]
                return self._json(tela.estado() if hasattr(tela, "estado") else {})
            m = re.fullmatch(r"/api/([a-z0-9_]+)/arquivo/(\d+)", caminho)
            if m and m.group(1) in TELAS:
                lista = getattr(TELAS[m.group(1)], "ARQUIVOS", [])
                i = int(m.group(2))
                if i >= len(lista):
                    return self._erro(404, "arquivo não listado")
                vm, no_vm, repo = lista[i]
                codigo, saida = nucleo.rodar(vm, f"cat {nucleo.q(no_vm)}")
                return self._json({"vm": vm, "caminho": no_vm, "repo": repo,
                                   "ok": codigo == 0, "conteudo": saida})
            return self._erro(404, "não encontrado")
        except nucleo.ErroPainel as e:
            return self._erro(503, str(e))
        except Exception:
            traceback.print_exc()
            return self._erro(500, "erro interno (ver journalctl -u cardeal-painel no gw)")

    def do_POST(self):
        caminho = urlparse(self.path).path
        m = re.fullmatch(r"/api/([a-z0-9_]+)/([a-z0-9_]+)", caminho)
        acoes = getattr(TELAS.get(m.group(1)), "ACOES", {}) if m else {}
        if not m or m.group(2) not in acoes:
            return self._erro(404, "ação não encontrada")
        try:
            tamanho = int(self.headers.get("Content-Length") or 0)
            recebidos = json.loads(self.rfile.read(tamanho) or b"{}") if tamanho else {}
            if not isinstance(recebidos, dict):
                raise ValueError
        except ValueError:
            return self._erro(400, "parâmetros inválidos")
        # Resposta aos poucos: um evento JSON por linha, e a conexão fecha no fim.
        self.close_connection = True
        self._cabecalhos(200, "application/x-ndjson; charset=utf-8")

        def enviar(evento):
            self.wfile.write((json.dumps(evento, ensure_ascii=False) + "\n").encode("utf-8"))
            self.wfile.flush()

        try:
            nucleo.executar(acoes[m.group(2)], recebidos, enviar)
        except (BrokenPipeError, ConnectionResetError):
            pass                                        # a página foi fechada no meio
        except Exception:
            traceback.print_exc()
            try:
                enviar({"tipo": "aviso", "texto": "erro interno (ver journalctl -u cardeal-painel no gw)"})
                enviar({"tipo": "fim", "ok": False, "codigo": 1})
            except OSError:
                pass


def main():
    ap = argparse.ArgumentParser(description="Painel da apresentação da Cardeal")
    ap.add_argument("--porta", type=int, default=8080)
    args = ap.parse_args()
    servidor = ThreadingHTTPServer(("0.0.0.0", args.porta), Pedido)
    servidor.daemon_threads = True
    print(f"Painel no ar: porta {args.porta}, telas: {', '.join(TELAS) or '(nenhuma)'}", flush=True)
    servidor.serve_forever()


if __name__ == "__main__":
    main()
