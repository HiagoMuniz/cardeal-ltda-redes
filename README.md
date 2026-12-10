# Cardeal Ltda. — Infraestrutura de Rede

Trabalho de Redes de Computadores (CC/EC, CDTec, UFPel) · **Inácio Teixeira** e **Hiago Muniz**

Rede interna da empresa fictícia Cardeal Ltda. em 4 VMs Debian 12: DHCP, DNS, gateway com NAT e firewall, site, compartilhamento de arquivos e e-mail. Toda a configuração é feita por scripts versionados.

> **Sobre este repositório:** é a versão organizada para a entrega, só com os arquivos que fazem parte do trabalho (scripts, configurações, capturas e relatório). Durante o desenvolvimento, a dupla usou outro repositório, de trabalho, onde ficaram também a montagem do laboratório, as anotações do dia a dia e a revisão cruzada de cada serviço. O que ficou pronto lá foi trazido para cá, e por isso o histórico deste repositório começa em 29/11/2026. Depois da entrega, para a apresentação, entraram também um painel web (`painel/`) e o script que atualiza as VMs a partir deste repositório (`lab/`).

## Arquitetura

| VM | Hostname | Função | Software | IP |
|---|---|---|---|---|
| VM 1 | `gw` | Gateway/NAT + DNS + DHCP | iptables, BIND9, isc-dhcp-server | 192.168.10.1 (LAN) |
| VM 2 | `srv-app` | Web + Arquivos | Apache2, Samba | 192.168.10.2 |
| VM 3 | `srv-mail` | E-mail | Postfix, Dovecot | 192.168.10.3 |
| VM 4 | `cliente` | Testes e captura | tshark, dig, curl, swaks, smbclient | DHCP .100–.200 |

- Rede `192.168.10.0/24`, gateway e DNS `192.168.10.1`, domínio `cardeal.local`. O escopo DHCP (.100–.200) exclui os servidores.
- Nomes: `ns1`/`gateway` → .1 · `www`/`arquivos` → .2 · `mail` → .3 (e registro MX do domínio).
- VirtualBox: o `gw` tem o adaptador 1 em NAT (WAN, `enp0s3`) e o 2 na Rede Interna `lan-cardeal` (LAN, `enp0s8`). As outras VMs só têm a `lan-cardeal`.
- Diagrama: [`topologia/`](topologia/).

**Por que essa distribuição:** o `gw` concentra a infraestrutura base (endereço, nomes e saída), que precisa estar de pé antes de tudo. Web e arquivos são serviços leves do mesmo perfil. O e-mail fica isolado por ser o mais complexo. A VM 4 representa o funcionário e é o ponto de captura.

## Protocolos

| Serviço | Aplicação | Transporte |
|---|---|---|
| Atribuição de IP | DHCP | UDP 67/68 |
| Resolução de nomes | DNS | UDP/TCP 53 |
| Página web | HTTP | TCP 80 |
| Arquivos | SMB | TCP 445 |
| Envio de e-mail | SMTP | TCP 25 |
| Leitura de e-mail | IMAP / POP3 | TCP 143 / 110 |

Todos sobre IPv4; no enlace, Ethernet com ARP.

## Estrutura

| Pasta | Conteúdo | Roda em |
|---|---|---|
| [`gateway/`](gateway/README.md) | Interfaces, `ip_forward`, NAT e firewall (iptables) | `gw` |
| [`dns/`](dns/README.md) | BIND9: zona `cardeal.local` e reversa | `gw` |
| [`dhcp/`](dhcp/README.md) | ISC DHCP | `gw` |
| [`web/`](web/README.md) | Apache e Samba | `srv-app` |
| [`email/`](email/README.md) | Postfix e Dovecot | `srv-mail` |
| [`wireshark/`](wireshark/README.md) | As 4 capturas `.pcapng` e o script de captura | `cliente` |
| [`topologia/`](topologia/README.md) | Diagrama da rede | — |
| [`relatorio/`](relatorio/README.md) | Relatório (LaTeX), testes e evidências | — |
| [`painel/`](painel/README.md) | Painel web da apresentação: os serviços, as configurações explicadas e os testes em botões (depois da entrega) | `gw` |
| [`lab/`](lab/README.md) | `atualizar-lab.sh`: leva este repositório para as VMs, roda os `setup.sh` e instala o painel (depois da entrega) | PC |

## Como usar

Com as 4 VMs criadas no VirtualBox (configuração descrita no relatório), rodar cada script na VM correspondente, como root e de dentro da pasta, nesta ordem: `gateway` → `dns` → `dhcp` → `web` → `email`.
```bash
cd dns && sudo bash setup.sh
```
Com `bash` na frente, o script roda mesmo que a cópia tenha perdido a permissão de execução. Os scripts são idempotentes: rodar de novo reaplica a mesma configuração.

Na VM 4, instalar as ferramentas de teste e captura e rodar o checklist:
```bash
sudo apt install dnsutils curl swaks smbclient netcat-openbsd tshark traceroute
cd relatorio && bash testar.sh
```

## Painel da apresentação

No PC (no Windows, no Git Bash), com as 4 VMs ligadas no VirtualBox, o `gw` primeiro:
```bash
git pull
bash lab/atualizar-lab.sh   # copia o repositório para as VMs, roda os setup.sh, instala o painel e roda os 18 testes
```
Depois, abrir `http://localhost:8080`. Detalhes em [`lab/`](lab/README.md) e [`painel/`](painel/README.md).

## Decisões

- Debian 12 netinst sem interface gráfica: pouca RAM, e as configurações usam o Dovecot 2.3 (o Debian 13 traz o 2.4, com sintaxe nova).
- 4 VMs (o mínimo é 3): o cliente separado permite testar e capturar como um funcionário.
- NAT do VirtualBox na WAN + MASQUERADE no `gw`: a LAN sai para a internet por um único IP. Rede Interna na LAN: isolada do PC e da rede de casa.
- E-mail sem TLS e sem autenticação SMTP: laboratório isolado, e as capturas ficam legíveis em texto puro.
- Usuários de teste `alice` e `bob` (e-mail e Samba), com a senha de laboratório `cardeal123` escrita nos scripts de propósito. Isso só é aceitável num laboratório isolado.

As demais decisões e as dificuldades encontradas estão nas seções de justificativas e de dificuldades do relatório.
