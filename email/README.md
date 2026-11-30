# email/ — E-mail interno (VM 3 `srv-mail`)

E-mail entre funcionários (`usuario@cardeal.local`). O Postfix recebe e entrega as mensagens por SMTP (TCP 25) em `~/Maildir`; o Dovecot deixa o usuário ler essa caixa por IMAP (TCP 143) ou POP3 (TCP 110). IPs, nomes e o registro MX: ver o [README da raiz](../README.md).

## Arquivos
| Arquivo | Destino na VM | Função |
|---|---|---|
| [`etc/network/interfaces`](etc/network/interfaces) | `/etc/network/interfaces` | IP fixo `192.168.10.3/24`, gateway `192.168.10.1` |
| [`etc/resolv.conf`](etc/resolv.conf) | `/etc/resolv.conf` | DNS `192.168.10.1` e `search cardeal.local` |
| [`setup-rede.sh`](setup-rede.sh) | — | Copia os dois arquivos e, se a placa ainda não tem o IP fixo, troca (`ifdown`/`ifup`). Rodar no console se a VM estiver com IP do DHCP |
| [`setup-postfix.sh`](setup-postfix.sh) | `/etc/postfix/main.cf` (via `postconf -e`) | Pré-responde o debconf ("Internet Site", `cardeal.local`), instala o Postfix, garante `alice`/`bob` com home, aplica os parâmetros, `postfix check`, reinicia |
| [`etc/dovecot/local.conf`](etc/dovecot/local.conf) | `/etc/dovecot/local.conf` | `protocols = imap pop3`, `mail_location = maildir:~/Maildir`, `ssl = no`, `disable_plaintext_auth = no` |
| [`setup-dovecot.sh`](setup-dovecot.sh) | — | Instala `dovecot-imapd` e `dovecot-pop3d`, garante os usuários (`chpasswd`), copia o `local.conf`, valida com `doveconf -n`, reinicia, `doveadm auth test` |
| [`setup.sh`](setup.sh) | — | Chama `setup-rede.sh`, `setup-postfix.sh` e `setup-dovecot.sh`, nessa ordem |

O Postfix não tem arquivo versionado: o `postconf -e` reescreve cada parâmetro no `main.cf` do pacote, o que já é idempotente.

## Como rodar
```bash
cd email && sudo bash setup.sh            # rede, Postfix e Dovecot
cd email && sudo bash setup-dovecot.sh    # ou só uma das partes
```

## Como testar
| Onde | Comando | Esperado |
|---|---|---|
| VM 3 | `ss -ltnp \| grep -E ':(25\|143\|110)\b'` | Postfix (`master`) na 25, `dovecot` na 143 e na 110 |
| VM 3 | `doveadm auth test bob cardeal123` | `passdb: bob auth succeeded` |
| VM 4 | `swaks --to bob@cardeal.local --from alice@cardeal.local --server mail.cardeal.local` | `250 2.0.0 Ok: queued` |
| VM 3 | `ls /home/bob/Maildir/new/` | um arquivo por mensagem recebida |
| VM 3 | `journalctl -u postfix@- \| grep status=` | `to=<bob@cardeal.local>, relay=local, ... status=sent (delivered to maildir)` |
| VM 4 | `nc mail.cardeal.local 143`, depois `a1 LOGIN bob cardeal123`, `a2 SELECT INBOX`, `a3 FETCH 1 BODY[]`, `a4 LOGOUT` | `a1 OK Logged in`, `* 1 EXISTS`, a mensagem inteira |
| VM 4 | `nc mail.cardeal.local 110`, depois `USER bob`, `PASS cardeal123`, `LIST`, `RETR 1`, `QUIT` | `+OK` em cada passo e a mensagem |

## Pontos-chave
- **Diálogo SMTP:** o servidor fala primeiro (`220` banner), depois `EHLO`, `MAIL FROM`, `RCPT TO`, `DATA` (`354`), a mensagem terminada por uma linha com `.`, `250 Ok: queued` e `QUIT` (`221`). 2xx ok, 3xx continue, 4xx erro temporário, 5xx erro definitivo.
- **`mydestination` × `mynetworks`:** o primeiro diz quais domínios são entregues aqui ("a mensagem é para mim?"); o segundo diz de quem o servidor aceita repassar. `smtpd_relay_restrictions = permit_mynetworks, reject_unauth_destination` impede o *open relay*.
- **Maildir é o ponto de encontro:** `home_mailbox = Maildir/` (a barra final define o formato) no Postfix e `mail_location = maildir:~/Maildir` no Dovecot. Se não baterem, o `SELECT INBOX` mostra `0 EXISTS` mesmo com a mensagem entregue.
- **Push × pull:** SMTP empurra a mensagem até a caixa; IMAP (mensagens ficam no servidor, em pastas) e POP3 (baixa para o cliente) puxam da caixa para o usuário.
- **Autenticação do Dovecot:** usa o PAM e o `/etc/passwd` do Debian, então vale a senha do Linux (`chpasswd`) e a home dá o caminho do `Maildir`.
- **MX:** um servidor de fora acha o nosso consultando `MX cardeal.local` → `mail.cardeal.local` → A 192.168.10.3 → TCP 25.
- **Sem TLS de propósito:** `smtpd_tls_security_level = none`, `ssl = no` e `disable_plaintext_auth = no` deixam tudo legível no Wireshark, inclusive `a1 LOGIN bob cardeal123`. Numa empresa real seria IMAPS 993 / POP3S 995 ou STARTTLS.
