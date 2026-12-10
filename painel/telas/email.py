"""Tela "E-mail": Postfix (SMTP, TCP 25) e Dovecot (IMAP 143, POP3 110) no srv-mail.

Configuração mostrada: os parâmetros que o email/setup-postfix.sh grava no main.cf
(lidos com postconf -n) e o email/etc/dovecot/local.conf (valores em uso pelo doveconf).
Botões, todos rodando no cliente como o usuário aluno (os testes 16 a 18 do testar.sh
também rodam sem root):
  enviar  swaks para mail.cardeal.local (teste 16)
  caixa   IMAP com nc: LOGIN, SELECT INBOX, FETCH dos cabeçalhos (teste 17)
  abrir   IMAP com nc: FETCH n BODY[] (a mensagem inteira, como na captura email.pcapng)
  pop3    POP3 com nc: USER, PASS, STAT, QUIT (teste 18)
"""

import re

from nucleo import Acao, Comando, escolha, ip_cliente, q, rodar, rodar_ok, texto

TITULO = "E-mail"
ORDEM = 60
VM = "srv-mail"

ARQUIVOS = [
    ("srv-mail", "/etc/postfix/main.cf", "não versionado: o email/setup-postfix.sh grava com postconf -e"),
    ("srv-mail", "/etc/dovecot/local.conf", "email/etc/dovecot/local.conf"),
    ("srv-mail", "/etc/network/interfaces", "email/etc/network/interfaces"),
    ("srv-mail", "/etc/resolv.conf", "email/etc/resolv.conf"),
]

USUARIOS = ("alice", "bob")
SENHA = "cardeal123"            # senha de laboratório (README da raiz), a mesma do testar.sh
SERVIDOR = "mail.cardeal.local"
QUEM = "aluno"                  # usuário comum do cliente: o funcionário usando a rede

# Os parâmetros que o email/setup-postfix.sh grava com postconf -e, na mesma ordem:
# (campo, valor que o setup grava, o que faz).
POSTFIX = [
    ("myhostname", "mail.cardeal.local",
     "Nome do servidor. Aparece no banner 220 e no cabeçalho Received. É o nome que o DNS do gw "
     "resolve para 192.168.10.3 e o alvo do registro MX de cardeal.local."),
    ("mydomain", "cardeal.local",
     "Domínio de e-mail da empresa. Os outros campos usam $mydomain."),
    ("myorigin", "$mydomain",
     "Domínio posto no remetente de mensagens criadas no próprio servidor: root vira "
     "root@cardeal.local."),
    ("mydestination", "$myhostname, $mydomain, localhost.$mydomain, localhost",
     "Domínios entregues aqui, numa caixa local (\"a mensagem é para mim?\"). Por isso "
     "bob@cardeal.local vai para o ~/Maildir do bob, sem repasse."),
    ("inet_interfaces", "all",
     "Em quais interfaces o Postfix escuta a TCP 25. Com all, escuta também na LAN, e o "
     "cliente alcança 192.168.10.3:25."),
    ("inet_protocols", "ipv4",
     "Só IPv4, como o resto da rede (192.168.10.0/24)."),
    ("mynetworks", "127.0.0.0/8, 192.168.10.0/24",
     "Redes confiáveis: quem pode usar o servidor para enviar a qualquer destino. É a LAN "
     "inteira, onde estão o cliente e as outras VMs."),
    ("relayhost", "",
     "Vazio: não repassa para outro servidor (smarthost). Uma mensagem para fora iria direto "
     "ao MX do destino."),
    ("home_mailbox", "Maildir/",
     "Onde entregar, dentro da home do usuário: ~/Maildir/, um arquivo por mensagem (a barra "
     "final escolhe o formato Maildir). O Dovecot lê o mesmo lugar (mail_location)."),
    ("smtpd_banner", "$myhostname ESMTP",
     "Saudação 220 que o servidor manda primeiro, ao aceitar a conexão. Sem a versão do "
     "software."),
    ("smtpd_tls_security_level", "none",
     "Sem STARTTLS: o diálogo SMTP vai em texto puro, legível na captura email.pcapng. Só "
     "aceitável no laboratório."),
    ("smtpd_relay_restrictions", "permit_mynetworks, reject_unauth_destination",
     "Quem pode repassar: quem está em mynetworks pode; quem vem de fora só entrega para os "
     "domínios de mydestination. Impede o open relay."),
    ("mailbox_size_limit", "0",
     "Sem limite de tamanho para a entrega local (o padrão é 50 MB)."),
]

