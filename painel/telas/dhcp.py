"""Tela "DHCP": o escopo e as opções do dhcpd.conf, o que o cliente recebeu, os leases e
as últimas mensagens do servidor (o DORA).

Configuração mostrada: dhcp/ (dhcpd.conf e /etc/default/isc-dhcp-server), lida do gw na hora.
Botão: o gatilho DHCP do wireshark/capturar.sh (solta e pede de novo o IP do dhclient do
ifupdown) e, em seguida, os testes 1 a 3 do relatorio/testar.sh.
"""

import ipaddress
import re
from datetime import datetime, timezone

from nucleo import Acao, Comando, ip_cliente, leases_ativos, q, rodar, rodar_ok

TITULO = "DHCP"
ORDEM = 20
VM = "gw"

CONF = "/etc/dhcp/dhcpd.conf"
PADRAO = "/etc/default/isc-dhcp-server"
IF = "enp0s3"                                   # interface da VM 4 (a mesma do testar.sh)
LEASES_CLIENTE = f"/var/lib/dhcp/dhclient.{IF}.leases"

ARQUIVOS = [
    ("gw", CONF, "dhcp/etc/dhcp/dhcpd.conf"),
    ("gw", PADRAO, "dhcp/etc/default/isc-dhcp-server"),
]

# Os campos do dhcpd.conf, na ordem da tela: (campo, o que faz, efeito nas outras VMs).
CAMPOS = [
    ("subnet",
     "A rede que este servidor atende. O dhcpd só responde numa interface cujo IP está "
     "dentro de uma subnet declarada (a enp0s8 do gw tem 192.168.10.1/24).",
     "Abre o bloco { } do escopo: o range e as opções de dentro dele valem só para esta rede."),
    ("range",
     "O escopo: a faixa de IPs que o servidor empresta. Os IPs fixos dos servidores (.1 gw, "
     ".2 srv-app, .3 srv-mail) ficam fora da faixa, junto com o resto de .1 a .99 e de .201 a "
     ".254: assim o DHCP nunca entrega um IP que já é de um servidor.",
     "O cliente (VM 4) recebe um IP desta faixa."),
    ("option routers",
     "O gateway padrão entregue ao cliente: o gw, que faz o NAT para a internet.",
     "Vira a rota \"default via\" do cliente (ip route)."),
    ("option domain-name-servers",
     "O servidor DNS entregue ao cliente: o BIND do próprio gw (tela DNS).",
     "Vira o \"nameserver\" do /etc/resolv.conf do cliente."),
    ("option domain-name",
     "O domínio da rede.",
     "Vira \"search cardeal.local\" (e \"domain\") no /etc/resolv.conf do cliente: dá para "
     "digitar só \"www\" e o resolvedor completa para www.cardeal.local."),
    ("option broadcast-address",
     "O endereço de broadcast da rede (o último IP, .255): mensagem para todos da LAN.",
     "Vira o \"brd\" da interface do cliente (ip addr)."),
    ("option subnet-mask",
     "A máscara entregue ao cliente.",
     "Vira o \"/24\" do IP do cliente: 192.168.10.x ele alcança direto; o resto vai para o gateway."),
    ("default-lease-time",
     "Tempo do empréstimo, em segundos, quando o cliente não pede outro: 600 s = 10 minutos. "
     "O IP é emprestado, não dado; se o cliente sumir, o IP volta para a faixa quando o lease vence.",
     "O cliente renova na metade do tempo (T1): é o par DHCPREQUEST/DHCPACK que aparece no "
     "registro do servidor."),
    ("max-lease-time",
     "O maior tempo que o servidor aceita dar, se o cliente pedir um empréstimo mais longo.",
     "Só um teto: o nosso cliente não pede tempo e fica com o default-lease-time."),
    ("authoritative",
     "Este é o servidor oficial da rede: se um cliente pede um IP que não é desta rede "
     "(ex.: um lease de outra rede), responde DHCPNAK em vez de ficar calado.",
     "O cliente larga o IP errado e recomeça o DORA, recebendo um IP do escopo."),
    ("ddns-update-style",
     "Atualização dinâmica do DNS desligada (none): o BIND usa zona estática.",
     "O nome do cliente não é cadastrado no DNS."),
]

