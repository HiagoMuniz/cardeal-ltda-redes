"""Tela "Arquivos": o Samba do srv-app e a pasta compartilhada producao.

Configuração mostrada: web/etc/samba/smb.conf ([global] e [producao]), lida do srv-app
na hora, a pasta /srv/samba/producao (dono, grupo e setgid), as sessões abertas
(smbstatus) e quem pode entrar (grupo cardeal e banco de senhas do Samba).
Botões: smbclient no cliente, com os mesmos comandos dos testes 13 a 15 do
relatorio/testar.sh e o da senha errada do web/README.md.
"""

import re

from nucleo import Acao, Comando, escolha, nome_arquivo, q, rodar, texto

TITULO = "Arquivos"
ORDEM = 50
VM = "srv-app"

ARQUIVOS = [("srv-app", "/etc/samba/smb.conf", "web/etc/samba/smb.conf")]

PASTA = "/srv/samba/producao"                        # o path do [producao] (setup-samba.sh)
COMPARTILHAMENTO = "//arquivos.cardeal.local/producao"
SENHA = "cardeal123"                                 # senha de laboratório (README da raiz)
USUARIOS = ("alice", "bob")
TEMP = "/tmp/painel-smb.txt"                         # cópia do arquivo no cliente (get/put)

# O que cada campo do smb.conf faz (os comentários do próprio arquivo).
CAMPOS = {
    # [global]
    "workgroup": "Nome do grupo de trabalho Windows. Só aparece na listagem.",
    "server string": "Descrição do servidor, que aparece na listagem.",
    "server role": "standalone server: servidor isolado, sem domínio (Active Directory).",
    "security": "user: cada um entra com o próprio nome e a senha do banco do Samba (smbpasswd).",
    "map to guest": "never: senha errada ou usuário inexistente é recusado; nunca vira convidado.",
    "restrict anonymous": "2: sessão anônima (sem usuário) não consegue nem listar os compartilhamentos.",
    "hosts allow": "Só a própria máquina (127.) e a LAN da Cardeal (192.168.10.) podem conectar.",
    "hosts deny": "ALL: qualquer outro endereço é recusado antes mesmo do login.",
    "disable netbios": "yes: desliga o NetBIOS (UDP 137/138, TCP 139), que é legado e encheria as "
                       "capturas de broadcast.",
    "smb ports": "445: só SMB direto sobre TCP, na porta 445.",
    "load printers": "no: sem impressoras.",
    "printing": "bsd, com o printcap vazio: nenhuma impressora (evita erros de CUPS no log).",
    "printcap name": "/dev/null: lista de impressoras vazia.",
    "disable spoolss": "yes: desliga o serviço de impressão do Windows (spoolss).",
    "log file": "Um log por máquina cliente (%m = nome da máquina).",
    "max log size": "Tamanho máximo de cada log, em KB, antes de ser trocado.",
    "logging": "file: o log vai para arquivo.",
    # [producao]
    "comment": "Descrição que aparece na listagem.",
    "path": "A pasta do srv-app que é compartilhada.",
    "valid users": "@cardeal: só membros do grupo Linux cardeal (o @ indica grupo).",
    "read only": "no: pode gravar (criar, editar e apagar).",
    "browseable": "yes: aparece na listagem dos compartilhamentos (smbclient -L).",
    "create mask": "0660: permissões máximas de arquivo criado pelo SMB: rw para dono e grupo, "
                   "nada para os outros.",
    "force create mode": "0660: esses bits ficam sempre ligados nos arquivos novos.",
    "directory mask": "2770: pastas novas com rwx para dono e grupo, nada para os outros, "
                      "e o setgid (o 2).",
    "force directory mode": "2770: esses bits ficam sempre ligados nas pastas novas.",
}

# Linha de sessão no smbstatus: PID, usuário, grupo e o IP da máquina.
SESSAO = re.compile(r"^\d+\s+\S+\s+\S+\s+\d+\.\d+\.\d+\.\d+", re.M)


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


def _secoes(conf):
    """smb.conf em {seção: [{campo, valor, explicacao}]}, sem os comentários."""
    secoes, atual = {}, None
    for linha in conf.split("\n"):
        linha = linha.strip()
        if not linha or linha[0] in "#;":
            continue
        m = re.fullmatch(r"\[(.+)\]", linha)
        if m:
            atual = m.group(1)
            secoes[atual] = []
        elif atual and "=" in linha:
            campo, valor = (x.strip() for x in linha.split("=", 1))
            secoes[atual].append({"campo": campo, "valor": valor,
                                  "explicacao": CAMPOS.get(campo.lower(), "")})
    return secoes


def _pasta(ls):
    """Linhas do ls -la em colunas (a data vem em dois campos: dia e hora)."""
    itens = []
    for linha in ls.split("\n"):
        partes = linha.split(None, 7)
        if len(partes) < 8:
            continue                                   # a linha "total"
        permissoes, _, dono, grupo, tamanho, dia, hora, nome = partes
        if nome != "..":
            itens.append({"permissoes": permissoes, "dono": dono, "grupo": grupo,
                          "tamanho": tamanho, "modificado": f"{dia} {hora}", "nome": nome})
    return itens


