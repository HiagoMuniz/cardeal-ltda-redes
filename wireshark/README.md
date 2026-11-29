# wireshark/ — Capturas de pacotes (VM 4 `cliente`)

As 4 capturas obrigatórias (`dhcp.pcapng`, `dns.pcapng`, `http.pcapng`, `email.pcapng`) comprovam o funcionamento da rede e respondem às perguntas do item 2 do enunciado. São feitas na VM 4, por onde passa todo o tráfego dos testes. Arquitetura: ver o [README da raiz](../README.md).

## Como rodar
```bash
cd wireshark && sudo ./capturar.sh             # as 4, em sequência
cd wireshark && sudo ./capturar.sh dns http    # só algumas
```
Para cada cenário, o [`capturar.sh`](capturar.sh) liga o `tshark` na `enp0s3` com o filtro de captura, espera 3 s, dispara o gatilho, espera mais 3 s, para e mostra um resumo filtrado do arquivo. Ele grava numa pasta temporária do root e só no fim move o `.pcapng` para cá (o `dumpcap` larga os privilégios e daria `Permission denied` gravando direto numa pasta de usuário).

A captura DHCP solta e pede o IP de novo: rode-a no console da VM, não por SSH.

## As 4 capturas
| Arquivo | Filtro de captura | Gatilho | Filtro de exibição | O que mostrar | Pergunta do enunciado |
|---|---|---|---|---|---|
| `dhcp.pcapng` | `port 67 or port 68` | `dhclient -r` e `dhclient -v` no mesmo pidfile/leases do boot | `dhcp` | As 4 mensagens DORA | IP de origem e de destino de cada mensagem |
| `dns.pcapng` | `port 53` | `dig www.cardeal.local` | `dns` | Consulta e resposta tipo A | Qual nome foi consultado e quem respondeu |
| `http.pcapng` | `host 192.168.10.2 and tcp port 80` | `curl -sv http://www.cardeal.local/` | `tcp.flags.syn==1 or http` | Three-way handshake (SYN, SYN/ACK, ACK) e o `GET` | Qual URL foi acessada |
| `email.pcapng` | `host 192.168.10.3` | `swaks` de `alice` para `bob` e leitura via IMAP com `nc` na 143 | `smtp or imap` | Diálogo SMTP e sessão IMAP em texto puro | Qual parte iniciou a comunicação |

## Respostas esperadas (conferir na captura real)
- **DHCP:** o esperado é a tabela abaixo; o Offer e o ACK podem ir em unicast ou broadcast.

| Mensagem | Origem | Destino |
|---|---|---|
| Discover | 0.0.0.0 | 255.255.255.255 |
| Offer | 192.168.10.1 | IP ofertado ou 255.255.255.255 |
| Request | 0.0.0.0 | 255.255.255.255 |
| ACK | 192.168.10.1 | IP do cliente ou 255.255.255.255 |

- **DNS:** nome `www.cardeal.local`, tipo A; quem responde é 192.168.10.1 (o IP de origem da resposta), com o endereço 192.168.10.2.
- **HTTP:** a URL é o `Host` mais o caminho, `http://www.cardeal.local/` (no Wireshark, campo "Full request URI").
- **E-mail:** no TCP, quem inicia é o cliente (SYN para a porta 25). No SMTP, depois do handshake, quem fala primeiro é o servidor, com o banner `220`; o cliente responde com `EHLO`.

## Entrega
Copiar os `.pcapng` para o PC host, salvar nesta pasta, abrir no Wireshark e tirar os prints para `relatorio/img/`.