# O que cada linha do email/etc/dovecot/local.conf faz.
DOVECOT = {
    "protocols": "Serviços oferecidos: IMAP na TCP 143 e POP3 na TCP 110.",
    "listen": "Escuta em todas as interfaces IPv4, inclusive na LAN (192.168.10.3).",
    "mail_location": "Onde ficam as mensagens: o mesmo ~/Maildir em que o Postfix entrega "
                     "(home_mailbox = Maildir/). Se não bater, o SELECT INBOX mostra 0 EXISTS.",
    "ssl": "Sem TLS: a sessão IMAP/POP3 vai em texto puro. Na captura aparece até "
           "a1 LOGIN bob cardeal123.",
    "disable_plaintext_auth": "Aceita senha em texto puro numa conexão sem TLS. Com o padrão "
                              "(yes), o Dovecot recusaria o LOGIN.",
    "auth_mechanisms": "Mecanismos de login aceitos: PLAIN e LOGIN, com a senha só codificada. "
                       "O LOGIN do IMAP e o USER/PASS do POP3 entram como PLAIN "
                       "(method=PLAIN no registro).",
    "pop3_uidl_format": "Identificador de cada mensagem no POP3 (comando UIDL), feito do UID e "
                        "do UIDVALIDITY. É o formato recomendado.",
}
# Autenticação: o setup não muda, vem do Debian (conf.d/10-auth.conf e auth-system.conf.ext).
DOVECOT_DEBIAN = {
    "passdb": "Confere a senha pelo PAM: vale a senha do Linux, que o setup define com chpasswd.",
    "userdb": "Acha o usuário no /etc/passwd: a home dele dá o caminho do ~/Maildir.",
}

# O registro do srv-mail. No Debian 12 o Postfix roda na unidade postfix@- (a postfix.service
# só dispara a instância), por isso journalctl -u postfix fica vazio (ver email/README.md).
# As conexões do gw (192.168.10.1) que abrem e fecham sem comando são o teste de porta da
# tela Rede (nc -z): ficam de fora.
REGISTRO = (
    "journalctl -u postfix@- -u dovecot -n 2000 --no-pager -o short"
    " | grep -E 'connect from|client=|from=<|to=<|imap-login|pop3-login|imap\\(|pop3\\('"
    " | grep -v -E '\\[192\\.168\\.10\\.1\\]|rip=192\\.168\\.10\\.1,'"
    " | tail -n 150"
)
MOSTRAR = 30                    # linhas do registro na tela (as outras só servem para juntar as entregas)

# Tudo o que a tela lê do srv-mail, numa conexão SSH só (cada parte começa com "### nome").
LER_SRV_MAIL = f"""
echo '### servicos'; for s in postfix@- dovecot; do echo "$s $(systemctl is-active $s)"; done
echo '### portas'; ss -ltnp | grep -E ':(25|143|110)\\b'
echo '### postconf'; postconf -n
echo '### local.conf'; cat /etc/dovecot/local.conf
echo '### doveconf'; doveconf $(grep -oE '^[a-z0-9_]+' /etc/dovecot/local.conf)
echo '### doveconf -n'; doveconf -n 2>/dev/null
echo '### caixas'
for u in {' '.join(USUARIOS)}; do
  echo "$u $(ls /home/$u/Maildir/new 2>/dev/null | wc -l) $(ls /home/$u/Maildir/cur 2>/dev/null | wc -l)"
done
echo '### registro'; {REGISTRO}
"""

DNS_MX = "dig +short +time=2 +tries=1 MX cardeal.local @192.168.10.1"
DNS_A = "dig +short +time=2 +tries=1 mail.cardeal.local @192.168.10.1"


# ---------------------------------------------------------------- estado

def _partes(saida):
    partes, atual = {}, None
    for linha in saida.split("\n"):
        if linha.startswith("### "):
            atual = linha[4:].strip()
            partes[atual] = []
        elif atual:
            partes[atual].append(linha)
    return {k: "\n".join(v).strip() for k, v in partes.items()}


