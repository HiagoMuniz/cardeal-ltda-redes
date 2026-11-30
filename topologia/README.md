# topologia/ — Diagrama da rede

O diagrama da rede da Cardeal, usado no relatório. Arquitetura em texto: ver o [README da raiz](../README.md).

![Topologia da rede da Cardeal](topologia.png)

## O que o diagrama mostra
- Internet → NAT do VirtualBox (10.0.2.0/24) → VM 1 `gw`, com `enp0s3` na WAN (DHCP, 10.0.2.15) e `enp0s8` na LAN (192.168.10.1).
- Os papéis do `gw`: gateway/firewall, DNS (UDP/TCP 53) e DHCP (UDP 67/68).
- A Rede Interna `lan-cardeal` (192.168.10.0/24) como o "switch" que liga todas as VMs.
- VM 2 `srv-app` .2 (HTTP 80, SMB 445), VM 3 `srv-mail` .3 (SMTP 25, IMAP 143, POP3 110), VM 4 `cliente` (DHCP .100–.200, ponto de captura), com os nomes DNS de cada serviço.

## Roteiro para explicar o diagrama
1. A VM 1 (`gw`) é a única com duas placas: WAN pelo NAT do VirtualBox e LAN `lan-cardeal` com IP fixo 192.168.10.1. Ela faz NAT e firewall e concentra DNS e DHCP.
2. Na LAN ficam os servidores de IP fixo: VM 2 com site (HTTP 80) e arquivos (SMB 445), VM 3 com e-mail (SMTP 25 para enviar, IMAP 143 e POP3 110 para ler).
3. A VM 4 é o funcionário: pega IP por DHCP, usa todos os serviços e é onde o tráfego é capturado.
4. Entrega direta × indireta: VM 4 → `www.cardeal.local` está na mesma /24, resolve o MAC por ARP e vai direto (o gw só respondeu à consulta DNS); VM 4 → internet sai pelo gateway padrão .1, que aplica o NAT. Quem decide é a máscara.
