# wireshark/ — Capturas de pacotes (VM 4 `cliente`)

As 4 capturas obrigatórias (`dhcp.pcapng`, `dns.pcapng`, `http.pcapng`, `email.pcapng`) comprovam o funcionamento da rede e respondem às perguntas do item 2 do enunciado. São feitas na VM 4, por onde passa todo o tráfego dos testes. Arquitetura: ver o [README da raiz](../README.md).

## Como rodar
```bash
cd wireshark && sudo bash capturar.sh             # as 4, em sequência
cd wireshark && sudo bash capturar.sh dns http    # só algumas
```
Para cada cenário, o [`capturar.sh`](capturar.sh) liga o `tshark` na `enp0s3` com o filtro de captura, espera ele avisar `Capturing on`, dispara o gatilho, espera mais 3 s, para e mostra um resumo filtrado do arquivo. Ele grava numa pasta temporária do root e só no fim move o `.pcapng` para cá (o `dumpcap` larga os privilégios e daria `Permission denied` gravando direto numa pasta de usuário).

A captura DHCP solta e pede o IP de novo: rode-a no console da VM, não por SSH.

## As 4 capturas
| Arquivo | Filtro de captura | Gatilho | Filtro de exibição | O que mostrar | Pergunta do enunciado |
|---|---|---|---|---|---|
| `dhcp.pcapng` | `port 67 or port 68` | `dhclient -r` e `dhclient -v` no mesmo pidfile/leases do boot | `dhcp` | As 4 mensagens DORA | IP de origem e de destino de cada mensagem |
| `dns.pcapng` | `port 53` | `dig www.cardeal.local` | `dns` | Consulta e resposta tipo A | Qual nome foi consultado e quem respondeu |
| `http.pcapng` | `host 192.168.10.2 and tcp port 80` | `curl -sv http://www.cardeal.local/` | `tcp.flags.syn==1 or http` | Three-way handshake (SYN, SYN/ACK, ACK) e o `GET` | Qual URL foi acessada |
| `email.pcapng` | `host 192.168.10.3` | `swaks` de `alice` para `bob` e leitura via IMAP com `nc` na 143 | `smtp or imap` | Diálogo SMTP e sessão IMAP em texto puro | Qual parte iniciou a comunicação |

## Respostas
Os números são os da coluna "No." do Wireshark. Prints em [`relatorio/img/`](../relatorio/img/).

**2a · DHCP** (`dhcp.pcapng`, filtro `dhcp`):

| Nº | Mensagem | IP de origem | IP de destino |
|---|---|---|---|
| 1 | Release (fora do DORA: o cliente devolve o IP antigo) | 192.168.10.102 | 192.168.10.1 |
| 2 | Discover | 0.0.0.0 | 255.255.255.255 |
| 3 | Offer | 192.168.10.1 | 192.168.10.102 |
| 4 | Request | 0.0.0.0 | 255.255.255.255 |
| 5 | ACK | 192.168.10.1 | 192.168.10.102 |

Discover e Request vão em broadcast porque o cliente ainda não tem IP nem sabe o do servidor. Offer e ACK vão em unicast porque o cliente deixou o *Broadcast flag* desligado. Os pacotes 2 a 5 têm o mesmo *Transaction ID* (`0xc91f2069`).

**2b · DNS** (`dns.pcapng`, filtro `dns`): a consulta é `www.cardeal.local`, tipo A (pacote 1); quem responde é 192.168.10.1, o BIND do gw (pacote 2), com o endereço 192.168.10.2 e a flag `aa` (resposta autoritativa).

**2c · HTTP** (`http.pcapng`, filtro `tcp.port == 80`): handshake nos pacotes 1 a 3 (SYN, SYN/ACK, ACK), `GET / HTTP/1.1` com `Host: www.cardeal.local` no 4 e `200 OK` no 6. A URL é o `Host` mais o caminho, `http://www.cardeal.local/` (no Wireshark, campo "Full request URI").

**2d · E-mail** (`email.pcapng`, filtro `tcp.port==25`): no **TCP**, quem iniciou foi o **cliente** (pacote 1, `SYN` de 192.168.10.102 para a porta 25 de 192.168.10.3). No **SMTP**, quem fala primeiro é o **servidor** (pacote 4, `220 mail.cardeal.local ESMTP`); o cliente só fala no pacote 6 (`EHLO`). Na leitura por IMAP (filtro `tcp.port==143`), o padrão se repete: saudação `* OK` do servidor no pacote 25, `a1 LOGIN` do cliente no 27, e o `FETCH` traz no pacote 31 a mensagem enviada no 15.

## Entrega
Copiar os `.pcapng` para o PC host, salvar nesta pasta, abrir no Wireshark e tirar os prints para `relatorio/img/`.
