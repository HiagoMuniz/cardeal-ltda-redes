# lab/ — Atualizar as VMs a partir deste repositório

Acrescentado depois da entrega, para a apresentação. Roda no **PC** (no Windows, no **Git Bash**), não nas VMs. Leva o que está neste repositório para as 4 VMs que já existem no VirtualBox (por exemplo, importadas de um `.ova`), reaplica os `setup.sh` e instala o [painel](../painel/README.md).

| Arquivo | Função |
|---|---|
| [`atualizar-lab.sh`](atualizar-lab.sh) | Copia o repositório para as VMs, roda os `setup.sh`, instala o painel e roda os testes |
| [`comum.sh`](comum.sh) | Variáveis (nomes das VMs, portas, senha de laboratório) e funções usadas pelo script |

## Como rodar

Com as 4 VMs ligadas (o `gw` primeiro), na pasta do repositório:
```bash
git pull
bash lab/atualizar-lab.sh
```

1. **Acesso:** se a chave SSH do PC ainda não entra nas VMs, cria a chave e a autoriza no `root` e no `aluno`, entrando com a senha de laboratório, sem perguntar nada.
2. **IP do cliente:** o do lease ativo mais recente no `gw`.
3. **Cópia:** o que está versionado (`git archive HEAD`) vai para `/home/aluno/cardeal` nas 4 VMs.
4. **Serviços:** os `setup.sh` na ordem do README da raiz: `gateway`, `dns` e `dhcp` no `gw`; `web` no `srv-app`; `email` no `srv-mail`.
5. **Painel:** `painel/setup.sh` no `gw` e a chave do painel no `root` das outras 3 VMs.
6. **Porta:** redirecionamento `painel` no NAT do `gw`: `127.0.0.1:8080` do PC → `gw:8080`.
7. **Testes:** `relatorio/testar.sh` no cliente, como `aluno`. Tem que dar 18/18.

Leva uns 2 minutos e precisa de internet, porque os `setup.sh` usam o `apt-get`. É idempotente: rodar de novo dá o mesmo resultado. O código de saída é o número de testes e de `setup.sh` que falharam (0 = tudo ok). No fim, aparece `Painel: http://localhost:8080`.

## Armadilhas

- **Requisitos:** VirtualBox 7 e Git for Windows. As VMs precisam se chamar `gw`, `srv-app`, `srv-mail` e `cliente` (com outro prefixo no nome: `PREFIXO=...`), e o `gw` precisa do redirecionamento de porta `ssh` (`127.0.0.1:2201` → 22).
- **"Host key verification failed"** ou "REMOTE HOST IDENTIFICATION HAS CHANGED": o PC já tinha visto outras VMs na porta 2201 (ex.: importou o `.ova` de novo). Apagar `~/.ssh/cardeal_lab_known_hosts` e rodar de novo.
- **Pasta do usuário do Windows com espaço no nome:** o `ProxyJump` do SSH quebra.
- **Porta 8080 ocupada no PC:** `PORTA_PAINEL=8090 bash lab/atualizar-lab.sh` e abrir `http://localhost:8090`.
- **Nunca "salvar o estado" das VMs:** ao voltar, o relógio fica atrasado, e o DNS externo e o HTTPS falham (testes 6 e 11). Desligar com ACPI Shutdown.
