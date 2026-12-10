"""Tela "DNS": as zonas do BIND (registros lidos do gw com named-checkzone -D), as opções do
named.conf.options e consultas dig rodadas no cliente.

Configuração mostrada: dns/ (named.conf.options, named.conf.local e os arquivos de zona).
Botões: os testes 7 a 11 do relatorio/testar.sh, com os mesmos comandos, e uma consulta dig.
"""

import re

from nucleo import Acao, Comando, escolha, nome_dns, q, rodar, rodar_ok

TITULO = "DNS"
ORDEM = 30
VM = "gw"

OPCOES = "/etc/bind/named.conf.options"
LOCAL = "/etc/bind/named.conf.local"

ARQUIVOS = [
    ("gw", OPCOES, "dns/etc/bind/named.conf.options"),
    ("gw", LOCAL, "dns/etc/bind/named.conf.local"),
    ("gw", "/etc/bind/zones/db.cardeal.local", "dns/etc/bind/zones/db.cardeal.local"),
    ("gw", "/etc/bind/zones/db.192.168.10", "dns/etc/bind/zones/db.192.168.10"),
]

VM_DO_IP = {"192.168.10.1": "gw", "192.168.10.2": "srv-app", "192.168.10.3": "srv-mail"}

# As opções do named.conf.options, na ordem da tela: (opção, o que faz).
OPCOES_EXPLICADAS = [
    ("acl", "Dá um nome a uma lista de redes, para usar nas opções abaixo: o próprio gw (127.0.0.0/8) e a LAN."),
    ("listen-on", "Em quais IPs do gw o DNS escuta (UDP e TCP 53): loopback e LAN. Não escuta na WAN "
                  "(enp0s3), então ninguém de fora usa o nosso DNS."),
    ("listen-on-v6", "IPv6 desligado: a rede da Cardeal não usa IPv6."),
    ("allow-query", "Quem pode fazer perguntas ao servidor: só quem está na ACL. Os outros recebem REFUSED."),
    ("recursion", "Resolve também nomes que não são nossos (ex.: google.com), em vez de só responder pelas zonas."),
    ("allow-recursion", "Quem pode pedir nomes de fora: só a ACL. Evita que o gw vire um resolvedor aberto."),
    ("forwarders", "Para nomes de fora, repassa a pergunta a estes resolvedores públicos, que saem pelo NAT do gw."),
    ("forward", "\"only\": usa só os forwarders. Se eles não responderem, o gw não tenta sozinho a partir dos "
                "servidores raiz."),
    ("allow-transfer", "Ninguém copia as nossas zonas (transferência de zona, AXFR): não há DNS secundário."),
    ("dnssec-validation", "Confere as assinaturas DNSSEC das respostas de fora (\"auto\" usa a chave da raiz que "
                          "vem com o BIND). Resposta falsificada vira SERVFAIL."),
]

# Testes 7 a 11 do relatorio/testar.sh: (id, nº, comando, regex esperada, o que mostra).
# A regex é a mesma do testar.sh, só com \s no lugar de [[:space:]] (a página confere com ela).
TESTES = [
    ("www", 7, "dig www.cardeal.local",
     r"www\.cardeal\.local\.\s+[0-9]+\s+IN\s+A\s+192\.168\.10\.2",
     "Nome do site para o IP do srv-app, com a resposta completa (flag aa, SERVER)."),
    ("mail", 8, "dig +short mail.cardeal.local", r"^192\.168\.10\.3$",
     "Nome do servidor de e-mail para o IP do srv-mail."),
    ("mx", 9, "dig +short MX cardeal.local", r"^10 mail\.cardeal\.local\.$",
     "Quem recebe o e-mail de @cardeal.local (registro MX)."),
    ("reverso", 10, "dig +short -x 192.168.10.2", r"^www\.cardeal\.local\.$",
     "IP para nome, pela zona reversa (registro PTR)."),
    ("externo", 11, "dig +short google.com", r"^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$",
     "Nome de fora: o gw repassa aos forwarders e devolve o IP."),
]


# ---------------------------------------------------------------- leitura da configuração

def _sem_comentarios(texto):
    """Apaga comentários (//, # e /* */), mantendo as quebras de linha para contar as linhas."""
    return re.sub(r"/\*.*?\*/|//[^\n]*|#[^\n]*",
                  lambda m: re.sub(r"[^\n]", " ", m.group(0)), texto, flags=re.S)


def _opcoes():
    texto = _sem_comentarios(rodar_ok("gw", f"cat {OPCOES}"))
    lista = []
    for opcao, faz in OPCOES_EXPLICADAS:
        if opcao == "acl":
            padrao = r"\b(acl)\s+(\"?[\w.-]+\"?\s*\{[^{}]*\})\s*;"
        else:
            padrao = rf"(?<![\w-])({re.escape(opcao)})\s+(\{{[^{{}}]*\}}|[^;{{}}]+?)\s*;"
        m = re.search(padrao, texto)
        lista.append({
            "opcao": opcao,
            "valor": re.sub(r"\s+", " ", m.group(2)).strip() if m else None,
            "linha": texto[:m.start(1)].count("\n") + 1 if m else None,
            "faz": faz,
        })
    return lista


def _tempo(segundos):
    s = int(segundos)
    for unidade, nome in ((86400, "dia"), (3600, "hora"), (60, "minuto")):
        if s >= unidade and s % unidade == 0:
            n = s // unidade
            return f"{n} {nome}{'s' if n > 1 else ''}"
    return f"{s} s"


