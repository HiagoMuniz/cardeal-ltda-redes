"""painel/nucleo.py — o que todas as telas usam: rodar comandos nas VMs e descrever ações.

O painel roda no gw (VM 1). Comando para o gw roda aqui mesmo; para as outras VMs,
vai por SSH (root, chave /root/.ssh/painel_ed25519, autorizada pelo lab/atualizar-lab.sh).
Os botões rodam no cliente (VM 4), para o tráfego sair mesmo do computador do funcionário.
"""

import json
import os
import re
import shlex
import subprocess
import threading
import time
import uuid

CHAVE = "/root/.ssh/painel_ed25519"
ARQUIVOS = "/var/lib/cardeal-painel/arquivos"      # downloads (capturas .pcapng)
LEASES = "/var/lib/dhcp/dhcpd.leases"

IPS_FIXOS = {"gw": "192.168.10.1", "srv-app": "192.168.10.2", "srv-mail": "192.168.10.3"}
VMS = ("gw", "srv-app", "srv-mail", "cliente")

SSH_OPCOES = [
    "-i", CHAVE, "-T",
    "-o", "BatchMode=yes",
    "-o", "ConnectTimeout=4",
    # Rede interna isolada do laboratório: a chave de host das VMs muda quando o
    # .ova é reimportado e o IP do cliente muda com o DHCP. Conferir a chave aqui
    # só faria o painel travar na apresentação.
    "-o", "StrictHostKeyChecking=no",
    "-o", "UserKnownHostsFile=/dev/null",
    "-o", "LogLevel=ERROR",
]


class ErroPainel(Exception):
    """Erro com mensagem para mostrar na tela (parâmetro inválido, VM fora do ar...)."""


# ---------------------------------------------------------------- IP do cliente

_cache_cliente = {"ip": None, "quando": 0.0}


def leases_ativos():
    """Leases ativos do dhcpd.leases: lista de dicts {ip, mac, nome, inicio, fim}.

    O arquivo só cresce (cada renovação acrescenta um bloco); vale o último bloco de cada IP.
    """
    try:
        texto = open(LEASES, encoding="utf-8", errors="replace").read()
    except OSError:
        return []
    por_ip = {}
    for m in re.finditer(r"lease (\S+) \{(.*?)\n\}", texto, re.S):
        ip, corpo = m.group(1), m.group(2)

        def campo(padrao):
            c = re.search(padrao, corpo)
            return c.group(1) if c else ""

        por_ip[ip] = {
            "ip": ip,
            "estado": campo(r"binding state (\w+);"),
            "mac": campo(r"hardware ethernet ([0-9a-f:]+);"),
            "nome": campo(r'client-hostname "([^"]*)";'),
            "inicio": campo(r"starts \d (\S+ \S+);"),
            "fim": campo(r"ends \d (\S+ \S+);"),
        }
    ativos = [l for l in por_ip.values() if l["estado"] == "active"]
    return sorted(ativos, key=lambda l: l["inicio"])


def ip_cliente(usar_cache=True):
    """IP atual da VM 4: o lease ativo mais recente com nome "cliente" (ou o mais recente)."""
    agora = time.time()
    if usar_cache and _cache_cliente["ip"] and agora - _cache_cliente["quando"] < 5:
        return _cache_cliente["ip"]
    ativos = leases_ativos()
    escolhidos = [l for l in ativos if l["nome"] == "cliente"] or ativos
    ip = escolhidos[-1]["ip"] if escolhidos else None
    _cache_cliente.update(ip=ip, quando=agora)
    return ip


def ip_da_vm(vm):
    if vm == "cliente":
        ip = ip_cliente()
        if not ip:
            raise ErroPainel("o cliente não tem lease ativo no DHCP (a VM 4 está ligada?)")
        return ip
    if vm in IPS_FIXOS:
        return IPS_FIXOS[vm]
    raise ErroPainel(f"VM desconhecida: {vm}")


# ---------------------------------------------------------------- rodar comandos

def _linha_de_comando(vm, cmd, usuario="root"):
    """argv para rodar `cmd` (texto de shell) na VM, como `usuario`."""
    if usuario != "root":
        cmd = f"su -l {shlex.quote(usuario)} -s /bin/bash -c {shlex.quote(cmd)}"
    if vm == "gw":
        return ["bash", "-c", cmd]
    return ["ssh", *SSH_OPCOES, f"root@{ip_da_vm(vm)}", "bash -c " + shlex.quote(cmd)]


