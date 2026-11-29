#!/usr/bin/env bash
# email/setup.sh — configura a VM 3 (srv-mail) inteira: Postfix e Dovecot.
#
# Uso, na VM 3, como root:   cd email && ./setup.sh
# Só chama os scripts de cada serviço, na ordem (Postfix antes do Dovecot).
# Se um deles ainda não existir, avisa e segue.

set -euo pipefail
cd "$(dirname "$0")"

[ "$(id -u)" -eq 0 ] || { echo "Rode como root: sudo ./setup.sh"; exit 1; }

for s in setup-postfix.sh setup-dovecot.sh; do
  if [ -f "$s" ]; then
    echo "##### $s"
    bash "$s"
  else
    echo "##### $s ainda não existe: pulando"
  fi
done
