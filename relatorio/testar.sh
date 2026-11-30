#!/usr/bin/env bash
# relatorio/testar.sh — roda o checklist de testes (seção 7 do relatório) na VM 4 (cliente).
#
# Uso, na VM 4 (não precisa de root):   cd relatorio && ./testar.sh
# Para cada teste: executa o comando, salva comando + saída em evidencias/NN-nome.txt
# e confere a saída com o resultado esperado. No fim, gera evidencias/RESUMO.md.
# Código de saída = número de testes que falharam (0 = tudo ok).

set -uo pipefail    # sem -e: um teste que falha não pode parar os outros

IF=enp0s3                    # interface da VM 4
SENHA=cardeal123             # senha de laboratório (ver README.md da raiz)
OUT=evidencias
TOKEN="teste-$(date +%Y%m%d-%H%M%S)"   # assunto único do e-mail de teste

cd "$(dirname "$0")"
mkdir -p "$OUT"
rm -f "$OUT"/[0-9][0-9]-*.txt

n=0; falhas=0
resumo="| # | Teste | Comando | Resultado |\n|---|---|---|---|\n"

# t "nome" "regex esperada" "comando"
t() {
  local nome=$1 esperado=$2 cmd=$3 saida arq status
  n=$((n + 1))
  arq=$(printf '%s/%02d-%s.txt' "$OUT" "$n" "$nome")
  saida=$(bash -c "$cmd" 2>&1)
  {
    echo "# $(date '+%Y-%m-%d %H:%M:%S') · $(hostname) · teste $n: $nome"
    echo "# esperado (regex): $esperado"
    echo "\$ $cmd"
    echo "$saida"
  } > "$arq"
  if grep -Eq -- "$esperado" <<<"$saida"; then
    status="✅ ok"
  else
    status="❌ FALHOU"; falhas=$((falhas + 1))
  fi
  printf '%-3s %-28s %s\n' "$n" "$nome" "$status"
  # O printf '%b' do RESUMO.md interpreta barras: dobra as do comando (ex.: \r\n do IMAP)
  # para a tabela não quebrar de linha no meio.
  local c=${cmd//\\/\\\\}
  resumo+="| $n | $nome | \`${c//|/\\|}\` | $status |\n"
}

echo "==> Checklist de testes da Cardeal ($(hostname), $(date '+%d/%m/%Y %H:%M'))"
echo

# --- Rede (DHCP, gateway) -------------------------------------------
t ip-dhcp        "192\.168\.10\.(1[0-9][0-9]|200)/24" "ip -4 -br addr show $IF"
t gateway        "default via 192\.168\.10\.1"         "ip route"
t dns-recebido   "nameserver 192\.168\.10\.1"          "cat /etc/resolv.conf"
t ping-gw        " 0% packet loss"                      "ping -c3 -W2 192.168.10.1"
t internet-ping  " 0% packet loss"                      "ping -c3 -W2 8.8.8.8"
t internet-https "HTTP/[0-9.]+ [23][0-9][0-9]"          "curl -sI --max-time 10 https://example.com"

# --- DNS ---------------------------------------------------------------
t dns-www        "www\.cardeal\.local\.[[:space:]]+[0-9]+[[:space:]]+IN[[:space:]]+A[[:space:]]+192\.168\.10\.2" "dig www.cardeal.local"
t dns-mail       "^192\.168\.10\.3$"                    "dig +short mail.cardeal.local"
t dns-mx         "^10 mail\.cardeal\.local\.$"          "dig +short MX cardeal.local"
t dns-reverso    "^www\.cardeal\.local\.$"              "dig +short -x 192.168.10.2"
t dns-externo    "^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$"     "dig +short google.com"

# --- Web ---------------------------------------------------------------
t http           "< HTTP/1\.1 200 OK"                   "curl -sv --max-time 10 http://www.cardeal.local/ 2>&1 | head -40"

# --- Arquivos SMB ------------------------------------------------------
t smb-alice      "blocks of size"                       "smbclient //arquivos.cardeal.local/producao -U alice%$SENHA -c 'put /etc/hostname $TOKEN.txt; ls'"
t smb-bob-edita  "putting file"                         "smbclient //arquivos.cardeal.local/producao -U bob%$SENHA -c 'get $TOKEN.txt /tmp/$TOKEN.txt; put /tmp/$TOKEN.txt $TOKEN.txt'"
t smb-anonimo    "NT_STATUS_(ACCESS_DENIED|LOGON_FAILURE)" "smbclient -N //arquivos.cardeal.local/producao -c ls"

# --- E-mail -------------------------------------------------------
t smtp           "250 2\.0\.0 Ok: queued"               "swaks --to bob@cardeal.local --from alice@cardeal.local --server mail.cardeal.local --header 'Subject: $TOKEN' --body 'Teste automatico do checklist da Cardeal.'"
sleep 2   # dá tempo de o Postfix entregar no Maildir
# IMAP/POP3: o "sleep 2" mantém a entrada do nc aberta até o servidor responder.
# Sem ele, o nc fecha o envio (FIN) logo após os comandos; se a autenticação do
# Dovecot estiver "fria", ele lê o FIN antes de logar e derruba a conexão.
t imap           "Subject: $TOKEN"                      "(printf 'a1 LOGIN bob $SENHA\r\na2 SELECT INBOX\r\na3 FETCH 1:* (BODY[HEADER.FIELDS (SUBJECT)])\r\na4 LOGOUT\r\n'; sleep 2) | nc -q 1 mail.cardeal.local 143"
t pop3           "^\+OK [1-9][0-9]* [0-9]+"             "(printf 'USER bob\r\nPASS $SENHA\r\nSTAT\r\nQUIT\r\n'; sleep 2) | nc -q 1 mail.cardeal.local 110"

echo
echo "==> $((n - falhas))/$n testes ok"

{
  echo "# Resumo dos testes — $(hostname), $(date '+%d/%m/%Y %H:%M')"
  echo
  printf '%b' "$resumo"
  echo
  echo "**$((n - falhas))/$n testes ok.** A saída completa de cada teste está no arquivo \`NN-nome.txt\` correspondente."
} > "$OUT/RESUMO.md"
echo "Evidências em relatorio/$OUT/ (RESUMO.md + um .txt por teste)"

exit "$falhas"
