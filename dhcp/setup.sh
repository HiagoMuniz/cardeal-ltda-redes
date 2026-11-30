#!/usr/bin/env bash
# dhcp/setup.sh — servidor DHCP (ISC) da Cardeal na VM 1 (gw).
#
# Uso, na VM 1, como root:   cd dhcp && ./setup.sh
# Pré-requisito: gateway/ aplicado (a enp0s8 precisa estar com 192.168.10.1).
# Idempotente: rodar de novo só reaplica a mesma configuração.

set -euo pipefail

LAN_IF=enp0s8
LAN_IP=192.168.10.1/24

cd "$(dirname "$0")"

[ "$(id -u)" -eq 0 ] || { echo "Rode como root: sudo ./setup.sh"; exit 1; }

# O dhcpd só atende numa interface com IP dentro da subnet declarada.
# Sem o IP fixo da LAN, o serviço não sobe: melhor avisar logo.
addrs=$(ip -4 -o addr show dev "$LAN_IF" 2>/dev/null || true)
if [[ "$addrs" != *"$LAN_IP"* ]]; then
  echo "ERRO: $LAN_IF não está com $LAN_IP. Rode antes o gateway/setup.sh."
  exit 1
fi

echo "==> 1/3 Pacote isc-dhcp-server"
if ! dpkg -s isc-dhcp-server >/dev/null 2>&1; then
  # Na instalação, o pacote tenta iniciar o serviço com a config padrão (vazia)
  # e falha. O policy-rc.d com "exit 101" diz ao dpkg "não inicie serviços agora";
  # nós iniciamos no passo 3, já com a nossa config.
  printf '#!/bin/sh\nexit 101\n' > /usr/sbin/policy-rc.d
  chmod +x /usr/sbin/policy-rc.d
  trap 'rm -f /usr/sbin/policy-rc.d' EXIT
  apt-get update -qq
  DEBIAN_FRONTEND=noninteractive apt-get install -y -qq isc-dhcp-server
  rm -f /usr/sbin/policy-rc.d
  trap - EXIT
fi

echo "==> 2/3 Configuração"
install -m 644 etc/default/isc-dhcp-server /etc/default/isc-dhcp-server
install -m 644 etc/dhcp/dhcpd.conf /etc/dhcp/dhcpd.conf
dhcpd -t -4 -q -cf /etc/dhcp/dhcpd.conf     # valida a sintaxe antes de reiniciar

echo "==> 3/3 Serviço"
systemctl enable -q isc-dhcp-server
systemctl restart isc-dhcp-server

echo
echo "==> Verificação"
systemctl is-active isc-dhcp-server
ss -lunp | grep -E ':67\b' || echo "AVISO: ninguém escutando na UDP 67"
echo
echo "Pronto. Na VM 4 (console):  sudo ifdown enp0s3 && sudo ifup enp0s3"
echo "Concessões em:    /var/lib/dhcp/dhcpd.leases"
