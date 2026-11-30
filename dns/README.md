# dns/ — Servidor DNS BIND9 (VM 1 `gw`)

O BIND9 da VM 1 é autoritativo para `cardeal.local` (nome → IP) e para a reversa `10.168.192.in-addr.arpa` (IP → nome), e resolve nomes de fora repassando aos forwarders 8.8.8.8 e 1.1.1.1. O registro MX indica o servidor de e-mail do domínio. Nomes e IPs no [README da raiz](../README.md).

## Arquivos

| Arquivo | Destino na VM | Função |
|---|---|---|
| [`etc/default/named`](etc/default/named) | `/etc/default/named` | `OPTIONS="-u bind -4"`: roda como usuário `bind`, só IPv4 |
| [`etc/bind/named.conf.options`](etc/bind/named.conf.options) | `/etc/bind/named.conf.options` | `acl cardeal`, `listen-on`, quem consulta, recursão, forwarders |
| [`etc/bind/named.conf.local`](etc/bind/named.conf.local) | `/etc/bind/named.conf.local` | Declara as duas zonas (`type master`) e seus arquivos |
| [`etc/bind/zones/db.cardeal.local`](etc/bind/zones/db.cardeal.local) | `/etc/bind/zones/db.cardeal.local` | Zona direta: SOA, NS, MX e registros A |
| [`etc/bind/zones/db.192.168.10`](etc/bind/zones/db.192.168.10) | `/etc/bind/zones/db.192.168.10` | Zona reversa: registros PTR |
| [`setup.sh`](setup.sh) | — | Instala `bind9`, copia, valida (`named-checkconf`, `named-checkzone`), reinicia e faz 5 consultas |

## Como rodar

```bash
cd dns && sudo bash setup.sh
```
Nomes de fora (`google.com`) dependem do `gateway/` aplicado. Nas VMs 2 e 3, o `/etc/resolv.conf` deve ter `nameserver 192.168.10.1`; a VM 4 recebe isso pelo DHCP. O script é idempotente.

## Como testar

| Onde | Comando | Esperado |
|---|---|---|
| VM 1 | `dig @127.0.0.1 www.cardeal.local +short` | `192.168.10.2` |
| VM 1 | `dig @127.0.0.1 MX cardeal.local +short` | `10 mail.cardeal.local.` |
| VM 1 | `dig @127.0.0.1 -x 192.168.10.2 +short` | `www.cardeal.local.` |
| VM 1 | `dig @127.0.0.1 google.com +short` | um IP do Google (forwarders) |
| VM 2/3/4 | `dig www.cardeal.local` | `SERVER: 192.168.10.1#53` e flag `aa` |

## Pontos-chave

- **Autoritativo × recursivo:** para `cardeal.local` a resposta sai do arquivo de zona com a flag `aa`; para nomes de fora o BIND repassa aos `forwarders` (`forward only`), guarda em cache e responde sem `aa`.
- **Registros:** SOA (primário `ns1`, e-mail do responsável, serial), NS (quem responde pela zona), A (nome → IP; `www` e `arquivos` apontam para a mesma VM 2), MX 10 (quem recebe e-mail de `@cardeal.local`), PTR (IP → nome).
- **Zona reversa:** `10.168.192.in-addr.arpa` é a rede 192.168.10 invertida, porque o DNS lê do mais geral (direita) para o mais específico.
- **Segurança:** `listen-on { 127.0.0.1; 192.168.10.1; }` não escuta na WAN; `allow-query`/`allow-recursion { cardeal; }` recusam (`REFUSED`) quem está fora da ACL; `allow-transfer { none; }` impede copiar a zona.
- **UDP/TCP 53:** consultas normais em UDP; TCP para respostas grandes e transferência de zona. No Wireshark, query e response têm o mesmo Transaction ID.
- **Armadilhas:** incrementar o **serial** (`AAAAMMDDnn`) a cada edição da zona, e terminar nomes completos com **ponto final** (`ns1.cardeal.local.`), senão o BIND anexa o domínio de novo.