def estado():
    blocos, erro = _ler("srv-app", {
        "smbd": "systemctl is-active smbd",
        "nmbd": "systemctl is-active nmbd",
        "porta": "ss -ltnp | grep -E ':445\\b'",
        "testparm": "testparm -s >/dev/null",
        "conf": "cat /etc/samba/smb.conf",
        "stat": f"stat -c '%a %A %U %G' {PASTA}",
        "ls": f"ls -la --time-style='+%d/%m/%Y %H:%M:%S' {PASTA}",
        "sessoes": "smbstatus",
        "grupo": "getent group cardeal",
        "contas": "pdbedit -L",
    })
    grupo = blocos["grupo"]["saida"].split(":")
    return {
        "erro": erro,
        "blocos": blocos,
        "pasta": PASTA,
        "compartilhamento": COMPARTILHAMENTO,
        "usuarios": USUARIOS,
        "secoes": _secoes(blocos["conf"]["saida"]),
        "itens": _pasta(blocos["ls"]["saida"]),
        "n_sessoes": len(SESSAO.findall(blocos["sessoes"]["saida"])),
        "membros": grupo[3].split(",") if len(grupo) > 3 and grupo[3] else [],
        "contas": [l.split(":")[0] for l in blocos["contas"]["saida"].split("\n") if ":" in l],
    }


# ---------------------------------------------------------------- botões (no cliente)

def _smb(usuario, comandos):
    """smbclient como nos testes 13 e 14 do testar.sh: usuário%senha e os comandos do -c.

    O nome do arquivo já passou pelo nome_arquivo (sem espaço, aspas nem ;), e o -c
    inteiro entra no comando com q().
    """
    return f"smbclient {COMPARTILHAMENTO} -U {q(usuario + '%' + SENHA)} -c {q(comandos)}"


def _gravar_texto(texto_da_tela, acrescentar=False):
    """O texto vai para um arquivo temporário do cliente, que depois sobe com put."""
    return Comando("cliente", f"printf '%s\\n' {q(texto_da_tela)} {'>>' if acrescentar else '>'} {TEMP}")


def _criar(p):
    # Teste 13: put de um arquivo do cliente e ls para ver que chegou.
    return [_gravar_texto(p["texto"]),
            Comando("cliente", _smb(p["usuario"], f"put {TEMP} {p['nome']}; ls"))]


def _listar(p):
    return [Comando("cliente", _smb(p["usuario"], "ls"))]


def _ler_arquivo(p):
    # Teste 14 (primeira metade): get para o cliente; depois mostra o conteúdo.
    return [Comando("cliente", _smb(p["usuario"], f"get {p['nome']} {TEMP}")),
            Comando("cliente", f"cat {TEMP}")]


def _acrescentar(p):
    # Teste 14: get, muda a cópia do cliente e put de volta, com o mesmo nome.
    return [Comando("cliente", _smb(p["usuario"], f"get {p['nome']} {TEMP}")),
            _gravar_texto(p["texto"], acrescentar=True),
            Comando("cliente", f"cat {TEMP}"),
            Comando("cliente", _smb(p["usuario"], f"put {TEMP} {p['nome']}"))]


def _apagar(p):
    return [Comando("cliente", _smb(p["usuario"], f"rm {p['nome']}"))]


def _anonimo(_):
    # Teste 15: sem usuário (-N). O certo é falhar.
    return [Comando("cliente", f"smbclient -N {COMPARTILHAMENTO} -c ls", espera_falha=True)]


def _senha_errada(p):
    # Do "Como testar" do web/README.md. O certo é falhar.
    return [Comando("cliente", f"smbclient {COMPARTILHAMENTO} -U {q(p['usuario'] + '%errada')} -c ls",
                    espera_falha=True)]


USUARIO = escolha(*USUARIOS)

ACOES = {
    "criar": Acao("Criar arquivo", _criar, {"usuario": USUARIO, "nome": nome_arquivo, "texto": texto(200)},
                  descricao="Grava o texto num arquivo do cliente e manda para a pasta com put (teste 13)."),
    "listar": Acao("Listar a pasta", _listar, {"usuario": USUARIO},
                   descricao="ls dentro do compartilhamento."),
    "ler": Acao("Ler arquivo", _ler_arquivo, {"usuario": USUARIO, "nome": nome_arquivo},
                descricao="Traz o arquivo com get e mostra o conteúdo (teste 14)."),
    "acrescentar": Acao("Acrescentar uma linha", _acrescentar,
                        {"usuario": USUARIO, "nome": nome_arquivo, "texto": texto(200)},
                        descricao="get, acrescenta a linha na cópia do cliente e put de volta (teste 14). "
                                  "É assim que o bob edita o arquivo da alice."),
    "apagar": Acao("Apagar arquivo", _apagar, {"usuario": USUARIO, "nome": nome_arquivo},
                   descricao="rm dentro do compartilhamento."),
    "anonimo": Acao("Tentar sem usuário (anônimo)", _anonimo,
                    descricao="Teste 15 (smbclient -N): o certo é ser negado."),
    "senha_errada": Acao("Tentar com senha errada", _senha_errada, {"usuario": USUARIO},
                         descricao="Do web/README.md: o certo é NT_STATUS_LOGON_FAILURE."),
}
