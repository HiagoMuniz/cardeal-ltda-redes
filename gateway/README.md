# gateway/ — Roteamento, NAT e firewall (VM 1 `gw`)

A VM 1 é a porta de saída da Cardeal: encaminha pacotes entre a LAN (`enp0s8`, 192.168.10.1/24) e a WAN (`enp0s3`, NAT do VirtualBox), troca o IP privado de origem pelo IP da WAN (MASQUERADE) e só deixa entrar respostas a conexões abertas pela LAN. Arquitetura geral (VMs, IPs, nomes) no [README da raiz](../README.md).

## Arquivos

| Arquivo | Destino na VM | Função |
|---|---|---|
| [`etc/network/interfaces`](etc/network/interfaces) | `/etc/network/interfaces` | WAN `enp0s3` por DHCP; LAN `enp0s8` estática 192.168.10.1/24, sem linha `gateway` |
| [`etc/sysctl.d/99-forward.conf`](etc/sysctl.d/99-forward.conf) | `/etc/sysctl.d/99-forward.conf` | `net.ipv4.ip_forward = 1`: liga o roteamento no kernel |
| [`etc/iptables/rules.v4`](etc/iptables/rules.v4) | `/etc/iptables/rules.v4` | MASQUERADE na `nat/POSTROUTING` e política DROP no `FORWARD` |
| [`setup.sh`](setup.sh) | — | Confere as interfaces, instala `iptables-persistent`, copia os arquivos, valida e aplica as regras |

## Como rodar

```bash
cd gateway && sudo bash setup.sh
```
É o primeiro serviço da VM 1 (DNS e DHCP dependem do IP fixo da LAN). O script é idempotente.

## Como testar

| Onde | Comando | Esperado |
|---|---|---|
| VM 1 | `ip -br a` | `enp0s8` com 192.168.10.1/24 e `enp0s3` com IP da WAN |
| VM 1 | `sysctl net.ipv4.ip_forward` | `net.ipv4.ip_forward = 1` |
| VM 1 | `iptables -t nat -S POSTROUTING` | `-A POSTROUTING -s 192.168.10.0/24 -o enp0s3 -j MASQUERADE` |
| VM 1 | `iptables -S FORWARD` | `-P FORWARD DROP` e as 2 regras ACCEPT |
| VM 2/3 | `ping -c3 8.8.8.8` | responde: o NAT funciona |
| VM 1 | `iptables -t nat -L POSTROUTING -n -v` | o contador da regra MASQUERADE subiu depois do ping |

## Pontos-chave

- **Rotear × traduzir:** `ip_forward = 1` faz o Linux agir como roteador; o MASQUERADE troca a origem 192.168.10.x pelo IP da `enp0s3`. Um sem o outro não funciona.
- **conntrack:** o kernel anota cada tradução e desfaz a troca quando a resposta volta, entregando-a à VM certa (NAPT: usa as portas de origem para distinguir as conexões).
- **MASQUERADE em vez de SNAT:** o IP da WAN vem por DHCP e pode mudar; o MASQUERADE consulta o IP da placa na hora.
- **Firewall com estado:** `:FORWARD DROP` descarta tudo o que não for liberado; de dentro para fora tudo sai, de fora para dentro só `RELATED,ESTABLISHED`. `INPUT` fica em ACCEPT porque o próprio gw atende DNS, DHCP e SSH.
- **Idempotência e persistência:** `iptables-restore` substitui a tabela inteira (não duplica regras como `iptables -A`); `netfilter-persistent` recarrega o `rules.v4` no boot.
- **Armadilha:** se `ip -br a` mostrar outros nomes de interface, o `setup.sh` para e indica os 3 arquivos a ajustar.
