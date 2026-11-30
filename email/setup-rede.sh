#!/usr/bin/env bash
# email/setup-rede.sh — IP fixo da VM 3 (srv-mail) na LAN da Cardeal: 192.168.10.3/24.
#
# Uso, na VM 3, como root:   cd email && ./setup-rede.sh   (o setup.sh da pasta chama este primeiro)
# Idempotente: se a placa já tem o IP fixo, só reescreve os arquivos e não mexe na rede.
# ATENÇÃO: se a VM ainda está com um IP do DHCP e você entrou por SSH, a sessão cai
# quando o IP muda. Rode no console da VM, ou reconecte depois em 192.168.10.3.

set -euo pipefail   # para no 1º erro (-e), em variável indefinida (-u) e em erro dentro de pipe

IF=enp0s3                  # placa na Rede Interna lan-cardeal (confira com: ip -br a)
IP=192.168.10.3/24         # fixo: o DNS aponta mail e o MX do domínio para cá
GW=192.168.10.1

cd "$(dirname "$0")"

[ "$(id -u)" -eq 0 ] || { echo "Rode como root: sudo ./setup-rede.sh"; exit 1; }
ip link show "$IF" >/dev/null 2>&1 || { echo "ERRO: a interface $IF não existe nesta VM (confira com: ip -br a)."; exit 1; }

echo "==> 1/2 Arquivos de rede"
# Guarda o original uma única vez, para poder voltar atrás.
[ -f /etc/network/interfaces.orig ] || cp /etc/network/interfaces /etc/network/interfaces.orig
install -m 644 etc/network/interfaces /etc/network/interfaces
# Sem DHCP, ninguém mais escreve no resolv.conf. Se ele for um link (resolvconf
# ou systemd-resolved), vira um arquivo comum com o DNS da Cardeal.
[ -L /etc/resolv.conf ] && rm -f /etc/resolv.conf
install -m 644 etc/resolv.conf /etc/resolv.conf

echo "==> 2/2 Aplicar (só se a placa ainda não tem o IP fixo)"
if [[ "$(ip -4 -o addr show dev "$IF")" != *"$IP"* ]]; then
  ifdown "$IF" 2>/dev/null || true
  # O dhclient iniciado no boot (quando a placa era DHCP) seguraria o IP antigo.
  pkill -f "dhclient.*$IF" 2>/dev/null || true
  ip -4 addr flush dev "$IF"
  ifup "$IF"
fi

echo
echo "==> Verificação"
ip -br -4 addr show "$IF"
ip route | grep '^default' || echo "AVISO: sem rota padrão"
grep '^nameserver' /etc/resolv.conf
ping -c1 -W2 "$GW" >/dev/null && echo "gw ($GW) responde" || echo "AVISO: o gw ($GW) não respondeu ao ping"
echo
echo "Pronto. IP fixo $IP, gateway e DNS $GW."
