#!/usr/bin/env bash
# email/setup-dovecot.sh — IMAP/POP3 (Dovecot) na VM 3 (srv-mail).
#
# Uso, na VM 3, como root:   cd email && ./setup-dovecot.sh   (ou ./setup.sh, que chama este)
# Idempotente: rodar de novo só reaplica a mesma configuração.

set -euo pipefail

USUARIOS=(alice bob)
SENHA=cardeal123            # senha de laboratório (ver README.md da raiz)

cd "$(dirname "$0")"

[ "$(id -u)" -eq 0 ] || { echo "Rode como root: sudo ./setup-dovecot.sh"; exit 1; }

echo "==> 1/4 Pacotes"
apt-get update -qq
DEBIAN_FRONTEND=noninteractive apt-get install -y -qq dovecot-imapd dovecot-pop3d

echo "==> 2/4 Usuários"
# O Dovecot autentica pelos usuários do sistema (PAM, /etc/shadow).
# O setup-postfix.sh também garante esses usuários; quem rodar primeiro cria.
for u in "${USUARIOS[@]}"; do
  id "$u" >/dev/null 2>&1 || useradd --create-home --shell /bin/bash "$u"
  echo "$u:$SENHA" | chpasswd
done

echo "==> 3/4 Configuração"
install -m 644 etc/dovecot/local.conf /etc/dovecot/local.conf
doveconf -n >/dev/null      # valida: sai com erro se alguma diretiva estiver errada

echo "==> 4/4 Serviço"
systemctl enable -q dovecot
systemctl restart dovecot

echo
echo "==> Verificação"
echo "Dovecot $(dovecot --version)"
ss -ltnp | grep -E ':(143|110)\b' || echo "AVISO: nada escutando em 143/110"
doveadm auth test bob "$SENHA" | head -1      # "passdb: bob auth succeeded"
doveconf -n | grep -E '^(protocols|mail_location|ssl|disable_plaintext_auth) '
echo
echo "Pronto. Na VM 4:  nc mail.cardeal.local 143   e depois   a1 LOGIN bob $SENHA"
