"""Tela "Site": o Apache do srv-app publicando http://www.cardeal.local.

Configuração mostrada: web/etc/apache2/ (cardeal.conf e servername.conf) e a página
web/var/www/cardeal/index.html, lidas do srv-app na hora, com os VirtualHosts ativos,
o que está em sites-enabled e os últimos acessos do log do site.
Botões: o cliente pede a página (curl, como no "Como testar" do web/README.md), o
teste 12 do relatorio/testar.sh, com o mesmo comando, e um site de fora da rede, digitado
na tela, que o cliente alcança pelo NAT do gw (como o teste 6, que pede https://example.com).
"""

import re

from nucleo import Acao, Comando, escolha, ip_cliente, q, rodar

TITULO = "Site"
ORDEM = 40
VM = "srv-app"

ARQUIVOS = [
    ("srv-app", "/etc/apache2/sites-available/cardeal.conf", "web/etc/apache2/sites-available/cardeal.conf"),
    ("srv-app", "/etc/apache2/conf-available/servername.conf", "web/etc/apache2/conf-available/servername.conf"),
    ("srv-app", "/var/www/cardeal/index.html", "web/var/www/cardeal/index.html"),
]

# Log de acessos do site: o CustomLog do cardeal.conf (${APACHE_LOG_DIR} = /var/log/apache2).
LOG = "/var/log/apache2/cardeal-access.log"
ULTIMOS = 15                    # quantas linhas do log a tela mostra

# Endereços que o cliente pode pedir, todos do web/README.md: (endereço, o que mostra).
ENDERECOS = [
    ("http://www.cardeal.local/", "pelo nome: o Host bate com o ServerName"),
    ("http://192.168.10.2/", "pelo IP: o Host não bate com nenhum ServerName"),
    ("http://www.cardeal.local/naoexiste", "página que não existe (404)"),
]

# O que cada site de sites-available é (o setup-apache.sh ativa um e desativa o outro).
SITES = {
    "000-default.conf": "Site padrão do Debian (a página \"It works!\"). Desativado pelo "
                        "setup-apache.sh com a2dissite 000-default.",
    "cardeal.conf": "O site da Cardeal. Ativado pelo setup-apache.sh com a2ensite cardeal.",
    "default-ssl.conf": "Exemplo de HTTPS que vem com o Debian. Já vem desativado; não usamos HTTPS.",
}

# Diretivas do cardeal.conf e o que cada uma faz (os comentários do próprio arquivo).
DIRETIVAS = {
    "<VirtualHost>": "Um VirtualHost é um site. *:80 = qualquer IP da VM, porta TCP 80 (HTTP).",
    "ServerName": "O Apache compara este nome com o cabeçalho Host: da requisição para escolher "
                  "o site (VirtualHost por nome).",
    "ServerAdmin": "Contato do administrador do site.",
    "DocumentRoot": "Pasta de onde saem os arquivos: http://www.cardeal.local/ vira "
                    "/var/www/cardeal/index.html.",
    "<Directory>": "Regras para essa pasta (as três linhas abaixo).",
    "Options": "-Indexes: pasta sem index.html não vira listagem de arquivos.",
    "AllowOverride": "None: ignora arquivos .htaccess.",
    "Require": "all granted: qualquer cliente pode ler.",
    "ErrorLog": "Log de erros só deste site.",
    "CustomLog": "Log de acessos só deste site, no formato combined. É a tabela "
                 "\"Últimos acessos\" desta tela.",
}

# Quem é cada IP que aparece no log (o do cliente vem do DHCP, na hora).
ORIGENS = {"192.168.10.1": "gw", "192.168.10.2": "srv-app", "192.168.10.3": "srv-mail",
           "127.0.0.1": "srv-app (ele mesmo)"}

