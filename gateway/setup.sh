#!/usr/bin/env bash
# gateway/setup.sh — transforma a VM 1 (gw) no roteador/NAT da Cardeal.
#
# Uso, na VM 1, como root:   cd gateway && ./setup.sh
# Idempotente: rodar de novo só reaplica a mesma configuração.

set -euo pipefail   # para no 1º erro (-e), em variável indefinida (-u) e em erro dentro de pipe

WAN_IF=enp0s3            # Adaptador 1: NAT do VirtualBox (internet)
LAN_IF=enp0s8            # Adaptador 2: Rede Interna lan-cardeal
LAN_IP=192.168.10.1/24   # IP fixo do gw na LAN

cd "$(dirname "$0")"     # caminhos relativos a esta pasta, de onde quer que o script seja chamado

[ "$(id -u)" -eq 0 ] || { echo "Rode como root: sudo ./setup.sh"; exit 1; }

# Os nomes de interface variam entre instalações. Confira com: ip -br a
for i in "$WAN_IF" "$LAN_IF"; do
  ip link show "$i" >/dev/null 2>&1 || {
    echo "ERRO: a interface $i não existe nesta VM."
    echo "Ajuste o nome em setup.sh, etc/network/interfaces e etc/iptables/rules.v4."
    exit 1
  }
done

echo "==> 1/4 Pacotes"
# O iptables-persistent pergunta na instalação se quer salvar as regras atuais.
# Pré-respondemos "não" para a instalação rodar sem interação (vamos usar o nosso rules.v4).
echo "iptables-persistent iptables-persistent/autosave_v4 boolean false" | debconf-set-selections
echo "iptables-persistent iptables-persistent/autosave_v6 boolean false" | debconf-set-selections
apt-get update -qq
DEBIAN_FRONTEND=noninteractive apt-get install -y -qq iptables iptables-persistent

echo "==> 2/4 Interfaces de rede"
# Guarda o arquivo original uma única vez, para poder voltar atrás.
[ -f /etc/network/interfaces.orig ] || cp /etc/network/interfaces /etc/network/interfaces.orig
install -m 644 etc/network/interfaces /etc/network/interfaces
# Só mexe na LAN se ela ainda não estiver com o IP certo (não derruba a WAN nem o SSH).
addrs=$(ip -4 -o addr show dev "$LAN_IF")
if [[ "$addrs" != *"$LAN_IP"* ]]; then
  ifdown "$LAN_IF" 2>/dev/null || true
  ifup "$LAN_IF"
fi

echo "==> 3/4 Roteamento (ip_forward)"
install -m 644 etc/sysctl.d/99-forward.conf /etc/sysctl.d/99-forward.conf
sysctl -q -p /etc/sysctl.d/99-forward.conf      # aplica agora; no boot o systemd lê sozinho

echo "==> 4/4 Firewall e NAT (iptables)"
install -d /etc/iptables
install -m 640 etc/iptables/rules.v4 /etc/iptables/rules.v4
iptables-restore --test < /etc/iptables/rules.v4   # valida a sintaxe antes de aplicar
iptables-restore < /etc/iptables/rules.v4          # aplica (substitui as tabelas nat e filter)
systemctl enable -q netfilter-persistent           # recarrega o rules.v4 em todo boot

echo
echo "==> Verificação"
ip -br addr show "$WAN_IF"
ip -br addr show "$LAN_IF"
echo "ip_forward = $(sysctl -n net.ipv4.ip_forward)"
iptables -t nat -S POSTROUTING
iptables -S FORWARD
echo
echo "Pronto. Teste na VM 2 ou 3:  ping -c3 192.168.10.1  e  ping -c3 8.8.8.8"