# Mensagens do dhcpd no journal: (letra do DORA, o que significa)
MENSAGENS = {
    "DHCPDISCOVER": ("D", "O cliente, ainda sem IP, procura um servidor (broadcast: de 0.0.0.0 "
                          "para 255.255.255.255)."),
    "DHCPOFFER": ("O", "O servidor reserva um IP do escopo e oferece ao cliente."),
    "DHCPREQUEST": ("R", "O cliente pede o IP oferecido. Entre parênteses, o servidor que ele escolheu."),
    "DHCPACK": ("A", "O servidor confirma: o IP é do cliente pelo tempo do lease."),
    "DHCPNAK": ("", "O servidor recusa o IP pedido (authoritative); o cliente recomeça do DISCOVER."),
    "DHCPRELEASE": ("", "O cliente devolveu o IP (dhclient -r)."),
    "DHCPDECLINE": ("", "O cliente recusou o IP, porque ele já estava em uso na rede."),
    "DHCPINFORM": ("", "O cliente já tem IP e só pede as opções."),
}
RENOVACAO = "Renovação: o cliente pede para continuar com o IP que já tem (na metade do lease, ou ao religar)."


# ---------------------------------------------------------------- leitura do dhcpd.conf

def _instrucoes(texto):
    """Instruções do dhcpd.conf na ordem: [{campo, valor, linha, bloco}].

    Tira os comentários (#), junta o texto até o ";" ou o "{" e guarda a linha onde a
    instrução começa. "subnet ... {" abre um bloco; "}" fecha.
    """
    achadas, blocos, pendente, inicio = [], [], "", 0
    for n, linha in enumerate(texto.split("\n"), 1):
        for pedaco in re.split(r"([;{}])", linha.split("#", 1)[0]):
            if pedaco == "}":
                if blocos:
                    blocos.pop()
            elif pedaco in (";", "{"):
                palavras, pendente = pendente.split(), ""
                if not palavras:
                    continue
                k = 2 if palavras[0] == "option" and len(palavras) > 1 else 1
                achadas.append({"campo": " ".join(palavras[:k]), "valor": " ".join(palavras[k:]),
                                "linha": inicio, "bloco": blocos[-1] if blocos else ""})
                if pedaco == "{":
                    blocos.append(" ".join(palavras))
            elif pedaco.strip():
                if not pendente.strip():
                    inicio = n
                pendente += " " + pedaco
    return achadas


def _ips(texto):
    """Os IPv4 válidos que aparecem no texto, na ordem."""
    validos = []
    for ip in re.findall(r"\b\d{1,3}(?:\.\d{1,3}){3}\b", texto or ""):
        try:
            validos.append(str(ipaddress.ip_address(ip)))
        except ValueError:
            pass
    return validos


def _sem_aspas(valor):
    return (valor or "").strip().strip('"')


def _trecho(texto, primeira):
    """As linhas do bloco que começa na linha `primeira` (até a "}"), numeradas."""
    linhas = texto.split("\n")
    fim = primeira
    while fim < len(linhas) and "}" not in linhas[fim - 1].split("#", 1)[0]:
        fim += 1
    return "\n".join(f"{n:3d}  {linhas[n - 1]}" for n in range(primeira, min(fim, len(linhas)) + 1))


def _hora_local(texto_utc):
    """'2026/12/09 22:04:22' (UTC, como no dhcpd.leases) -> datetime na hora local do gw."""
    try:
        return datetime.strptime(texto_utc, "%Y/%m/%d %H:%M:%S").replace(tzinfo=timezone.utc).astimezone()
    except ValueError:
        return None


# ---------------------------------------------------------------- partes do estado

def _escopo(conf, por_campo):
    subnet, faixa = por_campo.get("subnet"), por_campo.get("range")
    if not faixa:
        return None
    ips = _ips(faixa["valor"])
    total = None
    if len(ips) >= 2:
        total = int(ipaddress.ip_address(ips[-1])) - int(ipaddress.ip_address(ips[-2])) + 1
    rede = _ips(subnet["valor"]) if subnet else []
    return {
        "inicio": ips[-2] if len(ips) >= 2 else "", "fim": ips[-1] if ips else "", "total": total,
        "rede": rede[0] if rede else "", "mascara": rede[1] if len(rede) > 1 else "",
        "linha_range": faixa["linha"], "linha_subnet": subnet["linha"] if subnet else None,
        "trecho": _trecho(conf, subnet["linha"]) if subnet else "",
    }


