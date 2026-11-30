#!/usr/bin/env bash
# web/setup-samba.sh — compartilhamento SMB "producao" na VM 2 (srv-app).
#
# Uso, na VM 2, como root:   cd web && ./setup-samba.sh   (ou ./setup.sh, que chama este)
# Idempotente: usuários, grupo e pasta só são criados se faltarem.

set -euo pipefail

GRUPO=cardeal
USUARIOS=(alice bob)
SENHA=cardeal123            # senha de laboratório (ver README.md da raiz)
PASTA=/srv/samba/producao

cd "$(dirname "$0")"

[ "$(id -u)" -eq 0 ] || { echo "Rode como root: sudo ./setup-samba.sh"; exit 1; }

echo "==> 1/5 Pacotes"
# O samba-common pergunta se deve usar WINS vindo do DHCP. Respondemos "não".
echo "samba-common samba-common/dhcp boolean false" | debconf-set-selections
apt-get update -qq
DEBIAN_FRONTEND=noninteractive apt-get install -y -qq samba smbclient

echo "==> 2/5 Grupo e usuários"
getent group "$GRUPO" >/dev/null || groupadd "$GRUPO"
for u in "${USUARIOS[@]}"; do
  # Conta Linux só para dono de arquivo: sem home e sem shell (não loga na VM).
  id "$u" >/dev/null 2>&1 || useradd --no-create-home --shell /usr/sbin/nologin "$u"
  usermod -aG "$GRUPO" "$u"
  # Banco de senhas do Samba (separado do /etc/shadow). -s lê a senha da
  # entrada padrão em vez do teclado; -a adiciona ou, se já existe, troca.
  printf '%s\n%s\n' "$SENHA" "$SENHA" | smbpasswd -s -a "$u" >/dev/null
  smbpasswd -e "$u" >/dev/null          # garante a conta habilitada
done

echo "==> 3/5 Pasta compartilhada"
install -d -m 755 /srv/samba
install -d "$PASTA"
chown root:"$GRUPO" "$PASTA"
chmod 2770 "$PASTA"     # rwx para dono e grupo, nada para outros, + setgid

echo "==> 4/5 Configuração"
[ -f /etc/samba/smb.conf.orig ] || cp /etc/samba/smb.conf /etc/samba/smb.conf.orig
install -m 644 etc/samba/smb.conf /etc/samba/smb.conf
testparm -s >/dev/null 2>&1 || { testparm -s; echo "ERRO no smb.conf"; exit 1; }

echo "==> 5/5 Serviços"
# Com "disable netbios = yes" o nmbd não tem função; desligamos para não falhar.
systemctl disable --now -q nmbd 2>/dev/null || true
systemctl enable -q smbd
systemctl restart smbd

echo
echo "==> Verificação"
ss -ltnp | grep -E ':445\b' || echo "AVISO: ninguém escutando na TCP 445"
ls -ld "$PASTA"
smbclient -L //127.0.0.1 -U "alice%$SENHA" 2>/dev/null | grep -i producao \
  && echo "OK: alice enxerga o compartilhamento producao"
echo
echo "Pronto. Na VM 4:  smbclient -L //arquivos.cardeal.local -U alice"