def _explicar(nome, tipo, valor, zona):
    """Uma frase sobre o que o registro quer dizer (nomes sem o ponto final, para ler melhor)."""
    nome = nome.rstrip(".")
    valor = " ".join(p.rstrip(".") if not p.isdigit() else p for p in valor.split())
    if tipo == "SOA":
        p = valor.split()
        if len(p) >= 7 and all(x.isdigit() for x in p[2:7]):
            email = p[1].rstrip(".").replace(".", "@", 1)
            return (f"Início da autoridade: servidor primário {p[0]}, responsável {email}, serial {p[2]} "
                    f"(AAAAMMDDnn, sobe a cada edição). Tempos para um secundário: refresh {_tempo(p[3])}, "
                    f"retry {_tempo(p[4])}, expire {_tempo(p[5])}; cache negativo (nome que não existe) "
                    f"{_tempo(p[6])}.")
        return "Início da autoridade da zona."
    if tipo == "NS":
        return f"Servidor que responde por esta zona: {valor}"
    if tipo == "MX":
        p = valor.split()
        if len(p) == 2:
            return (f"Quem recebe o e-mail de @{zona}: {p[1]}, com prioridade {p[0]} "
                    "(com vários MX, o de número menor é tentado primeiro).")
    if tipo == "A":
        vm = VM_DO_IP.get(valor)
        return f"Nome para IP: {nome} é {valor}" + (f" ({vm})." if vm else ".")
    if tipo == "PTR":
        partes = nome.split(".")
        if nome.endswith(".in-addr.arpa") and len(partes) >= 6:
            ip = ".".join(reversed(partes[:4]))
            vm = VM_DO_IP.get(ip)
            return f"IP para nome: {ip}" + (f" ({vm})" if vm else "") + f" é {valor}"
        return f"IP para nome: {valor}"
    if tipo == "CNAME":
        return f"Apelido: {nome} é outro nome para {valor}"
    return ""


def _zonas():
    texto = _sem_comentarios(rodar_ok("gw", f"cat {LOCAL}"))
    zonas = []
    for m in re.finditer(r'\bzone\s+"([^"]+)"\s*(?:IN\s*)?\{(.*?)\}\s*;', texto, re.S):
        nome, corpo = m.group(1), m.group(2)
        tipo = re.search(r"\btype\s+(\w+)\s*;", corpo)
        arquivo = re.search(r'\bfile\s+"([^"]+)"\s*;', corpo)
        zona = {"nome": nome, "tipo": tipo.group(1) if tipo else "", "linha": texto[:m.start()].count("\n") + 1,
                "arquivo": arquivo.group(1) if arquivo else "", "reversa": nome.endswith(".in-addr.arpa"),
                "ok": False, "serial": "", "registros": [], "saida": ""}
        if zona["arquivo"]:
            codigo, saida = rodar("gw", f"named-checkzone -D {q(nome)} {q(zona['arquivo'])}")
            zona["ok"] = codigo == 0
            serial = re.search(r"loaded serial (\d+)", saida)
            zona["serial"] = serial.group(1) if serial else ""
            for linha in saida.split("\n"):
                r = re.match(r"(\S+)\s+(\d+)\s+IN\s+([A-Z0-9]+)\s+(.+)$", linha)
                if r:
                    zona["registros"].append({"nome": r.group(1), "ttl": r.group(2), "tipo": r.group(3),
                                              "valor": r.group(4).strip(),
                                              "explica": _explicar(r.group(1), r.group(3), r.group(4).strip(), nome)})
            if not zona["ok"]:
                zona["saida"] = saida.strip()
        zonas.append(zona)
    return zonas


def _escuta():
    """Onde o named está escutando agora: [(endereço, [protocolos])]."""
    por_endereco = {}
    for linha in rodar_ok("gw", "ss -H -lntu 'sport = :53'").split("\n"):
        p = linha.split()
        if len(p) >= 5:
            por_endereco.setdefault(p[4], []).append(p[0].upper())
    return [{"endereco": e, "protocolos": sorted(set(ps), reverse=True)} for e, ps in por_endereco.items()]


def estado():
    codigo, checkconf = rodar("gw", "named-checkconf")
    return {
        "servico": rodar_ok("gw", "systemctl is-active named").strip() or "inactive",
        "checkconf": {"ok": codigo == 0, "saida": checkconf.strip()},
        "escuta": _escuta(),
        "arquivo_opcoes": OPCOES,
        "arquivo_zonas": LOCAL,
        "zonas": _zonas(),
        "opcoes": _opcoes(),
        "testes": [{"id": i, "numero": n, "comando": c, "esperado": e, "mostra": m} for i, n, c, e, m in TESTES],
    }


# ---------------------------------------------------------------- botões

def _teste(comando):
    return lambda _: [Comando("cliente", comando)]


def _consultar(p):
    nome, tipo = p["nome"], p["tipo"]
    if tipo == "PTR" and re.fullmatch(r"\d{1,3}(\.\d{1,3}){3}", nome):
        return [Comando("cliente", f"dig -x {q(nome)}")]           # IP -> nome (zona reversa)
    return [Comando("cliente", f"dig {q(tipo)} {q(nome)}")]


ACOES = {i: Acao(f"Teste {n}: {c}", _teste(c), descricao=f"{m} Teste {n} do testar.sh.")
         for i, n, c, _, m in TESTES}
ACOES["consultar"] = Acao(
    "Consultar", _consultar,
    params={"nome": nome_dns, "tipo": escolha("A", "MX", "NS", "SOA", "PTR")},
    descricao="Roda dig no cliente, que pergunta ao DNS que recebeu do DHCP (192.168.10.1). "
              "Para PTR com um IP, usa dig -x.")
