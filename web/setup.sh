#!/usr/bin/env bash
# web/setup.sh — configura a VM 2 (srv-app) inteira: IP fixo, Apache e Samba.
#
# Uso, na VM 2, como root:   cd web && ./setup.sh
# Só chama os scripts de cada parte, na ordem: primeiro a rede (IP fixo .2),
# depois os serviços. Se um deles ainda não existir, avisa e segue.

set -euo pipefail
cd "$(dirname "$0")"

[ "$(id -u)" -eq 0 ] || { echo "Rode como root: sudo ./setup.sh"; exit 1; }

for s in setup-rede.sh setup-apache.sh setup-samba.sh; do
  if [ -f "$s" ]; then
    echo "##### $s"
    bash "$s"
  else
    echo "##### $s ainda não existe: pulando"
  fi
done
