#!/usr/bin/env bash
# email/setup.sh — configura a VM 3 (srv-mail) inteira: IP fixo, Postfix e Dovecot.
#
# Uso, na VM 3, como root:   cd email && ./setup.sh
# Só chama os scripts de cada parte, na ordem: primeiro a rede (IP fixo .3),
# depois Postfix e Dovecot. Se um deles ainda não existir, avisa e segue.

set -euo pipefail
cd "$(dirname "$0")"

[ "$(id -u)" -eq 0 ] || { echo "Rode como root: sudo ./setup.sh"; exit 1; }

for s in setup-rede.sh setup-postfix.sh setup-dovecot.sh; do
  if [ -f "$s" ]; then
    echo "##### $s"
    bash "$s"
  else
    echo "##### $s ainda não existe: pulando"
  fi
done
