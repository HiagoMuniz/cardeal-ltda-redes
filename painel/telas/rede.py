"""Tela "Rede": as 4 VMs, o gateway (interfaces, NAT, firewall) e a rede do cliente.

Configuração mostrada: gateway/ (interfaces, ip_forward, regras do iptables).
Botão: os testes 1 a 6 do relatorio/testar.sh, com os mesmos comandos.
"""

from nucleo import Acao, Comando, ip_cliente, rodar_ok

TITULO = "Rede"
ORDEM = 10
VM = "gw"

ARQUIVOS = [
    ("gw", "/etc/network/interfaces", "gateway/etc/network/interfaces"),
    ("gw", "/etc/sysctl.d/99-forward.conf", "gateway/etc/sysctl.d/99-forward.conf"),
    ("gw", "/etc/iptables/rules.v4", "gateway/etc/iptables/rules.v4"),
]

# (vm, papel, [(serviço, porta TCP)]) — portas da tabela de protocolos do README da raiz
VMS = [
    ("gw", "Gateway/NAT, DNS e DHCP", [("DNS", 53)]),
    ("srv-app", "Site e arquivos", [("HTTP", 80), ("SMB", 445)]),
    ("srv-mail", "E-mail", [("SMTP", 25), ("IMAP", 143), ("POP3", 110)]),
    ("cliente", "Estação do funcionário", []),
]
IPS = {"gw": "192.168.10.1", "srv-app": "192.168.10.2", "srv-mail": "192.168.10.3"}


def estado():
    ips = dict(IPS, cliente=ip_cliente(usar_cache=False) or "")
    # Um script só, rodado no gw, testa tudo em paralelo: ping em cada VM e as portas TCP.
    testes = []
    for vm, _, portas in VMS:
        ip = ips[vm]
        if not ip:
            continue
        testes.append(f'(ping -c1 -W1 {ip} >/dev/null 2>&1 && echo "ping {vm} ok" || echo "ping {vm} falha") &')
        for _, porta in portas:
            testes.append(f'(nc -z -w2 {ip} {porta} 2>/dev/null && echo "porta {vm} {porta} ok" '
                          f'|| echo "porta {vm} {porta} falha") &')
    testes.append("wait")
    resultado = set(rodar_ok("gw", "\n".join(testes), timeout=15).split("\n"))

    vms = []
    for vm, papel, portas in VMS:
        ip = ips[vm]
        vms.append({
            "vm": vm, "papel": papel, "ip": ip or "(sem lease no DHCP)",
            "no_ar": f"ping {vm} ok" in resultado,
            "portas": [{"servico": s, "porta": p, "ok": f"porta {vm} {p} ok" in resultado} for s, p in portas],
        })
    servicos_gw = rodar_ok("gw", "for s in named isc-dhcp-server; do echo \"$s $(systemctl is-active $s)\"; done")
    return {
        "vms": vms,
        "servicos_gw": dict(l.split(" ", 1) for l in servicos_gw.split("\n") if " " in l),
        "interfaces": rodar_ok("gw", "ip -br addr"),
        "rotas": rodar_ok("gw", "ip route"),
        "ip_forward": rodar_ok("gw", "sysctl -n net.ipv4.ip_forward").strip(),
        "nat": rodar_ok("gw", "iptables -t nat -S POSTROUTING"),
        "firewall": rodar_ok("gw", "iptables -S FORWARD"),
    }


def _testes_de_rede(_):
    # Os mesmos comandos dos testes 1 a 6 do relatorio/testar.sh, rodados no cliente.
    return [
        Comando("cliente", "ip -4 -br addr show enp0s3"),
        Comando("cliente", "ip route"),
        Comando("cliente", "cat /etc/resolv.conf"),
        Comando("cliente", "ping -c3 -W2 192.168.10.1"),
        Comando("cliente", "ping -c3 -W2 8.8.8.8"),
        Comando("cliente", "curl -sI --max-time 10 https://example.com"),
    ]


ACOES = {
    "testar": Acao("Testar a rede do cliente", _testes_de_rede,
                   descricao="IP recebido, gateway, DNS recebido, ping no gw, ping na internet e HTTPS "
                             "(testes 1 a 6 do testar.sh)."),
}