def _chave_valor(texto_conf):
    """Linhas "campo = valor" (sem comentários) de um arquivo de configuração."""
    pares = {}
    for linha in texto_conf.split("\n"):
        m = re.match(r"([a-z0-9_]+)\s*=\s*(.*?)\s*$", linha)
        if m:
            pares[m.group(1)] = m.group(2)
    return pares


def _entregas(linhas):
    """Junta as linhas do Postfix de cada mensagem (pela fila: smtpd, qmgr, local)."""
    por_fila, ordem = {}, []
    for linha in linhas:
        m = re.match(r"(\w{3} +\d+ [\d:]+) \S+ postfix/(\w+)\[\d+\]: ([0-9A-F]{5,}): (.*)", linha)
        if not m:
            continue
        hora, _, fila, resto = m.groups()
        if fila not in por_fila:
            por_fila[fila] = {"fila": fila, "hora": hora, "origem": "", "de": "", "para": []}
            ordem.append(fila)
        e = por_fila[fila]
        if resto.startswith("client="):
            c = re.search(r"\[([\d.]+)\]", resto)
            e["origem"] = c.group(1) if c else resto[len("client="):]
        elif resto.startswith("from=<"):
            e["de"] = re.match(r"from=<([^>]*)>", resto).group(1)
        elif resto.startswith("to=<"):
            p = re.match(r"to=<([^>]*)>.*status=(\w+) ?(.*)", resto)
            if p:
                e["para"].append({"para": p.group(1), "status": p.group(2), "detalhe": p.group(3),
                                  "hora": hora})
    return [por_fila[f] for f in reversed(ordem) if por_fila[f]["para"]][:10]


def estado():
    codigo, saida = rodar("srv-mail", LER_SRV_MAIL, timeout=20)
    p = _partes(saida)
    if "servicos" not in p:
        return {"erro": (saida.strip() or f"código {codigo}") + " (o srv-mail está ligado?)"}

    servicos = dict(l.split(" ", 1) for l in p["servicos"].split("\n") if " " in l)
    portas = {porta: bool(re.search(rf":{porta}\s", p.get("portas", "") + " ")) for porta in (25, 143, 110)}

    em_uso = _chave_valor(p.get("postconf", ""))
    nossos = {campo for campo, _, _ in POSTFIX}
    postfix = [{"campo": c, "valor": em_uso.get(c), "setup": v, "explica": e} for c, v, e in POSTFIX]
    outros = "\n".join(l for l in p.get("postconf", "").split("\n")
                       if l.split("=", 1)[0].strip() not in nossos)

    no_arquivo = _chave_valor(p.get("local.conf", ""))
    efetivo = _chave_valor(p.get("doveconf", ""))
    dovecot = [{"campo": c, "arquivo": v, "valor": efetivo.get(c), "explica": DOVECOT.get(c, "")}
               for c, v in no_arquivo.items()]
    completo = p.get("doveconf -n", "")
    for secao, explica in DOVECOT_DEBIAN.items():
        m = re.search(secao + r" \{\s*driver = (\S+)", completo)
        dovecot.append({"campo": f"{secao} {{ driver }}", "arquivo": None,
                        "valor": m.group(1) if m else None, "explica": explica + " Padrão do Debian."})

    caixas = []
    for linha in p.get("caixas", "").split("\n"):
        partes = linha.split()
        if len(partes) == 3:
            caixas.append({"usuario": partes[0], "new": int(partes[1]), "cur": int(partes[2])})

    registro = [l for l in p.get("registro", "").split("\n") if l.strip()]
    return {
        "servicos": servicos,
        "portas": portas,
        "ss": p.get("portas", ""),
        "dns": {"mx": rodar_ok("gw", DNS_MX).strip(), "a": rodar_ok("gw", DNS_A).strip(),
                "cmd_mx": DNS_MX, "cmd_a": DNS_A},
        "cliente": ip_cliente(usar_cache=False) or "",
        "postfix": postfix,
        "postfix_outros": outros,
        "dovecot": dovecot,
        "doveconf_n": completo,
        "caixas": caixas,
        "registro": "\n".join(registro[-MOSTRAR:]),
        "registro_cmd": REGISTRO,
        "registro_mostradas": min(MOSTRAR, len(registro)),
        "entregas": _entregas(registro),
    }


