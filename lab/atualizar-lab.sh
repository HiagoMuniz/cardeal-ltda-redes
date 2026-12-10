#!/usr/bin/env bash
# lab/atualizar-lab.sh — leva o repositório (depois de um git pull) para as 4 VMs que já
# existem e reaplica os setup.sh, sem montar nem exportar nada de novo.
#
# Uso, no PC (não numa VM), com as 4 VMs ligadas:   bash lab/atualizar-lab.sh
#   Windows: rodar no Git Bash. Aceita as variáveis do comum.sh (PREFIXO, PORTA, PORTA_PAINEL...).
#
#   1. acesso: se a chave SSH do laboratório ainda não entra nas VMs (ex.: notebook que
#      importou o .ova), cria a chave e o config e autoriza a chave no root e no aluno,
#      entrando como aluno com a senha de laboratório, sem perguntar nada
#   2. acha o IP do cliente pelo lease ativo mais recente no gw
#   3. copia o que está versionado (git archive HEAD) para /home/aluno/cardeal nas 4 VMs
#   4. roda os setup.sh na ordem do README: gw gateway, dns, dhcp · srv-app web · srv-mail email
#   5. painel/ (se existir): setup.sh no gw e a chave do painel no root das outras 3 VMs
#   6. redirecionamento de porta do painel no NAT do gw: 127.0.0.1:PORTA_PAINEL do PC → 8080
#   7. roda relatorio/testar.sh no cliente, como aluno
# Idempotente: rodar de novo dá o mesmo resultado. Código de saída = testes que falharam
# + setup.sh que falharam (0 = tudo ok).

set -euo pipefail
cd "$(dirname "$0")"
source ./comum.sh
REPO=$(cd .. && pwd)
GW=${PREFIXO}gw
TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT
IPC=""      # IP do cliente (vem do DHCP; etapa 2)
erros=0     # setup.sh que falharam

V() {  # V <vm> [comando]: ssh como root, sem nunca perguntar nada; o cliente vai pelo IP do DHCP
  local h=$1 o=(-o BatchMode=yes); shift
  [ "$h" = cliente ] && o+=(-o "HostName=$IPC")
  S "${o[@]}" "$h" "$@"
}

# Comando (roda na VM) que acrescenta a chave pública $1 em $2/authorized_keys, sem duplicar:
# compara só o miolo da chave (2º campo), não o comentário do fim.
ADICIONAR='set -e; mkdir -p "$2"; chmod 700 "$2"; touch "$2/authorized_keys"; chmod 600 "$2/authorized_keys"
if grep -qF "$(echo "$1" | cut -d" " -f2)" "$2/authorized_keys"; then echo "$2: já estava"
else echo "$1" >> "$2/authorized_keys"; echo "$2: acrescentada"; fi'
adicionar() {  # adicionar <chave pública> <pasta .ssh>: o comando acima, com aspas prontas para o ssh
  printf 'bash -c %q _ %q %q' "$ADICIONAR" "$1" "$2"
}

garantir_acesso() {  # garantir_acesso <vm>: se a chave não entra como root, autoriza usando a senha do aluno
  local h=$1 o=(-o PubkeyAuthentication=no -o PreferredAuthentications=password,keyboard-interactive
                -o NumberOfPasswordPrompts=1)
  if V "$h" true 2>/dev/null; then echo "$h: a chave já entra como root"; return; fi
  [ "$h" = cliente ] && o+=(-o "HostName=$IPC")
  echo "$h: a chave ainda não entra; autorizando com a senha de laboratório do aluno..."
  # SSH_ASKPASS: o ssh pede a senha a este programa em vez de perguntar no terminal.
  # sudo -S: lê a senha da entrada padrão (o root não entra por SSH com senha).
  SSH_ASKPASS="$TMP/senha" SSH_ASKPASS_REQUIRE=force S "${o[@]}" "aluno@$h" \
    "$(adicionar "$PUB" /home/aluno/.ssh) && echo $SENHA | sudo -S -p '' $(adicionar "$PUB" /root/.ssh)" \
    < /dev/null | sed "s/^/$h: chave em /" \
    || { echo "ERRO: não consegui entrar no $h como aluno com a senha de laboratório. A VM está ligada?"; exit 1; }
  V "$h" true || { echo "ERRO: a chave foi autorizada, mas o root ainda não entra no $h."; exit 1; }
}