def rodar(vm, cmd, usuario="root", timeout=20):
    """Roda e devolve (código, saída com stdout+stderr). Para o estado das telas."""
    try:
        r = subprocess.run(_linha_de_comando(vm, cmd, usuario), stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, timeout=timeout)
    except subprocess.TimeoutExpired:
        return 124, f"(tempo esgotado: {timeout} s)"
    return r.returncode, r.stdout.decode("utf-8", errors="replace")


def rodar_ok(vm, cmd, usuario="root", timeout=20):
    """Como rodar(), mas devolve só a saída, ou "" se o comando falhar."""
    codigo, saida = rodar(vm, cmd, usuario, timeout)
    return saida if codigo == 0 else ""


def _rodar_acompanhando(argv, timeout, ao_ler):
    """Roda argv chamando ao_ler(linha) a cada linha da saída. Devolve o código."""
    p = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    relogio = threading.Timer(timeout, p.kill)
    relogio.start()
    try:
        for linha in iter(p.stdout.readline, b""):
            ao_ler(linha.decode("utf-8", errors="replace").rstrip("\r\n"))
        codigo = p.wait()
    finally:
        relogio.cancel()
    return 124 if codigo == -9 else codigo


def _rodar_desanexado(vm, cmd, usuario, timeout, ao_ler):
    """Para comando que derruba a rede da própria VM (ifdown/ifup no cliente).

    Por SSH a sessão cairia junto. Então o comando roda solto na VM (setsid nohup),
    gravando num log, e o painel volta a se conectar a cada segundo para ler o que
    é novo, até aparecer o arquivo com o código de saída.
    """
    base = f"/tmp/painel-{uuid.uuid4().hex[:8]}"
    if usuario != "root":
        cmd = f"su -l {shlex.quote(usuario)} -s /bin/bash -c {shlex.quote(cmd)}"
    soltar = (f"setsid nohup bash -c {shlex.quote(cmd + f'; echo $? > {base}.fim')} "
              f"> {base}.log 2>&1 < /dev/null &")
    codigo, saida = rodar(vm, soltar, timeout=10)
    if codigo != 0:
        ao_ler(saida.strip())
        return codigo
    ler = ("python3 -c " + shlex.quote(
        "import json,os,sys\n"
        f"b='{base}'; o=int(sys.argv[1])\n"
        "d=open(b+'.log','rb').read() if os.path.exists(b+'.log') else b''\n"
        "f=open(b+'.fim').read().strip() if os.path.exists(b+'.fim') else None\n"
        "print(json.dumps({'novo': d[o:].decode('utf-8','replace'), 'tam': len(d), 'fim': f}))"))
    lido, resto, limite = 0, "", time.time() + timeout
    while time.time() < limite:
        time.sleep(1)
        _cache_cliente["quando"] = 0           # o IP pode ter mudado
        try:
            c, s = rodar(vm, f"{ler} {lido}", timeout=6)
            estado = json.loads(s) if c == 0 else None
        except (ErroPainel, ValueError):
            estado = None
        if not estado:
            continue                           # rede do cliente ainda voltando
        lido = estado["tam"]
        resto += estado["novo"]
        *linhas, resto = resto.split("\n")
        for linha in linhas:
            ao_ler(linha.rstrip("\r"))
        if estado["fim"] is not None:
            if resto:
                ao_ler(resto)
            rodar(vm, f"rm -f {base}.log {base}.fim", timeout=6)
            return int(estado["fim"] or 1)
    ao_ler(f"(tempo esgotado: {timeout} s)")
    return 124


# ---------------------------------------------------------------- ações

class Comando:
    """Um passo de uma ação: rodar `cmd` na `vm`. A tela mostra o comando exato.

    usuario      quem roda (root ou aluno)
    espera_falha o certo é falhar (ex.: acesso anônimo negado no Samba)
    desanexado   o comando derruba a rede da VM (ver _rodar_desanexado)
    """

    def __init__(self, vm, cmd, usuario="root", timeout=60, espera_falha=False, desanexado=False):
        if vm not in VMS:
            raise ValueError(f"VM desconhecida: {vm}")
        self.vm, self.cmd, self.usuario = vm, cmd, usuario
        self.timeout, self.espera_falha, self.desanexado = timeout, espera_falha, desanexado


class Baixar:
    """Um passo de uma ação: trazer um arquivo da VM para o painel, para download."""

    def __init__(self, vm, caminho, nome):
        if not re.fullmatch(r"[A-Za-z0-9._-]{1,60}", nome):
            raise ValueError(f"nome inválido: {nome}")
        self.vm, self.caminho, self.nome = vm, caminho, nome


