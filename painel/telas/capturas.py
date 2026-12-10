"""Tela "Capturas": as 4 capturas do wireshark/capturar.sh, uma por botão.

Mostra: para cada captura, o filtro de captura, o gatilho e o filtro do resumo, lidos
do próprio capturar.sh que está no cliente, e o .pcapng que está hoje na pasta.
Botões: rodar no cliente, como root, `bash capturar.sh <nome>` (o mesmo script das
capturas entregues) e trazer o .pcapng gerado para baixar e abrir no Wireshark.
A captura DHCP solta e pede o IP de novo, então roda desanexada (ver
nucleo._rodar_desanexado): a sessão SSH cairia junto com a rede do cliente.
"""

import re
import shlex

from nucleo import Acao, Baixar, Comando, ip_cliente, q, rodar

TITULO = "Capturas"
ORDEM = 80
VM = "cliente"

PASTA = "/home/aluno/cardeal/wireshark"            # cópia do repositório no cliente
SCRIPT = f"{PASTA}/capturar.sh"

ARQUIVOS = [
    ("cliente", SCRIPT, "wireshark/capturar.sh"),
]

CAPTURAS = ("dhcp", "dns", "http", "email")
SEPARADOR = "==painel-arquivos=="


def _ler_capturar(texto):
    """Lê do capturar.sh, para cada cenário, o filtro de captura, o gatilho e o filtro
    de exibição do resumo (as linhas `dns) capturar dns "port 53" g_dns "dns" ;;`)."""
    simples, listas, corpos, cenarios = {}, {}, {}, {}
    linhas = texto.splitlines()
    for i, linha in enumerate(linhas):
        m = re.match(r"([A-Z_]+)=([^\s\"'$`()]+)(\s|$)", linha)          # IF=enp0s3
        if m:
            simples[m.group(1)] = m.group(2)
            continue
        m = re.match(r"([A-Z_]+)=\((.*)\)\s*(#.*)?$", linha)             # DHC=(-pf ... -lf ...)
        if m:
            listas[m.group(1)] = m.group(2)
            continue
        m = re.match(r"(g_\w+)\(\)\s*\{(.*)\}\s*$", linha)               # g_dns() { dig ...; }
        if m:
            corpos[m.group(1)] = [m.group(2).strip().rstrip(";").strip()]
            continue
        m = re.match(r"(g_\w+)\(\)\s*\{\s*$", linha)                      # g_email() { ... }
        if m:
            corpo = []
            for prox in linhas[i + 1:]:
                if prox.startswith("}"):
                    break
                if not prox.strip().startswith("#"):
                    corpo.append(prox[2:] if prox.startswith("  ") else prox)
            corpos[m.group(1)] = corpo
            continue
        m = re.match(r"\s*(\w+)\)\s+capturar\s+(.*?)\s*;;\s*$", linha)
        if m:
            try:
                partes = shlex.split(m.group(2))
            except ValueError:
                continue
            if len(partes) == 4:
                cenarios[m.group(1)] = partes

    # Troca as variáveis pelo valor escrito no script, para o gatilho ficar legível:
    # "${DHC[@]}" vira a lista, "$IF" vira enp0s3.
    def valor(nome, original):
        return simples.get(nome, original)

    def expandir(s):
        return re.sub(r"\$\{(\w+)\}|\$(\w+)", lambda m: valor(m.group(1) or m.group(2), m.group(0)), s)

    for nome, conteudo in listas.items():
        try:
            listas[nome] = " ".join(shlex.split(expandir(conteudo)))
        except ValueError:
            pass

    def expandir_gatilho(s):
        s = re.sub(r'"\$\{(\w+)\[@\]\}"', lambda m: listas.get(m.group(1), m.group(0)), s)
        s = re.sub(r'"\$\{(\w+)\}"|"\$(\w+)"',
                   lambda m: valor(m.group(1) or m.group(2), m.group(0)), s)
        return expandir(s)

    resultado = {}
    for nome, (_, filtro, gatilho, exibir) in cenarios.items():
        resultado[nome] = {
            "filtro": filtro,
            "funcao": gatilho,
            "gatilho": "\n".join(expandir_gatilho(l) for l in corpos.get(gatilho, [])),
            "exibir": exibir,
        }
    return resultado


def estado():
    ip = ip_cliente(usar_cache=False)
    vazio = [{"nome": n} for n in CAPTURAS]
    if not ip:
        return {"aviso": "o cliente não tem lease ativo no DHCP (a VM 4 está ligada?)", "capturas": vazio}
    cmd = (f"cat {q(SCRIPT)} || exit 1; echo {q(SEPARADOR)}; "
           f"find {q(PASTA)} -maxdepth 1 -name '*.pcapng' -printf '%f|%s|%Td/%Tm/%TY %TH:%TM\\n'")
    codigo, saida = rodar("cliente", cmd, timeout=15)
    if codigo != 0:
        return {"aviso": f"não consegui ler {SCRIPT} no cliente: {saida.strip()}", "capturas": vazio}
    script, _, lista = saida.partition(SEPARADOR + "\n")
    cenarios = _ler_capturar(script)
    arquivos = {}
    for linha in lista.splitlines():
        partes = linha.split("|")
        if len(partes) == 3:                            # nome|tamanho|data
            arquivos[partes[0]] = {"tamanho": int(partes[1]) if partes[1].isdigit() else 0,
                                   "data": partes[2]}
    capturas = []
    for nome in CAPTURAS:
        c = {"nome": nome, "arquivo": arquivos.get(f"{nome}.pcapng")}
        c.update(cenarios.get(nome, {}))
        capturas.append(c)
    return {"cliente": ip, "pasta": PASTA, "capturas": capturas}


def _capturar(nome):
    def passos(_):
        return [
            # Como root, do jeito do README: cd wireshark && sudo bash capturar.sh <nome>.
            # O script grava <nome>.pcapng na própria pasta (wireshark/ no cliente).
            Comando("cliente", f"cd {PASTA} && bash capturar.sh {nome}", timeout=120,
                    desanexado=(nome == "dhcp")),
            # Com sudo, o próprio script passa o arquivo para quem chamou (SUDO_USER); aqui ele
            # roda como root direto, então o painel faz o mesmo: a captura volta a ser do aluno.
            Comando("cliente", f"chown aluno: {PASTA}/{nome}.pcapng"),
            Baixar("cliente", f"{PASTA}/{nome}.pcapng", f"{nome}.pcapng"),
        ]
    return passos


ACOES = {
    "dhcp": Acao("Capturar DHCP", _capturar("dhcp"),
                 descricao="Roda capturar.sh dhcp no cliente: com o tshark ligado nas portas 67 e 68, "
                           "o cliente solta o IP e pede de novo (dhclient). Ele fica uns 10 s sem rede."),
    "dns": Acao("Capturar DNS", _capturar("dns"),
                descricao="Roda capturar.sh dns no cliente: tshark na porta 53 enquanto o dig "
                          "consulta www.cardeal.local."),
    "http": Acao("Capturar HTTP", _capturar("http"),
                 descricao="Roda capturar.sh http no cliente: tshark na porta 80 do srv-app enquanto "
                           "o curl abre http://www.cardeal.local/."),
    "email": Acao("Capturar e-mail", _capturar("email"),
                  descricao="Roda capturar.sh email no cliente: tshark no tráfego com o srv-mail "
                            "enquanto o swaks envia de alice para bob e o nc lê a mensagem por IMAP."),
}