ip_cliente() {  # ip_cliente [MAC]: IP do lease ativo mais recente no gw (só desse MAC, se for dado)
  V gw "bash -s -- '$1'" <<'EOF'
# Cada renovação acrescenta um bloco "lease IP { ... }" no arquivo; vale o último de cada IP.
# Ativo = "binding state active" e fim no futuro. O arquivo usa UTC.
awk -v agora="$(date -u '+%Y/%m/%d %H:%M:%S')" -v mac="$1" '
  { sub(/;$/, "") }
  $1 == "lease"    { ip = $2; ini[ip] = fim[ip] = est[ip] = hw[ip] = "" }
  $1 == "starts"   { ini[ip] = $3 " " $4 }
  $1 == "ends"     { fim[ip] = $3 " " $4 }
  $1 == "binding"  { est[ip] = $3 }
  $1 == "hardware" { hw[ip] = $3 }
  END {
    for (i in est)
      if (est[i] == "active" && fim[i] > agora && (mac == "" || hw[i] == mac) && ini[i] > maior) { ip = i; maior = ini[i] }
    print (maior == "" ? "" : ip)
  }' /var/lib/dhcp/dhcpd.leases
EOF
}

copiar() {  # copiar <vm>: /home/aluno/cardeal passa a ser o conteúdo do tar (a cópia anterior vira cardeal.anterior)
  V "$1" 'set -e; cd /home/aluno; rm -rf cardeal.novo cardeal.anterior; mkdir cardeal.novo
    tar -x -C cardeal.novo --no-same-owner
    if [ -d cardeal ]; then mv cardeal cardeal.anterior; fi
    mv cardeal.novo cardeal; chown -R aluno: cardeal
    echo "$(hostname): $(find cardeal -type f | wc -l) arquivos em /home/aluno/cardeal"' < "$TMP/repo.tar"
}

rodar() {  # rodar <vm> <pastas...>: roda os setup.sh em segundo plano na VM e espera terminar
  local h=$1 t0 n; shift; t0=$(date +%s)
  echo "----- $h: $*"
  # Em segundo plano (setsid nohup) porque a rede pode piscar durante o setup e derrubar o SSH:
  # o setup segue sozinho na VM, e aqui só se pergunta de 5 em 5 s se ele já terminou.
  V "$h" "bash -s -- $*" <<'EOF'
rm -f /root/atualizar-lab.log /root/atualizar-lab.fim
setsid nohup bash -c '
  for p in "$@"; do
    echo "===== $p/setup.sh"
    (cd "/home/aluno/cardeal/$p" && bash setup.sh) || echo "FALHOU: $p/setup.sh (código $?)"
  done
  touch /root/atualizar-lab.fim' _ "$@" > /root/atualizar-lab.log 2>&1 < /dev/null &
EOF
  until V "$h" 'test -f /root/atualizar-lab.fim' 2>/dev/null; do
    if [ $(( $(date +%s) - t0 )) -ge 1200 ]; then
      echo "ERRO: o $h não terminou em 20 min (log em /root/atualizar-lab.log)."; erros=$((erros + 1)); return
    fi
    sleep 5
  done
  V "$h" "grep -E '^=====|FALHOU|ERRO|AVISO|Pronto|^E: ' /root/atualizar-lab.log" || true
  n=$(V "$h" 'grep -c "^FALHOU" /root/atualizar-lab.log' || true)
  if [ "${n:-0}" -gt 0 ]; then
    echo "--- fim do log (/root/atualizar-lab.log no $h):"; V "$h" 'tail -20 /root/atualizar-lab.log' || true
    erros=$((erros + n))
  fi
  echo "($(( $(date +%s) - t0 )) s)"
}

# ---------------------------------------------------------------- acesso
etapa "1/7 Acesso às VMs (chave SSH)"
for p in ssh ssh-keygen git; do
  command -v "$p" >/dev/null || { echo "ERRO: falta o programa '$p'."; exit 1; }
done
for v in "${VMS[@]}"; do
  existe_vm "$PREFIXO$v" || { echo "ERRO: a VM '$PREFIXO$v' não existe no VirtualBox."; exit 1; }
  [ "$(estado "$PREFIXO$v")" = running ] || {
    echo "ERRO: a VM '$PREFIXO$v' não está ligada. Ligue as 4 (o gw primeiro) e rode de novo."; exit 1; }
done
echo "VMs ${VMS[*]/#/$PREFIXO} ligadas · SSH do gw em 127.0.0.1:$PORTA"
mkdir -p "$(dirname "$CHAVE")"
[ -f "$CHAVE" ] || { ssh-keygen -q -t ed25519 -N "" -C "cardeal-lab" -f "$CHAVE"; echo "chave nova: $CHAVE"; }
[ -f "$CHAVE.pub" ] || ssh-keygen -y -f "$CHAVE" > "$CHAVE.pub"
[ -f "$SSHCFG" ] || { gerar_sshcfg; echo "config novo: $SSHCFG"; }
PUB=$(cat "$CHAVE.pub")
printf '#!/bin/sh\necho %s\n' "$SENHA" > "$TMP/senha"; chmod 700 "$TMP/senha"
garantir_acesso gw          # primeiro o gw: as outras VMs são alcançadas pulando por ele
garantir_acesso srv-app
garantir_acesso srv-mail

