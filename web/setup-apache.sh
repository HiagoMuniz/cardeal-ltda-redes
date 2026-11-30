#!/usr/bin/env bash
# web/setup-apache.sh — site www.cardeal.local (Apache) na VM 2 (srv-app).
#
# Uso, na VM 2, como root:   cd web && ./setup-apache.sh   (ou ./setup.sh, que chama este)
# Idempotente: rodar de novo só reaplica a mesma configuração.

set -euo pipefail

cd "$(dirname "$0")"

[ "$(id -u)" -eq 0 ] || { echo "Rode como root: sudo ./setup-apache.sh"; exit 1; }

echo "==> 1/4 Pacotes"
apt-get update -qq
DEBIAN_FRONTEND=noninteractive apt-get install -y -qq apache2 curl

echo "==> 2/4 Página e configuração"
install -d -m 755 /var/www/cardeal
install -m 644 var/www/cardeal/index.html /var/www/cardeal/index.html
install -m 644 etc/apache2/sites-available/cardeal.conf /etc/apache2/sites-available/cardeal.conf
install -m 644 etc/apache2/conf-available/servername.conf /etc/apache2/conf-available/servername.conf

echo "==> 3/4 Ativar o site (e desativar o padrão do Debian)"
# a2ensite/a2dissite só criam/removem links em sites-enabled/; repetir não faz mal.
a2dissite -q 000-default >/dev/null || true
a2ensite  -q cardeal
a2enconf  -q servername
apache2ctl configtest          # valida; com erro, o set -e para antes do reload

echo "==> 4/4 Serviço"
systemctl enable -q apache2
systemctl reload-or-restart apache2

echo
echo "==> Verificação"
ss -ltnp | grep -E ':80\b' || echo "AVISO: ninguém escutando na TCP 80"
# Pede a página ao próprio servidor, mandando o cabeçalho Host que o navegador mandaria.
code=$(curl -s -o /dev/null -w '%{http_code}' -H 'Host: www.cardeal.local' http://127.0.0.1/)
echo "GET http://www.cardeal.local/ -> HTTP $code"
echo
echo "Pronto. Na VM 4:  curl -v http://www.cardeal.local/"
