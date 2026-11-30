# web/ — Site e arquivos (VM 2 `srv-app`)

Dois serviços de aplicação no mesmo servidor: o Apache publica a página institucional em `http://www.cardeal.local` (HTTP, TCP 80) e o Samba oferece a pasta compartilhada `producao` (SMB, TCP 445), só para o grupo `cardeal`. IPs e nomes: ver o [README da raiz](../README.md).

## Arquivos
| Arquivo | Destino na VM | Função |
|---|---|---|
| [`etc/network/interfaces`](etc/network/interfaces) | `/etc/network/interfaces` | IP fixo `192.168.10.2/24`, gateway `192.168.10.1` |
| [`etc/resolv.conf`](etc/resolv.conf) | `/etc/resolv.conf` | DNS `192.168.10.1` e `search cardeal.local` |
| [`setup-rede.sh`](setup-rede.sh) | — | Copia os dois arquivos e, se a placa ainda não tem o IP fixo, troca (`ifdown`/`ifup`). Rodar no console se a VM estiver com IP do DHCP |
| [`var/www/cardeal/index.html`](var/www/cardeal/index.html) | `/var/www/cardeal/index.html` | A página da Cardeal (CSS embutido) |
| [`etc/apache2/sites-available/cardeal.conf`](etc/apache2/sites-available/cardeal.conf) | `/etc/apache2/sites-available/` | VirtualHost `www.cardeal.local` na porta 80, `DocumentRoot /var/www/cardeal`, `Options -Indexes`, logs `cardeal-*.log` |
| [`etc/apache2/conf-available/servername.conf`](etc/apache2/conf-available/servername.conf) | `/etc/apache2/conf-available/` | `ServerName` global (silencia o aviso do `configtest`) |
| [`etc/samba/smb.conf`](etc/samba/smb.conf) | `/etc/samba/smb.conf` | Config completa: `[global]` (só TCP 445, sem NetBIOS, sem anônimo, `hosts allow` da LAN) + `[producao]` |
| [`setup-apache.sh`](setup-apache.sh) | — | Instala o Apache, copia página e configs, `a2ensite cardeal`, `a2dissite 000-default`, `configtest`, reload |
| [`setup-samba.sh`](setup-samba.sh) | — | Instala o Samba, cria grupo `cardeal`, usuários `alice`/`bob` (`smbpasswd -s -a`), pasta `/srv/samba/producao` (`2770`), `testparm`, reinicia o `smbd` |
| [`setup.sh`](setup.sh) | — | Chama `setup-rede.sh`, `setup-apache.sh` e `setup-samba.sh`, nessa ordem |

## Como rodar
```bash
cd web && sudo bash setup.sh          # rede, Apache e Samba
cd web && sudo bash setup-samba.sh    # ou só uma das partes
```

## Como testar
| Onde | Comando | Esperado |
|---|---|---|
| VM 2 | `apache2ctl -S` | `*:80 www.cardeal.local (/etc/apache2/sites-enabled/cardeal.conf:...)` |
| VM 4 | `curl -v http://www.cardeal.local/` | `> Host: www.cardeal.local`, `< HTTP/1.1 200 OK` e o HTML da Cardeal |
| VM 4 | `curl -sI http://www.cardeal.local/naoexiste` | `404 Not Found` |
| VM 2 | `ls -ld /srv/samba/producao` | `drwxrws--- root cardeal` (o `s` é o setgid) |
| VM 4 | `smbclient -L //arquivos.cardeal.local -U alice%cardeal123` | lista `producao` |
| VM 4 | `smbclient //arquivos.cardeal.local/producao -U alice%cardeal123 -c 'put /etc/hostname teste.txt'` | `putting file ...`; depois o `bob` lê e sobrescreve o mesmo arquivo |
| VM 4 | `smbclient -N -L //arquivos.cardeal.local` | `NT_STATUS_ACCESS_DENIED` (anônimo não lista) |
| VM 4 | `smbclient //arquivos.cardeal.local/producao -U alice%errada` | `NT_STATUS_LOGON_FAILURE` |

O aviso `Reconnecting with SMB1 for workgroup listing` no `smbclient -L` é esperado: NetBIOS e SMB1 estão desligados.

## Pontos-chave
- **Caminho de um acesso à página:** DNS (UDP 53, no gw) → ARP pelo MAC da VM 2 → handshake TCP na 80 → `GET / HTTP/1.1` → `200 OK`. É tudo na mesma sub-rede, então o tráfego não passa pelo gateway.
- **VirtualHost por nome:** o Apache compara o cabeçalho `Host:` com o `ServerName`. Se nenhum bater, usa o primeiro VirtualHost da porta; como o `000-default` está desativado, `http://192.168.10.2/` também mostra a página.
- **No Apache, comentário só em linha própria:** comentário no fim da linha quebra o `configtest`.
- **SMB × FTP:** o FTP transfere (baixa, edita, sobe); o SMB compartilha (o arquivo é editado no servidor, com controle de acesso e travamento), tudo numa conexão TCP 445.
- **Dois bancos de usuário:** a conta Linux (`useradd`, sem home e sem shell) dá o dono dos arquivos; o `smbpasswd` guarda a senha no formato do protocolo, que o `/etc/shadow` não tem.
- **Setgid (`2770`):** arquivos criados na pasta herdam o grupo `cardeal`, e com `create mask = 0660` o `bob` edita o que a `alice` criou. Sem o setgid o arquivo fica com o grupo `alice` e o `bob` não abre.
- **Fechando o acesso:** `valid users = @cardeal` (só o grupo), `map to guest = never` (senha errada é recusada) e `restrict anonymous = 2` (anônimo nem lista).