# ---------------------------------------------------------------- IP do cliente
etapa "2/7 IP do cliente (lease ativo mais recente no gw)"
m=$(mac "${PREFIXO}cliente")
for _ in $(seq 1 12); do
  IPC=$(ip_cliente "$m"); [ -n "$IPC" ] && { echo "cliente: $IPC (lease do MAC $m)"; break; }
  IPC=$(ip_cliente "");   [ -n "$IPC" ] && { echo "cliente: $IPC (lease mais recente; nenhum com o MAC $m)"; break; }
  sleep 5
done
[ -n "$IPC" ] || { echo "ERRO: nenhum lease ativo no gw. O cliente pegou IP? (nele: sudo ifdown enp0s3 && sudo ifup enp0s3)"; exit 1; }
garantir_acesso cliente

# ---------------------------------------------------------------- cópia
etapa "3/7 Cópia do repositório para /home/aluno/cardeal"
[ -z "$(git -C "$REPO" status --porcelain --untracked-files=no)" ] \
  || echo "AVISO: há mudanças não commitadas; elas não vão (só vai o que está no HEAD)."
git -C "$REPO" archive --format=tar HEAD > "$TMP/repo.tar"
echo "HEAD: $(git -C "$REPO" log -1 --format='%h %s')"
for v in "${VMS[@]}"; do copiar "$v"; done

# ---------------------------------------------------------------- setup.sh
etapa "4/7 setup.sh dos serviços (ordem do README)"
rodar gw gateway dns dhcp
rodar srv-app web
rodar srv-mail email

# ---------------------------------------------------------------- painel
etapa "5/7 Painel"
PAINEL=nao
if git -C "$REPO" cat-file -e HEAD:painel/setup.sh 2>/dev/null; then
  PAINEL=sim
  rodar gw painel
  # Contrato com o painel/setup.sh: ele gera no gw o par /root/.ssh/painel_ed25519{,.pub}.
  pub=$(V gw 'cat /root/.ssh/painel_ed25519.pub' 2>/dev/null || true)
  if [ -z "$pub" ]; then
    echo "ERRO: o painel/setup.sh não gerou /root/.ssh/painel_ed25519.pub no gw."; erros=$((erros + 1))
  else
    for v in srv-app srv-mail cliente; do V "$v" "$(adicionar "$pub" /root/.ssh)" | sed "s/^/$v: chave do painel em /"; done
  fi
else
  echo "painel/setup.sh não existe neste checkout: pulando."
fi

# ---------------------------------------------------------------- porta do painel
etapa "6/7 Redirecionamento de porta do painel (NAT do $GW)"
regra="painel,tcp,127.0.0.1,$PORTA_PAINEL,,8080"
atual=$(vbox showvminfo "$GW" --machinereadable | tr -d '\r' | sed -n 's/^Forwarding([0-9]*)="\(painel,.*\)"$/\1/p')
if [ "$atual" = "$regra" ]; then
  echo "já existe: $regra"
else
  if [ -n "$atual" ]; then                                         # existe, mas diferente: troca
    vbox controlvm "$GW" natpf1 delete painel; echo "removida: $atual"
  fi
  vbox controlvm "$GW" natpf1 "$regra"; echo "criada: $regra"
fi

# ---------------------------------------------------------------- testes
etapa "7/7 Testes no cliente (relatorio/testar.sh, como aluno)"
set +e
V cliente "su - aluno -c 'cd /home/aluno/cardeal/relatorio && bash testar.sh'"
falhas=$?
set -e

etapa "Pronto"
echo "Nas 4 VMs, /home/aluno/cardeal = $(git -C "$REPO" log -1 --format='%h %s')"
echo "  ssh -F ${SSHCFG/#$HOME/\~} gw          (ou srv-app, srv-mail)"
echo "  ssh -F ${SSHCFG/#$HOME/\~} -o HostName=$IPC cliente"
[ "$erros" -eq 0 ] || echo "ATENÇÃO: $erros setup.sh com problema (ver a etapa 4 ou 5 acima)."
if [ "$PAINEL" = sim ]; then echo "Painel: http://localhost:$PORTA_PAINEL"; fi
exit $((falhas + erros))