# Formato combined: IP - usuário [data] "requisição" código bytes "origem" "programa"
LINHA_LOG = re.compile(r'(\S+) \S+ \S+ \[([^\]]+)\] "([^"]*)" (\d{3}) (\S+) "[^"]*" "([^"]*)"')
MESES = {m: f"{i:02d}" for i, m in enumerate(
    "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(), start=1)}


def _ler(vm, comandos):
    """Roda vários comandos de leitura numa conexão SSH só (cada conexão leva ~0,5 s).

    comandos: {chave: comando}. Devolve ({chave: {"comando", "saida"}}, erro).
    Cada saída já vem com o stderr junto, como no terminal.
    """
    marca = "=====painel:"
    script = "\n".join(f"echo {marca}{chave}; {{ {cmd}; }} 2>&1" for chave, cmd in comandos.items())
    _, saida = rodar(vm, script, timeout=20)
    blocos = {chave: {"comando": cmd, "saida": ""} for chave, cmd in comandos.items()}
    atual, antes = None, []
    for linha in saida.split("\n"):
        if linha.startswith(marca):
            atual = linha[len(marca):]
        elif atual:
            blocos[atual]["saida"] += linha + "\n"
        else:
            antes.append(linha)
    for b in blocos.values():
        b["saida"] = b["saida"].rstrip()
    erro = "" if atual else ("\n".join(antes).strip() or f"sem resposta do {vm}")
    return blocos, erro


def _diretivas(conf):
    """Linhas de configuração do cardeal.conf (sem comentários), com a explicação."""
    lista = []
    for linha in conf.split("\n"):
        linha = linha.strip()
        if not linha or linha.startswith("#") or linha.startswith("</"):
            continue
        m = re.fullmatch(r"<(\w+)\s+([^>]*)>", linha)
        nome, valor = (f"<{m.group(1)}>", m.group(2)) if m else (linha.split(None, 1) + [""])[:2]
        lista.append({"diretiva": nome, "valor": valor, "explicacao": DIRETIVAS.get(nome, "")})
    return lista


def _acessos(log, cliente):
    """Linhas do log no formato combined, já separadas em colunas."""
    origens = dict(ORIGENS)
    if cliente:
        origens[cliente] = "cliente"
    lista = []
    for linha in log.split("\n"):
        m = LINHA_LOG.match(linha)
        if not m:
            continue
        ip, data, requisicao, codigo, tamanho, programa = m.groups()
        # 09/Dec/2026:17:16:18 -0300  ->  09/12/2026 17:16:18
        d = re.match(r"(\d+)/(\w+)/(\d+):(\S+)", data)
        quando = f"{d.group(1)}/{MESES.get(d.group(2), d.group(2))}/{d.group(3)} {d.group(4)}" if d else data
        lista.append({"linha": linha, "quando": quando, "ip": ip, "origem": origens.get(ip, ""),
                      "requisicao": requisicao, "codigo": codigo, "bytes": tamanho, "programa": programa})
    return lista


def estado():
    blocos, erro = _ler("srv-app", {
        "servico": "systemctl is-active apache2",
        "configtest": "apache2ctl configtest",
        "porta": "ss -ltnp | grep -E ':80\\b'",
        "vhosts": "apache2ctl -S",
        "disponiveis": "ls /etc/apache2/sites-available/",
        "ativos": "ls -l /etc/apache2/sites-enabled/",
        "conf": "cat /etc/apache2/sites-available/cardeal.conf",
        "log": f"tail -n {ULTIMOS} {LOG}",
    })
    # sites-enabled/ só tem links: "cardeal.conf -> ../sites-available/cardeal.conf"
    ativos = {l.split(" -> ")[0].split()[-1] for l in blocos["ativos"]["saida"].split("\n") if " -> " in l}
    cliente = ip_cliente(usar_cache=False) or ""
    return {
        "erro": erro,
        "blocos": blocos,
        "ip_cliente": cliente,
        "log": LOG,
        "enderecos": [{"endereco": e, "rotulo": r} for e, r in ENDERECOS],
        "sites": [{"nome": s, "ativo": s in ativos, "explicacao": SITES.get(s, "")}
                  for s in blocos["disponiveis"]["saida"].split() if s.endswith(".conf")],
        "diretivas": _diretivas(blocos["conf"]["saida"]),
        "acessos": _acessos(blocos["log"]["saida"], cliente),
    }


def _pedir_pagina(p):
    # O pedido do "Como testar" do web/README.md (curl -v), com o -s do teste 12 para
    # não misturar a barra de progresso. O -v mostra o que foi e o que voltou.
    return [Comando("cliente", f"curl -sv --max-time 10 {q(p['endereco'])} 2>&1")]


# Campo livre: http(s)://nome[:porta][/caminho]. Só esses caracteres, para o endereço não
# virar outra coisa no curl (ex.: file://, ou {a,b} e [1-9], que o curl expande).
URL_LIVRE = re.compile(r"https?://([A-Za-z0-9](?:[A-Za-z0-9.-]{0,250}[A-Za-z0-9])?)(?::\d{1,5})?"
                       r"(?:/[A-Za-z0-9._~/%?=&+-]*)?")


def _endereco_livre(valor):
    """Validador do campo livre. Só o nome (www.ufpel.edu.br) vira https://www.ufpel.edu.br."""
    valor = valor.strip()
    if not re.match(r"https?://", valor):
        valor = "https://" + valor
    if len(valor) > 200 or not URL_LIVRE.fullmatch(valor):
        raise ValueError("use um endereço como www.ufpel.edu.br ou https://www.ufpel.edu.br/")
    return valor


def _pedir_fora(p):
    url = p["endereco"]
    nome = URL_LIVRE.fullmatch(url).group(1)
    # 1. O nome: o cliente pergunta ao DNS do gw, que repassa aos forwarders (teste 11).
    # 2. A página: um GET normal, como o de um navegador, mas só com os cabeçalhos da resposta
    #    (-D -) e sem o corpo (-o /dev/null); no fim, o IP de fora em que o cliente conectou.
    fim = "(conectou em %{remote_ip}, porta %{remote_port})\\n"     # o \n o próprio curl troca
    return [Comando("cliente", f"dig +short {q(nome)}"),
            Comando("cliente", f"curl -s -o /dev/null -D - --max-time 10 -w {q(fim)} {q(url)}")]


def _teste_12(_):
    # O mesmo comando do teste 12 (http) do relatorio/testar.sh, rodado no cliente.
    return [Comando("cliente", "curl -sv --max-time 10 http://www.cardeal.local/ 2>&1 | head -40")]


ACOES = {
    "pagina": Acao("Pedir a página", _pedir_pagina, {"endereco": escolha(*(e for e, _ in ENDERECOS))},
                   descricao="O cliente faz a requisição HTTP com o curl; a tela mostra os cabeçalhos "
                             "e a página recebida."),
    "teste12": Acao("Rodar o teste 12 (http)", _teste_12,
                    descricao="O mesmo comando do testar.sh; o esperado é \"< HTTP/1.1 200 OK\"."),
    "fora": Acao("Pedir pelo NAT", _pedir_fora, {"endereco": _endereco_livre},
                 descricao="O cliente resolve o nome no DNS do gw e pede a página com o curl; "
                           "o pedido sai para a internet pelo NAT do gw."),
}
