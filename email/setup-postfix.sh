#!/usr/bin/env bash
# email/setup-postfix.sh — servidor SMTP (Postfix) da Cardeal na VM 3 (srv-mail).
#
# Uso, na VM 3, como root:   cd email && ./setup-postfix.sh   (ou ./setup.sh, que chama este)
# Idempotente: o postconf -e só (re)escreve o valor de cada parâmetro no main.cf.

set -euo pipefail

USUARIOS=(alice bob)
SENHA=cardeal123            # senha de laboratório (ver README.md da raiz)

cd "$(dirname "$0")"

[ "$(id -u)" -eq 0 ] || { echo "Rode como root: sudo ./setup-postfix.sh"; exit 1; }

echo "==> 1/4 Pacote (sem as perguntas do instalador)"
# O postfix pergunta o tipo de servidor e o nome do domínio de e-mail.
# Pré-respondemos: "Internet Site" (envia e recebe por SMTP) e cardeal.local.
echo "postfix postfix/mailname string cardeal.local" | debconf-set-selections
echo "postfix postfix/main_mailer_type select Internet Site" | debconf-set-selections
apt-get update -qq
DEBIAN_FRONTEND=noninteractive apt-get install -y -qq postfix

echo "==> 2/4 Usuários (as caixas de e-mail)"
# Cada caixa é um usuário do sistema, com home (onde fica o ~/Maildir).
# O setup-dovecot.sh também garante esses usuários; quem rodar primeiro cria.
for u in "${USUARIOS[@]}"; do
  id "$u" >/dev/null 2>&1 || useradd --create-home --shell /bin/bash "$u"
  echo "$u:$SENHA" | chpasswd
done

echo "==> 3/4 Configuração (/etc/postfix/main.cf)"
postconf -e 'myhostname = mail.cardeal.local'                  # nome do servidor (aparece no banner 220)
postconf -e 'mydomain = cardeal.local'
postconf -e 'myorigin = $mydomain'                             # remetente local vira usuario@cardeal.local
postconf -e 'mydestination = $myhostname, $mydomain, localhost.$mydomain, localhost'  # domínios entregues AQUI
postconf -e 'inet_interfaces = all'                            # escuta na LAN, não só no loopback
postconf -e 'inet_protocols = ipv4'
postconf -e 'mynetworks = 127.0.0.0/8, 192.168.10.0/24'        # quem pode usar o servidor para enviar
postconf -e 'relayhost ='                                      # não repassa para nenhum outro servidor
postconf -e 'home_mailbox = Maildir/'                          # entrega em ~/Maildir/ (a / final = formato Maildir)
postconf -e 'smtpd_banner = $myhostname ESMTP'                 # banner sem a versão do software
postconf -e 'smtpd_tls_security_level = none'                 # sem STARTTLS (laboratório; captura legível)
postconf -e 'smtpd_relay_restrictions = permit_mynetworks, reject_unauth_destination'
postconf -e 'mailbox_size_limit = 0'
postfix check                                                  # valida a config e as permissões

echo "==> 4/4 Serviço"
systemctl enable -q postfix
systemctl restart postfix

echo
echo "==> Verificação"
ss -ltnp | grep -E ':25\b' || echo "AVISO: ninguém escutando na TCP 25"
postconf -n | grep -E '^(myhostname|mydestination|mynetworks|home_mailbox|inet_interfaces) '
echo
echo "Pronto. Na VM 4:  swaks --to bob@cardeal.local --from alice@cardeal.local --server mail.cardeal.local"
echo "Depois, na VM 3:  ls /home/bob/Maildir/new/"
