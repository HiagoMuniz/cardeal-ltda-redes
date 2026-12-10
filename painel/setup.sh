#!/usr/bin/env bash
# painel/setup.sh — instala o painel da apresentação no gw (VM 1), na TCP 8080.
# Uso, no gw:  cd painel && sudo bash setup.sh
#
# Depois, as outras VMs precisam aceitar a chave do painel no root (o painel roda
# os botões no cliente e lê os registros do srv-app e do srv-mail por SSH). O
# lab/atualizar-lab.sh faz isso; à mão: acrescentar o conteúdo de
# /root/.ssh/painel_ed25519.pub em /root/.ssh/authorized_keys das outras 3 VMs.
set -euo pipefail

DESTINO=/opt/cardeal-painel
CHAVE=/root/.ssh/painel_ed25519

cd "$(dirname "$0")"
[ "$(id -u)" -eq 0 ] || { echo "Rode como root: sudo bash setup.sh"; exit 1; }
command -v python3 >/dev/null || { apt-get update -qq; apt-get install -y -qq python3; }

# Código: copia para /opt (o serviço não depende da cópia do repositório na home).
rm -rf "$DESTINO"
install -d "$DESTINO" /var/lib/cardeal-painel/arquivos
cp -r painel.py nucleo.py telas static "$DESTINO"/
# O diagrama da rede, se o repositório inteiro estiver aqui ao lado.
[ -f ../topologia/topologia.png ] && cp ../topologia/topologia.png "$DESTINO/static/topologia.png"
python3 -m py_compile "$DESTINO"/painel.py "$DESTINO"/nucleo.py "$DESTINO"/telas/*.py

# Chave SSH própria do painel (só é criada uma vez).
install -d -m 700 /root/.ssh
[ -f "$CHAVE" ] || ssh-keygen -q -t ed25519 -N "" -C "painel@gw" -f "$CHAVE"

install -m 644 etc/systemd/system/cardeal-painel.service /etc/systemd/system/cardeal-painel.service
systemctl daemon-reload
systemctl enable -q cardeal-painel
systemctl restart cardeal-painel

for _ in $(seq 1 20); do
  curl -fs -o /dev/null http://127.0.0.1:8080/api/telas && break
  sleep 0.5
done
curl -fs -o /dev/null http://127.0.0.1:8080/api/telas || { echo "ERRO: o painel não respondeu:"; journalctl -u cardeal-painel -n 20 --no-pager; exit 1; }
echo "Pronto. Painel no ar na TCP 8080 do gw (no PC: http://localhost:8080, pelo redirecionamento de porta do VirtualBox)."
echo "Chave do painel (autorizar no root do srv-app, do srv-mail e do cliente): $CHAVE.pub"
