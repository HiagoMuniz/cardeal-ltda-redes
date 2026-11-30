# dhcp/ — Servidor DHCP ISC (VM 1 `gw`)

Entrega automaticamente às estações dos funcionários (VM 4) o IP, a máscara, o gateway padrão e o DNS, na faixa 192.168.10.100–192.168.10.200, que exclui os IPs fixos dos servidores. Endereçamento geral no [README da raiz](../README.md).

## Arquivos

| Arquivo | Destino na VM | Função |
|---|---|---|
| [`etc/default/isc-dhcp-server`](etc/default/isc-dhcp-server) | `/etc/default/isc-dhcp-server` | `INTERFACESv4="enp0s8"`: atende só na LAN; `INTERFACESv6=""` |
| [`etc/dhcp/dhcpd.conf`](etc/dhcp/dhcpd.conf) | `/etc/dhcp/dhcpd.conf` | Escopo, tempo de concessão e opções (router, DNS, domínio) |
| [`setup.sh`](setup.sh) | — | Confere a LAN, instala sem iniciar o serviço, copia, valida (`dhcpd -t`) e reinicia |

## Como rodar

```bash
cd dhcp && sudo bash setup.sh
```
Rodar depois do `gateway/` (a `enp0s8` precisa estar com 192.168.10.1/24, senão o script para) e do `dns/`. O script é idempotente.

## Como testar

| Onde | Comando | Esperado |
|---|---|---|
| VM 1 | `systemctl is-active isc-dhcp-server` | `active` |
| VM 4 | `sudo ifdown enp0s3 && sudo ifup enp0s3` | `DHCPDISCOVER`, `DHCPOFFER`, `DHCPREQUEST`, `DHCPACK` |
| VM 4 | `ip -br a` | IP entre .100 e .200 |
| VM 4 | `ip route` | `default via 192.168.10.1` |
| VM 4 | `cat /etc/resolv.conf` | `nameserver 192.168.10.1` e `search cardeal.local` |
| VM 1 | `cat /var/lib/dhcp/dhcpd.leases` | um bloco `lease 192.168.10.1xx { ... }` com o MAC da VM 4 |

## Pontos-chave

- **DORA:** Discover → Offer → Request → ACK, sobre UDP (servidor 67, cliente 68). O cliente começa com origem `0.0.0.0` e destino `255.255.255.255`, porque ainda não tem IP nem sabe quem é o servidor; por isso o DHCP não atravessa roteadores sem um agente de *relay*.
- **Escopo:** `range 192.168.10.100 192.168.10.200` dentro do `subnet 192.168.10.0 netmask 255.255.255.0`; deixa .1–.99 para os servidores, evitando conflito de IP. O dhcpd só atende numa interface cujo IP esteja numa `subnet` declarada.
- **Opções entregues:** `option routers 192.168.10.1` (gateway), `option domain-name-servers 192.168.10.1` (DNS), `option domain-name "cardeal.local"` (vira `search cardeal.local` no `resolv.conf`).
- **Lease:** `default-lease-time 600` / `max-lease-time 7200`; o IP é emprestado e o cliente renova na metade (T1 = 300 s).
- **`authoritative;`:** o gw é o dono da rede e responde NAK a quem pede um IP de outra rede, fazendo o cliente recomeçar o DORA. `INTERFACESv4="enp0s8"` impede oferecer IPs na WAN.
- **Armadilha:** o `dhclient` reaproveita o lease salvo; para pedir de novo use `ifdown`/`ifup` (não `dhclient -r` sozinho, que pode deixar a placa com dois IPs).
