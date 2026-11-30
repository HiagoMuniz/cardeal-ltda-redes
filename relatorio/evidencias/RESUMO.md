# Resumo dos testes — cliente, 27/11/2026 21:06

| # | Teste | Comando | Resultado |
|---|---|---|---|
| 1 | ip-dhcp | `ip -4 -br addr show enp0s3` | ✅ ok |
| 2 | gateway | `ip route` | ✅ ok |
| 3 | dns-recebido | `cat /etc/resolv.conf` | ✅ ok |
| 4 | ping-gw | `ping -c3 -W2 192.168.10.1` | ✅ ok |
| 5 | internet-ping | `ping -c3 -W2 8.8.8.8` | ✅ ok |
| 6 | internet-https | `curl -sI --max-time 10 https://example.com` | ✅ ok |
| 7 | dns-www | `dig www.cardeal.local` | ✅ ok |
| 8 | dns-mail | `dig +short mail.cardeal.local` | ✅ ok |
| 9 | dns-mx | `dig +short MX cardeal.local` | ✅ ok |
| 10 | dns-reverso | `dig +short -x 192.168.10.2` | ✅ ok |
| 11 | dns-externo | `dig +short google.com` | ✅ ok |
| 12 | http | `curl -sv --max-time 10 http://www.cardeal.local/ 2>&1 \| head -40` | ✅ ok |
| 13 | smb-alice | `smbclient //arquivos.cardeal.local/producao -U alice%cardeal123 -c 'put /etc/hostname teste-20261127-210631.txt; ls'` | ✅ ok |
| 14 | smb-bob-edita | `smbclient //arquivos.cardeal.local/producao -U bob%cardeal123 -c 'get teste-20261127-210631.txt /tmp/teste-20261127-210631.txt; put /tmp/teste-20261127-210631.txt teste-20261127-210631.txt'` | ✅ ok |
| 15 | smb-anonimo | `smbclient -N //arquivos.cardeal.local/producao -c ls` | ✅ ok |
| 16 | smtp | `swaks --to bob@cardeal.local --from alice@cardeal.local --server mail.cardeal.local --header 'Subject: teste-20261127-210631' --body 'Teste automatico do checklist da Cardeal.'` | ✅ ok |
| 17 | imap | `(printf 'a1 LOGIN bob cardeal123\r\na2 SELECT INBOX\r\na3 FETCH 1:* (BODY[HEADER.FIELDS (SUBJECT)])\r\na4 LOGOUT\r\n'; sleep 2) \| nc -q 1 mail.cardeal.local 143` | ✅ ok |
| 18 | pop3 | `(printf 'USER bob\r\nPASS cardeal123\r\nSTAT\r\nQUIT\r\n'; sleep 2) \| nc -q 1 mail.cardeal.local 110` | ✅ ok |

**18/18 testes ok.** A saída completa de cada teste está no arquivo `NN-nome.txt` correspondente.