# ---------------------------------------------------------------- validadores desta tela

def _linha(maximo):
    """Validador: texto de uma linha só (o assunto vira um cabeçalho da mensagem)."""
    base = texto(maximo)

    def validar(valor):
        valor = base(valor).strip()
        if "\n" in valor or "\t" in valor:
            raise ValueError("use uma linha só")
        if not valor:
            raise ValueError("não pode ficar vazio")
        return valor
    return validar


def _corpo(valor):
    """Validador do texto da mensagem.

    O swaks lê o --body de um arquivo se ele começar com @, da entrada padrão se for "-",
    e (comportamento antigo) de um arquivo se o texto for um caminho que existe.
    """
    valor = texto(2000)(valor).strip()
    if not valor:
        raise ValueError("não pode ficar vazio")
    if valor.startswith(("@", "-")):
        raise ValueError("não pode começar com @ ou - (o swaks leria um arquivo)")
    if not re.search(r"\s", valor) and "/" in valor:
        raise ValueError("parece um caminho de arquivo (o swaks mandaria o conteúdo do arquivo)")
    return valor


def _numero(valor):
    """Validador: número de mensagem no IMAP (1, 2, 3...)."""
    valor = valor.strip()
    if not re.fullmatch(r"[1-9][0-9]{0,5}", valor):
        raise ValueError("use o número da mensagem (1, 2, 3...)")
    return valor


# ---------------------------------------------------------------- ações (no cliente)

def _imap(usuario, pedido):
    # Mesmo padrão do teste 17: o "sleep 2" mantém a entrada do nc aberta até o Dovecot responder.
    comandos = f"a1 LOGIN {usuario} {SENHA}\\r\\na2 SELECT INBOX\\r\\na3 {pedido}\\r\\na4 LOGOUT\\r\\n"
    return f"(printf {q(comandos)}; sleep 2) | nc -q 1 {SERVIDOR} 143"


def _enviar(p):
    # Teste 16: swaks de alice para bob, com o assunto e o texto escolhidos na tela.
    return [Comando("cliente",
                    f"swaks --to {q(p['para'] + '@cardeal.local')} --from {q(p['de'] + '@cardeal.local')} "
                    f"--server {SERVIDOR} --header {q('Subject: ' + p['assunto'])} --body {q(p['texto'])}",
                    usuario=QUEM)]


def _caixa(p):
    return [Comando("cliente", _imap(p["usuario"], "FETCH 1:* (BODY[HEADER.FIELDS (FROM SUBJECT DATE)])"),
                    usuario=QUEM)]


def _abrir(p):
    return [Comando("cliente", _imap(p["usuario"], f"FETCH {p['n']} BODY[]"), usuario=QUEM)]


def _pop3(p):
    # Teste 18, igual: USER, PASS, STAT (quantas mensagens e quantos bytes) e QUIT.
    comandos = f"USER {p['usuario']}\\r\\nPASS {SENHA}\\r\\nSTAT\\r\\nQUIT\\r\\n"
    return [Comando("cliente", f"(printf {q(comandos)}; sleep 2) | nc -q 1 {SERVIDOR} 110", usuario=QUEM)]


ACOES = {
    "enviar": Acao("Enviar", _enviar,
                   params={"de": escolha(*USUARIOS), "para": escolha(*USUARIOS),
                           "assunto": _linha(150), "texto": _corpo},
                   descricao="swaks no cliente, para mail.cardeal.local na TCP 25 (teste 16 do testar.sh)."),
    "caixa": Acao("Ler a caixa de entrada", _caixa, params={"usuario": escolha(*USUARIOS)},
                  descricao="IMAP na TCP 143 com nc, do cliente: LOGIN, SELECT INBOX e os cabeçalhos "
                            "From, Subject e Date de cada mensagem (teste 17)."),
    "abrir": Acao("Abrir", _abrir, params={"usuario": escolha(*USUARIOS), "n": _numero},
                  descricao="IMAP com nc, do cliente: FETCH n BODY[] traz a mensagem inteira, "
                            "como na captura email.pcapng."),
    "pop3": Acao("Consultar por POP3", _pop3, params={"usuario": escolha(*USUARIOS)},
                 descricao="POP3 na TCP 110 com nc, do cliente: USER, PASS, STAT e QUIT (teste 18)."),
}