def _interface(rede, mascara):
    texto = rodar_ok("gw", f"cat {PADRAO}")
    resultado = {"v4": [], "v6": "", "linha": None, "existe": bool(texto)}
    for n, linha in enumerate(texto.split("\n"), 1):
        m = re.match(r'\s*INTERFACESv4="([^"]*)"', linha)
        if m:
            resultado["linha"] = n
            for nome in m.group(1).split():
                if not re.fullmatch(r"[A-Za-z0-9._-]{1,15}", nome):
                    continue
                endereco = (rodar_ok("gw", f"ip -4 -br addr show {q(nome)}").split() + ["", "", ""])[2]
                dentro = False
                try:
                    dentro = ipaddress.ip_interface(endereco).ip in ipaddress.ip_network(f"{rede}/{mascara}")
                except ValueError:
                    pass
                resultado["v4"].append({"nome": nome, "endereco": endereco, "dentro": dentro})
        m = re.match(r'\s*INTERFACESv6="([^"]*)"', linha)
        if m:
            resultado["v6"] = m.group(1)
    return resultado


def _registro():
    saida = rodar_ok("gw", "journalctl -u isc-dhcp-server -n 30 --no-pager -o short-iso")
    linhas = []
    for linha in saida.split("\n"):
        m = re.match(r"(\d{4})-(\d\d)-(\d\d)T(\d\d:\d\d:\d\d)\S* \S+ dhcpd\[\d+\]: (DHCP[A-Z]+) (.*)", linha)
        if not m or m.group(5) not in MENSAGENS:
            continue
        tipo, resto = m.group(5), m.group(6)
        letra, explica = MENSAGENS[tipo]
        if tipo == "DHCPREQUEST" and not re.match(r"for \S+ \(", resto):
            letra, explica = "", RENOVACAO
        linhas.append({"linha": linha, "hora": f"{m.group(3)}/{m.group(2)} {m.group(4)}",
                       "tipo": tipo, "detalhe": resto, "letra": letra, "explica": explica})
    return linhas


def _leases(ip_atual):
    agora = datetime.now(timezone.utc)
    lista = []
    for l in leases_ativos():
        inicio, fim = _hora_local(l["inicio"]), _hora_local(l["fim"])
        lista.append({
            "ip": l["ip"], "mac": l["mac"], "nome": l["nome"],
            "inicio": inicio.strftime("%d/%m %H:%M:%S") if inicio else l["inicio"],
            "fim": fim.strftime("%d/%m %H:%M:%S") if fim else l["fim"],
            "restam": int((fim - agora).total_seconds()) if fim else None,
            "e_o_cliente": l["ip"] == ip_atual,
        })
    return lista


def _cliente(por_campo):
    """O que a VM 4 recebeu, lido nela (ip addr, ip route, resolv.conf e o lease do dhclient)."""
    ip = ip_cliente(usar_cache=False)
    if not ip:
        return {"erro": "o cliente não tem lease ativo no DHCP (a VM 4 está ligada?)"}
    comandos = [f"ip -4 -o addr show {IF}", "ip route", "cat /etc/resolv.conf", f"cat {LEASES_CLIENTE}"]
    try:
        codigo, saida = rodar("cliente", "; echo '=='; ".join(comandos), timeout=12)
    except Exception as e:                       # ErroPainel: sem lease no meio do caminho
        return {"ip": ip, "erro": str(e)}
    partes = saida.split("==\n")
    if len(partes) < 4 or "inet " not in partes[0]:
        return {"ip": ip, "erro": "não consegui ler o cliente agora (ele pode estar renovando o IP); "
                                  "clique em Atualizar daqui a pouco",
                "saida": saida.strip()}
    addr, rotas, resolv, lease = partes[:4]

    def conf(campo):
        return por_campo[campo]["valor"] if campo in por_campo else None

    m = re.search(r"inet (\S+)", addr)
    try:
        interface = ipaddress.ip_interface(m.group(1)) if m else None
    except ValueError:
        interface = None
    brd = (re.search(r"brd (\S+)", addr) or [None, ""])[1]
    restam = re.search(r"valid_lft (\d+)sec", addr)
    gateway = (re.search(r"^default via (\S+)", rotas, re.M) or [None, ""])[1]
    nameservers = re.findall(r"^nameserver\s+(\S+)", resolv, re.M)
    busca = (re.search(r"^search\s+(.+)$", resolv, re.M) or [None, ""])[1].split()

    faixa = _ips(conf("range"))
    no_escopo = bool(interface and len(faixa) >= 2 and ipaddress.ip_address(faixa[-2])
                     <= interface.ip <= ipaddress.ip_address(faixa[-1]))
    lease_tempo = conf("default-lease-time") or ""
    linhas = [
        {"item": "IP", "cliente": str(interface.ip) if interface else "", "onde": f"ip addr show {IF}",
         "campo": "range", "configurado": conf("range"), "confere": no_escopo},
        {"item": "Máscara", "cliente": f"/{interface.network.prefixlen} ({interface.netmask})" if interface else "",
         "onde": f"ip addr show {IF}", "campo": "option subnet-mask", "configurado": conf("option subnet-mask"),
         "confere": bool(interface) and str(interface.netmask) == conf("option subnet-mask")},
        {"item": "Broadcast", "cliente": f"brd {brd}" if brd else "", "onde": f"ip addr show {IF}",
         "campo": "option broadcast-address", "configurado": conf("option broadcast-address"),
         "confere": bool(brd) and brd == conf("option broadcast-address")},
        {"item": "Gateway padrão", "cliente": f"default via {gateway}" if gateway else "", "onde": "ip route",
         "campo": "option routers", "configurado": conf("option routers"),
         "confere": bool(gateway) and gateway in _ips(conf("option routers"))},
        {"item": "DNS", "cliente": " ".join(f"nameserver {n}" for n in nameservers), "onde": "/etc/resolv.conf",
         "campo": "option domain-name-servers", "configurado": conf("option domain-name-servers"),
         "confere": bool(nameservers) and nameservers == _ips(conf("option domain-name-servers"))},
        {"item": "Domínio de busca", "cliente": f"search {' '.join(busca)}" if busca else "",
         "onde": "/etc/resolv.conf", "campo": "option domain-name", "configurado": conf("option domain-name"),
         "confere": bool(busca) and busca[0] == _sem_aspas(conf("option domain-name"))},
        {"item": "Tempo do lease", "cliente": f"faltam {restam.group(1)} s (valid_lft)" if restam else "",
         "onde": f"ip addr show {IF}", "campo": "default-lease-time", "configurado": lease_tempo,
         "confere": bool(restam) and lease_tempo.isdigit() and 0 < int(restam.group(1)) <= int(lease_tempo)},
    ]
    ultimo = lease.rsplit("lease {", 1)
    return {"ip": ip, "linhas": linhas, "comandos": comandos[:3],
            "lease": ("lease {" + ultimo[1]).strip() if len(ultimo) == 2 else ""}