class Acao:
    """Um botão. `passos(params)` devolve a lista de Comando/Baixar.

    params: {"nome": validador}. O validador recebe o texto vindo da tela e devolve
    o valor limpo ou levanta ValueError com a explicação (ver escolha/nome_arquivo/texto).
    """

    def __init__(self, titulo, passos, params=None, descricao=""):
        self.titulo, self.passos = titulo, passos
        self.params, self.descricao = params or {}, descricao

    def preparar(self, recebidos):
        limpos = {}
        for nome, validar in self.params.items():
            try:
                limpos[nome] = validar(str(recebidos.get(nome, "")))
            except ValueError as e:
                raise ErroPainel(f"{nome}: {e}") from None
        return limpos


def executar(acao, recebidos, enviar):
    """Roda os passos da ação, mandando eventos para a tela com enviar(dict).

    Eventos: comando {vm, usuario, texto} · saida {texto} · arquivo {nome, url}
             · aviso {texto} · fim {ok, codigo}
    """
    try:
        passos = acao.passos(acao.preparar(recebidos))
    except ErroPainel as e:
        enviar({"tipo": "aviso", "texto": str(e)})
        enviar({"tipo": "fim", "ok": False, "codigo": 2})
        return
    for passo in passos:
        try:
            if isinstance(passo, Baixar):
                os.makedirs(ARQUIVOS, exist_ok=True)
                with open(os.path.join(ARQUIVOS, passo.nome), "wb") as saida:
                    p = subprocess.run(_linha_de_comando(passo.vm, f"cat {shlex.quote(passo.caminho)}"),
                                       stdout=saida, stderr=subprocess.PIPE, timeout=60)
                if p.returncode != 0:
                    enviar({"tipo": "aviso", "texto": p.stderr.decode("utf-8", "replace").strip()
                            or f"não consegui trazer {passo.caminho}"})
                    enviar({"tipo": "fim", "ok": False, "codigo": p.returncode})
                    return
                enviar({"tipo": "arquivo", "nome": passo.nome, "url": f"/arquivos/{passo.nome}"})
                continue
            enviar({"tipo": "comando", "vm": passo.vm, "usuario": passo.usuario, "texto": passo.cmd})

            def ao_ler(linha):
                enviar({"tipo": "saida", "texto": linha})

            if passo.desanexado:
                codigo = _rodar_desanexado(passo.vm, passo.cmd, passo.usuario, passo.timeout, ao_ler)
            else:
                codigo = _rodar_acompanhando(_linha_de_comando(passo.vm, passo.cmd, passo.usuario),
                                             passo.timeout, ao_ler)
        except ErroPainel as e:
            enviar({"tipo": "aviso", "texto": str(e)})
            enviar({"tipo": "fim", "ok": False, "codigo": 2})
            return
        if passo.espera_falha:
            if codigo == 0:
                enviar({"tipo": "aviso", "texto": "deveria ter falhado, mas funcionou"})
                enviar({"tipo": "fim", "ok": False, "codigo": 0})
                return
            enviar({"tipo": "aviso", "texto": f"falhou, como esperado (código {codigo})"})
        elif codigo != 0:
            enviar({"tipo": "fim", "ok": False, "codigo": codigo})
            return
    enviar({"tipo": "fim", "ok": True, "codigo": 0})


# ---------------------------------------------------------------- validadores de parâmetros

def escolha(*opcoes):
    """Validador: o valor tem que ser uma das opções (ex.: escolha("alice", "bob"))."""
    def validar(valor):
        if valor not in opcoes:
            raise ValueError(f"escolha uma destas opções: {', '.join(opcoes)}")
        return valor
    return validar


def nome_arquivo(valor):
    """Validador: nome simples de arquivo (letras, números, ponto, hífen, sublinhado)."""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,59}", valor):
        raise ValueError("use só letras sem acento, números, ponto, hífen e sublinhado")
    return valor


def nome_dns(valor):
    """Validador: nome de domínio ou IPv4 (para consultas DNS)."""
    if not re.fullmatch(r"[A-Za-z0-9]([A-Za-z0-9.-]{0,250}[A-Za-z0-9])?", valor):
        raise ValueError("nome inválido")
    return valor


def texto(maximo=500):
    """Validador: texto livre de até `maximo` caracteres, sem caracteres de controle.

    Na hora de pôr num comando, use sempre shlex.quote(valor).
    """
    def validar(valor):
        valor = valor.replace("\r\n", "\n")
        if len(valor) > maximo:
            raise ValueError(f"no máximo {maximo} caracteres")
        if re.search(r"[\x00-\x08\x0b-\x1f\x7f]", valor):
            raise ValueError("caracteres de controle não são aceitos")
        return valor
    return validar


q = shlex.quote
