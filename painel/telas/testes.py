"""Tela "Testes": o checklist do relatorio/testar.sh (os 18 testes), rodado no cliente.

Mostra: a lista de testes lida do próprio testar.sh que está no cliente (grupo, nome,
comando e o que se espera na saída) e a data da última execução (o RESUMO.md).
Botões: rodar o testar.sh como aluno, igual a rodar à mão; ver o RESUMO.md gerado;
ver o .txt de evidência de um teste.
"""

import re
import shlex

from nucleo import Acao, Comando, ip_cliente, q, rodar

TITULO = "Testes"
ORDEM = 70
VM = "cliente"

PASTA = "/home/aluno/cardeal/relatorio"            # cópia do repositório no cliente
SCRIPT = f"{PASTA}/testar.sh"
EVIDENCIAS = f"{PASTA}/evidencias"
RESUMO = f"{EVIDENCIAS}/RESUMO.md"

ARQUIVOS = [
    ("cliente", SCRIPT, "relatorio/testar.sh"),
]

SEPARADOR = "==painel-resumo=="


def _ler_testes(texto):
    """Lê do testar.sh as variáveis simples (IF=enp0s3), os grupos (# --- DNS ---)
    e as linhas `t nome "regex esperada" "comando"`, na ordem em que rodam."""
    variaveis, testes, grupo = {}, [], ""
    for linha in texto.splitlines():
        m = re.match(r"([A-Z_]+)=([^\s\"'$`]+)(\s|$)", linha)
        if m:
            variaveis[m.group(1)] = m.group(2)
            continue
        m = re.match(r"#\s*---\s*(.*?)\s*-*\s*$", linha)
        if m:
            grupo = m.group(1)
            continue
        if not linha.startswith("t "):
            continue
        try:
            partes = shlex.split(linha[2:], comments=True)
        except ValueError:
            continue
        if len(partes) != 3:
            continue
        nome, esperado, cmd = partes
        testes.append({"n": len(testes) + 1, "grupo": grupo, "nome": nome,
                       "esperado": esperado, "comando": cmd})

    # Troca $IF e $SENHA pelo valor escrito no script, para o comando ficar legível.
    # $TOKEN (criado na hora, com a data) fica como está.
    def expandir(s):
        return re.sub(r"\$\{(\w+)\}|\$(\w+)",
                      lambda m: variaveis.get(m.group(1) or m.group(2), m.group(0)), s)

    for t in testes:
        t["comando"], t["esperado"] = expandir(t["comando"]), expandir(t["esperado"])
    return testes


def estado():
    cmd = (f"cat {q(SCRIPT)} || exit 1; echo {q(SEPARADOR)}; "
           f"head -n1 {q(RESUMO)} 2>/dev/null; "
           f"grep -m1 -oE '[0-9]+/[0-9]+ testes ok' {q(RESUMO)} 2>/dev/null; true")
    ip = ip_cliente(usar_cache=False)
    if not ip:
        return {"aviso": "o cliente não tem lease ativo no DHCP (a VM 4 está ligada?)", "testes": []}
    codigo, saida = rodar("cliente", cmd, usuario="aluno", timeout=15)
    if codigo != 0:
        return {"aviso": f"não consegui ler {SCRIPT} no cliente: {saida.strip()}", "testes": []}
    script, _, resumo = saida.partition(SEPARADOR + "\n")
    testes = _ler_testes(script)
    linhas = [l for l in resumo.splitlines() if l.strip()]
    # 1ª linha do RESUMO.md: "# Resumo dos testes — cliente, 30/11/2026 14:04"
    data = re.search(r"—\s*[^,]+,\s*(.+)$", linhas[0]) if linhas else None
    return {
        "cliente": ip,
        "script": SCRIPT,
        "testes": testes,
        "ultima": data.group(1).strip() if data else "",
        "ultimo_placar": linhas[1] if len(linhas) > 1 else "",
    }


def _nome_evidencia(valor):
    """Validador: nome de um .txt de evidência, no padrão NN-nome.txt do testar.sh."""
    if not re.fullmatch(r"[0-9]{2}-[a-z0-9]+(-[a-z0-9]+)*\.txt", valor) or len(valor) > 60:
        raise ValueError("use o nome de um arquivo de evidência (ex.: 07-dns-www.txt)")
    return valor


def _rodar_testes(_):
    # Igual a rodar à mão no cliente: cd relatorio && bash testar.sh (sem sudo).
    return [Comando("cliente", f"cd {PASTA} && bash testar.sh", usuario="aluno", timeout=240)]


def _ver_resumo(_):
    return [Comando("cliente", f"cat {q(RESUMO)}", usuario="aluno")]


def _ver_evidencia(p):
    return [Comando("cliente", f"cat {q(EVIDENCIAS + '/' + p['arquivo'])}", usuario="aluno")]


ACOES = {
    "rodar": Acao("Rodar os 18 testes", _rodar_testes,
                  descricao="Roda o relatorio/testar.sh no cliente, como aluno, igual a rodar à mão "
                            "(uns 30 s). Grava evidencias/NN-nome.txt e o RESUMO.md."),
    "resumo": Acao("Ver evidências", _ver_resumo,
                   descricao="Mostra o evidencias/RESUMO.md gerado pela última execução do testar.sh."),
    "evidencia": Acao("Ver a evidência de um teste", _ver_evidencia, {"arquivo": _nome_evidencia},
                      descricao="Mostra o evidencias/NN-nome.txt de um teste: data, comando e saída completa."),
}