def estado():
    conf = rodar_ok("gw", f"cat {CONF}")
    instrucoes = _instrucoes(conf)
    por_campo = {}
    for i in instrucoes:
        por_campo.setdefault(i["campo"], i)
    conhecidos = [c for c, _, _ in CAMPOS]
    campos = []
    for campo, faz, efeito in CAMPOS:
        i = por_campo.get(campo)
        campos.append({"campo": campo, "valor": i["valor"] if i else None, "linha": i["linha"] if i else None,
                       "bloco": i["bloco"] if i else "", "faz": faz, "efeito": efeito})
    # Instruções do arquivo que a tabela não explica (se alguém acrescentar alguma).
    campos += [dict(i, faz="", efeito="") for i in instrucoes if i["campo"] not in conhecidos]

    escopo = _escopo(conf, por_campo)
    ip_atual = ip_cliente(usar_cache=False)
    return {
        "arquivo": CONF,
        "lido": bool(conf),
        "servico": rodar_ok("gw", "systemctl is-active isc-dhcp-server").strip() or "inactive",
        "escopo": escopo,
        "campos": campos,
        "interface": _interface(escopo["rede"] if escopo else "", escopo["mascara"] if escopo else ""),
        "arquivo_interface": PADRAO,
        "leases": _leases(ip_atual),
        "registro": _registro(),
        "cliente": _cliente(por_campo),
    }


# ---------------------------------------------------------------- botão

# O gatilho DHCP do wireshark/capturar.sh: solta e pede de novo o IP do MESMO dhclient que
# o ifupdown iniciou no boot (mesmo pidfile e arquivo de leases).
DHC = f"-pf /run/dhclient.{IF}.pid -lf {LEASES_CLIENTE}"
RENOVAR = f"dhclient -r {DHC} {IF}; sleep 1; dhclient -v {DHC} {IF}"


def _renovar(_):
    return [
        # Derruba a rede do cliente por alguns segundos: roda solto na VM (ver nucleo.py).
        Comando("cliente", RENOVAR, timeout=60, desanexado=True),
        # Testes 1 a 3 do relatorio/testar.sh: o que o cliente recebeu.
        Comando("cliente", f"ip -4 -br addr show {IF}"),
        Comando("cliente", "ip route"),
        Comando("cliente", "cat /etc/resolv.conf"),
    ]


ACOES = {
    "renovar": Acao("Renovar o IP do cliente", _renovar,
                    descricao="Solta o IP (DHCPRELEASE) e pede de novo (DORA), com o mesmo comando do "
                              "wireshark/capturar.sh; depois mostra o IP, a rota e o resolv.conf (testes 1 a 3 "
                              "do testar.sh). O cliente fica alguns segundos sem rede."),
}
