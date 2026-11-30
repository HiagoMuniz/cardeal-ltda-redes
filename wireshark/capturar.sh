#!/usr/bin/env bash
# wireshark/capturar.sh — gera as 4 capturas obrigatórias na VM 4 (cliente).
#
# Uso, na VM 4, como root:   cd wireshark && sudo ./capturar.sh            (as 4)
#                            cd wireshark && sudo ./capturar.sh dns http  (só algumas)
# Para cada cenário: liga o tshark com o filtro de captura, espera ele subir,
# dispara o gatilho, espera os últimos pacotes e para a captura.
# Saída: dhcp.pcapng, dns.pcapng, http.pcapng, email.pcapng nesta pasta.
#
# ATENÇÃO (dhcp): o gatilho solta e pede o IP de novo. Se você estiver na VM 4
# por SSH, a sessão pode piscar. Prefira rodar a captura DHCP no console da VM.

set -euo pipefail

IF=enp0s3
SENHA=cardeal123

cd "$(dirname "$0")"
[ "$(id -u)" -eq 0 ] || { echo "Rode como root: sudo ./capturar.sh"; exit 1; }
command -v tshark >/dev/null || { echo "Instale o tshark: apt install tshark"; exit 1; }

TMP=$(mktemp -d)               # pasta do root onde o tshark grava (ver capturar)
trap 'rm -rf "$TMP"' EXIT

# capturar <nome> <filtro de captura (BPF)> <função-gatilho> <filtro de exibição do resumo>
capturar() {
  local nome=$1 filtro=$2 gatilho=$3 exibir=$4 pid
  echo
  echo "################ $nome.pcapng  (filtro: $filtro)"
  rm -f "$nome.pcapng"
  # Grava em $TMP e só no fim move para cá. Motivo: o tshark grava pelo dumpcap,
  # que mesmo como root larga os privilégios de administrador e não consegue
  # escrever numa pasta de outro usuário (esta, se o repo está na home de quem
  # chamou o sudo). Gravando direto aqui, dava "Permission denied".
  tshark -q -i "$IF" -f "$filtro" -w "$TMP/$nome.pcapng" 2>"$TMP/$nome.err" &
  pid=$!
  # Espera o tshark avisar "Capturing on" (até 30 s). Um tempo fixo não basta: logo
  # depois do boot ele demora mais para subir, e o gatilho passava antes da captura.
  for _ in $(seq 1 150); do
    grep -q "Capturing on" "$TMP/$nome.err" 2>/dev/null && break
    kill -0 "$pid" 2>/dev/null || break
    sleep 0.2
  done
  sleep 1                      # margem para o dumpcap já estar gravando
  # Interface errada: o tshark chega a dizer "Capturing on" e morre logo depois.
  if ! kill -0 "$pid" 2>/dev/null || ! grep -q "Capturing on" "$TMP/$nome.err"; then
    echo "ERRO: o tshark não iniciou:"; cat "$TMP/$nome.err"; kill "$pid" 2>/dev/null; exit 1
  fi
  "$gatilho" || echo "AVISO: o gatilho de $nome terminou com erro (a captura segue)"
  sleep 3                      # pega os últimos pacotes (ACKs, FIN)
  kill -INT "$pid" 2>/dev/null || true; wait "$pid" 2>/dev/null || true
  mv "$TMP/$nome.pcapng" "$nome.pcapng"
  # dono = quem chamou o sudo, para conseguir copiar com scp depois
  [ -n "${SUDO_USER:-}" ] && chown "$SUDO_USER:" "$nome.pcapng"
  echo "---- resumo ($(tshark -r "$nome.pcapng" 2>/dev/null | wc -l) pacotes):"
  tshark -r "$nome.pcapng" -Y "$exibir" 2>/dev/null | head -20 || true
}

# DHCP: solta e pede de novo o IP do MESMO dhclient que o ifupdown iniciou no boot
# (mesmo pidfile e arquivo de leases). Um "dhclient -r" simples não acha esse
# processo: o IP antigo continua e um segundo dhclient pega outro IP.
DHC=(-pf "/run/dhclient.$IF.pid" -lf "/var/lib/dhcp/dhclient.$IF.leases")
g_dhcp()  { dhclient -r "${DHC[@]}" "$IF"; sleep 1; dhclient -v "${DHC[@]}" "$IF"; }
g_dns()   { dig www.cardeal.local; }
g_http()  { curl -sv http://www.cardeal.local/ -o /dev/null; }
g_email() {
  swaks --to bob@cardeal.local --from alice@cardeal.local --server mail.cardeal.local \
        --header "Subject: Captura Wireshark" --body "Mensagem da alice para o bob."
  sleep 2
  # "sleep 1": espera o banner do Dovecot antes dos comandos (o servidor fala primeiro).
  # "FETCH *": lê a mensagem mais recente, a que o swaks acabou de enviar.
  # "sleep 2": mantém a entrada do nc aberta até o Dovecot responder (ver testar.sh)
  { sleep 1; printf 'a1 LOGIN bob %s\r\na2 SELECT INBOX\r\na3 FETCH * BODY[]\r\na4 LOGOUT\r\n' "$SENHA"; sleep 2; } \
    | nc -q 1 mail.cardeal.local 143
}

cenarios=("$@")
[ ${#cenarios[@]} -gt 0 ] || cenarios=(dhcp dns http email)

for c in "${cenarios[@]}"; do
  case $c in
    dhcp)  capturar dhcp  "port 67 or port 68"                 g_dhcp  "dhcp" ;;
    dns)   capturar dns   "port 53"                            g_dns   "dns" ;;
    http)  capturar http  "host 192.168.10.2 and tcp port 80"  g_http  "tcp.flags.syn==1 or http" ;;
    email) capturar email "host 192.168.10.3"                  g_email "smtp or imap" ;;
    *) echo "cenário desconhecido: $c (use dhcp, dns, http, email)"; exit 1 ;;
  esac
done

echo
ls -l ./*.pcapng
echo
echo "Copie os .pcapng para o PC e abra no Wireshark. Exemplo, com o redirecionamento"
echo "de porta 127.0.0.1:2201 -> gw:22 descrito no relatório (seção 3):"
echo "  scp -J usuario@127.0.0.1:2201 'usuario@<IP da VM 4>:<pasta>/wireshark/*.pcapng' ."
