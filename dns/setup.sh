#!/usr/bin/env bash
# dns/setup.sh — servidor DNS BIND9 da Cardeal na VM 1 (gw).
#
# Uso, na VM 1, como root:   cd dns && ./setup.sh
# Idempotente: rodar de novo só reaplica a mesma configuração.

set -euo pipefail

cd "$(dirname "$0")"

[ "$(id -u)" -eq 0 ] || { echo "Rode como root: sudo ./setup.sh"; exit 1; }

echo "==> 1/4 Pacotes"
apt-get update -qq
DEBIAN_FRONTEND=noninteractive apt-get install -y -qq bind9 bind9-utils dnsutils

echo "==> 2/4 Configuração"
install -m 644 etc/default/named /etc/default/named
# Arquivos do BIND: dono root, grupo bind (o named roda como "bind" e só precisa ler).
install -m 644 -o root -g bind etc/bind/named.conf.options /etc/bind/named.conf.options
install -m 644 -o root -g bind etc/bind/named.conf.local   /etc/bind/named.conf.local
install -d -m 755 -o root -g bind /etc/bind/zones
install -m 644 -o root -g bind etc/bind/zones/db.cardeal.local /etc/bind/zones/db.cardeal.local
install -m 644 -o root -g bind etc/bind/zones/db.192.168.10    /etc/bind/zones/db.192.168.10

echo "==> 3/4 Validação (aborta se houver erro)"
named-checkconf
named-checkzone -q cardeal.local           /etc/bind/zones/db.cardeal.local
named-checkzone -q 10.168.192.in-addr.arpa /etc/bind/zones/db.192.168.10
echo "configuração e zonas OK"

echo "==> 4/4 Serviço"
systemctl enable -q named
systemctl restart named

echo
echo "==> Verificação (consultando o próprio servidor)"
for q in "www.cardeal.local" "mail.cardeal.local" "MX cardeal.local" "-x 192.168.10.2" "google.com"; do
  # shellcheck disable=SC2086  # $q tem tipo + nome de propósito
  printf '%-22s → %s\n' "$q" "$(dig @127.0.0.1 $q +short | head -1)"
done
echo
echo "Pronto. As VMs 2 e 3 usam este DNS pelo setup-rede.sh; a VM 4 recebe pelo DHCP."
