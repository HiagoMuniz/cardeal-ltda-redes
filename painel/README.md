# painel/ — Interface da apresentação

Acrescentado depois da entrega, para a apresentação. É uma página web que mostra a rede da Cardeal funcionando. Cada aba é um serviço: mostra a configuração em uso, lida das VMs na hora, com o que cada campo faz. Os botões rodam os mesmos comandos dos nossos scripts e testes e mostram **o comando exato** e a saída. Nenhum serviço muda de configuração por causa do painel.

- **Onde roda:** no `gw` (VM 1), na TCP 8080, como a página de administração de um roteador. Serviço `cardeal-painel`, em Python 3, só com a biblioteca padrão.
- **Como abrir:** no PC, `http://localhost:8080`, pelo redirecionamento de porta do VirtualBox (regra `painel`: `127.0.0.1:8080` → `gw:8080`).
- **Abas:** Rede, DHCP, DNS, Site, Arquivos, E-mail, Testes e Capturas.
- **Os botões rodam no `cliente` (VM 4):** o tráfego sai do computador do funcionário, como nos testes e nas capturas.

## Arquivos

| Arquivo | Destino na VM | Função |
|---|---|---|
| [`setup.sh`](setup.sh) | — | Instala no `gw`: copia o código para `/opt/cardeal-painel`, cria a chave SSH do painel e liga o serviço |
| [`etc/systemd/system/cardeal-painel.service`](etc/systemd/system/cardeal-painel.service) | `/etc/systemd/system/` | Serviço que sobe o painel no boot |
| [`painel.py`](painel.py) | `/opt/cardeal-painel/` | Servidor HTTP e rotas |
| [`nucleo.py`](nucleo.py) | `/opt/cardeal-painel/` | Roda comandos nas VMs (local no `gw`, SSH nas outras) e acha o IP do cliente pelos leases do DHCP |
| [`telas/`](telas/) | `/opt/cardeal-painel/telas/` | Uma aba por arquivo: o que ela lê das VMs e os botões |
| [`static/`](static/) | `/opt/cardeal-painel/static/` | A página, o estilo e o script de cada aba |

## Como instalar

O jeito normal é o `bash lab/atualizar-lab.sh` no PC (ver [`lab/`](../lab/README.md)), que faz tudo. À mão:
```bash
cd painel && sudo bash setup.sh        # no gw
# nas outras 3 VMs, como root: acrescentar o conteúdo de /root/.ssh/painel_ed25519.pub (do gw)
# em /root/.ssh/authorized_keys
# no PC (gw ligado): VBoxManage controlvm gw natpf1 "painel,tcp,127.0.0.1,8080,,8080"
```

## Como testar

```bash
systemctl status cardeal-painel          # no gw
curl -s http://127.0.0.1:8080/api/telas  # no gw: lista as abas
journalctl -u cardeal-painel -n 30       # erros do painel
```

## Armadilhas

- **O painel não abre no PC:** rodar `bash lab/atualizar-lab.sh` de novo, que reinstala o painel e recria o redirecionamento de porta.
- **Botão falha com "Permission denied (publickey)":** a chave do painel ainda não foi autorizada naquela VM. Rodar `lab/atualizar-lab.sh`.
- **O cliente sem lease ativo** (VM 4 desligada ou sem IP): as abas avisam, e os botões que rodam no cliente falham. No cliente: `sudo ifdown enp0s3 && sudo ifup enp0s3`.
- **SSH sem conferir a chave de host:** é uma rede interna isolada, e a chave das VMs muda quando o `.ova` é reimportado. Conferir a chave só faria o painel travar na apresentação.

## Pontos-chave

- **Por que no `gw`:** é a única VM que o PC alcança, pelo NAT do VirtualBox, e ele enxerga as outras três pela LAN.
- **Por que os botões rodam no cliente:** o DHCP, o DNS, o site, os arquivos e o e-mail recebem a requisição do IP do cliente, como nos testes e no Wireshark.
- **Por que mostrar o comando:** cada botão equivale aos comandos que rodaríamos no terminal.
