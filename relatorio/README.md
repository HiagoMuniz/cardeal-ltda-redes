# relatorio/ — Relatório final

| Arquivo | Função |
|---|---|
| [`relatorio.tex`](relatorio.tex) | O relatório em LaTeX (mesmo formato da proposta) |
| `img/` | Prints do VirtualBox e do Wireshark usados no relatório |
| [`testar.sh`](testar.sh) | Checklist de testes, roda na VM 4 e gera `evidencias/` |
| `evidencias/` | `RESUMO.md` (tabela ok/falhou) + um `NN-nome.txt` por teste, com data, comando e saída |

## Estrutura do relatório (item 3 do enunciado)

1. **Introdução e escopo**
2. **Infraestrutura e topologia** (3a): diagrama `../topologia/topologia.png` e a distribuição nas VMs (ver [`README.md`](../README.md) da raiz)
3. **Configuração das máquinas virtuais** (3b): SO, RAM, disco e adaptadores
4. **Endereçamento IP** (3c): tabela e por que a faixa do DHCP exclui os servidores
5. **Serviços configurados**: trechos das configs, apontando para as pastas do repositório
6. **Protocolos da aplicação até a rede** (3e e item 1 da entrega)
7. **Testes realizados** (3d): tabela do `evidencias/RESUMO.md`
8. **Capturas do Wireshark** (3f): prints dos 4 cenários (`img/cap-*.png`)
9. **Análise das capturas** (3g): itens 2a–2d (ver [`wireshark/README.md`](../wireshark/README.md))
10. **Justificativas** (3h): as decisões de projeto e o porquê de cada uma
11. **Dificuldades e soluções** (3i): problemas encontrados na implementação e como foram resolvidos
12. **Conclusão**
13. **Anexos**: estrutura do repositório e lista dos scripts

## Compilar o relatório

```bash
cd relatorio && latexmk -pdf relatorio.tex     # ou pdflatex duas vezes
```

Trechos em vermelho (`\pendente{...}`) dependem do laboratório: prints, saídas reais, números de pacote e dificuldades. Imagem que ainda não existe em `img/` aparece como uma caixa pendente. Antes de entregar, buscar `\pendente` no `.tex`: não pode sobrar nenhum.

## Testes: `testar.sh` e `evidencias/`

```bash
cd relatorio && ./testar.sh      # na VM 4 (cliente), sem sudo
```

São 18 testes: IP do DHCP, gateway, DNS recebido, ping ao gw, internet (ping e HTTPS), DNS (`www`, `mail`, MX, reverso, externo), HTTP, SMB (alice cria, bob edita, anônimo negado), SMTP, IMAP e POP3. Cada um vira `evidencias/NN-nome.txt`, e o `RESUMO.md` traz a tabela pronta para a seção 7. O código de saída é o número de falhas. O `evidencias/traceroute.txt` foi gerado à parte.

Antes dos testes, reiniciar as 4 VMs e conferir que os serviços sobem sozinhos:
```bash
systemctl is-enabled netfilter-persistent named isc-dhcp-server   # VM 1
systemctl is-enabled apache2 smbd                                  # VM 2
systemctl is-enabled postfix dovecot                               # VM 3
```
