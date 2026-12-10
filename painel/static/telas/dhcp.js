// Tela "DHCP": o escopo e as opções do dhcpd.conf, o que o cliente recebeu, o botão de
// renovar o IP, o registro do servidor (DORA) e os leases.
(() => {
  "use strict";

  const forte = (...filhos) => P.el("b", {}, filhos);
  const cod = texto => P.el("code", {}, texto);

  // "linha 26, no bloco subnet" / "linha 6, global"
  function onde(c) {
    if (!c.linha) return "não está no arquivo";
    return `linha ${c.linha}` + (c.bloco ? `, no bloco ${c.bloco.split(" ")[0]}` : ", global");
  }

  function secaoServidor(e) {
    const i = e.interface;
    return P.secao("Servidor (isc-dhcp-server no gw)",
      P.el("p", {}, "Serviço isc-dhcp-server: ", P.selo(e.servico === "active", e.servico, e.servico)),
      P.el("p", {}, "Atende na interface ",
        i.v4.length ? i.v4.map(x => [cod(x.nome), ` (${x.endereco || "sem IP"}) `,
                                     P.selo(x.dentro, "dentro do subnet declarado", "fora do subnet declarado"), " "])
                    : P.el("span", {class: "falha"}, "nenhuma"),
        " — definido em ", cod(`INTERFACESv4`), ` (${e.arquivo_interface}, linha ${i.linha || "?"}).`),
      P.el("p", {class: "dica"},
        "Só a LAN (enp0s8): se atendesse na enp0s3 (WAN), o gw ofereceria IPs na rede NAT do VirtualBox. ",
        i.v6 ? `INTERFACESv6="${i.v6}".` : "INTERFACESv6 vazio: sem DHCPv6."));
  }

  function secaoEscopo(e) {
    const s = e.escopo;
    if (!s) return P.secao("Escopo", P.el("p", {class: "falha"}, `Não achei o range em ${e.arquivo}.`));
    return P.secao("Escopo: a faixa de IPs que o DHCP distribui",
      P.el("p", {}, forte(`${s.inicio} a ${s.fim}`), s.total ? ` (${s.total} endereços)` : "",
        ", dentro da rede ", forte(`${s.rede} / ${s.mascara}`), "."),
      P.el("p", {}, "Definido em ", cod(e.arquivo), `: o range na linha ${s.linha_range}`,
        s.linha_subnet ? `, dentro do bloco subnet que começa na linha ${s.linha_subnet}:` : "."),
      s.trecho ? P.pre(s.trecho) : null,
      P.el("p", {class: "dica"},
        "De .1 a .99 fica de fora, e é ali que estão os IPs fixos dos servidores (.1 gw, .2 srv-app, .3 srv-mail). " +
        "Assim o DHCP nunca entrega a um funcionário o IP de um servidor."));
  }

  function secaoCampos(e) {
    return P.secao(`O que cada campo do dhcpd.conf faz (lido agora de ${e.arquivo} no gw)`,
      P.tabela(["Campo", "Valor", "O que faz", "Efeito nas outras VMs"],
        e.campos.map(c => [
          [cod(c.campo), P.el("br"), P.el("span", {class: "dica"}, onde(c))],
          c.valor === null ? P.el("span", {class: "falha"}, "(não definido)")
                           : c.valor === "" ? "(ligado)" : cod(c.valor),
          c.faz || "—",
          c.efeito || "—",
        ])));
  }

  function secaoCliente(e) {
    const c = e.cliente;
    const titulo = `O que o cliente recebeu (VM 4${c.ip ? ", " + c.ip : ""})`;
    if (c.erro) {
      return P.secao(titulo, P.el("p", {class: "falha"}, c.erro), c.saida ? P.pre(c.saida) : null);
    }
    return P.secao(titulo,
      P.el("p", {class: "dica"}, "Lido agora no cliente com: ", c.comandos.map((x, i) => [i ? " · " : "", cod(x)]),
        ". Cada valor veio de uma opção do dhcpd.conf do gw."),
      P.tabela(["O quê", "No cliente", "Onde se vê", "Opção que originou (dhcpd.conf)", "Confere"],
        c.linhas.map(l => [
          l.item, l.cliente ? cod(l.cliente) : "—", cod(l.onde),
          [cod(l.campo), " ", l.configurado === null ? "(não definido)" : cod(l.configurado)],
          P.selo(l.confere, "sim", "não"),
        ])),
      P.el("p", {class: "dica"},
        "Quem escreve o /etc/resolv.conf e configura o IP e a rota é o dhclient do cliente, com as opções " +
        "que chegaram no DHCPACK. Elas ficam guardadas no lease do dhclient (último bloco de " +
        "/var/lib/dhcp/dhclient.enp0s3.leases, horários em UTC):"),
      P.pre(c.lease));
  }

  // Tabela do registro; com `antes` (linhas já vistas), marca as novas.
  function tabelaRegistro(linhas, antes) {
    return P.tabela(["Hora", "Mensagem", "Detalhe (como no registro)", "O que é"],
      linhas.map(r => {
        const nova = antes && !antes.has(r.linha);
        const hora = P.el("span", {style: "white-space: nowrap"}, nova ? forte(r.hora) : r.hora);
        const tipo = P.el("span", {style: "white-space: nowrap"}, cod(r.tipo), r.letra ? ` (${r.letra})` : "");
        return [nova ? [hora, " nova"] : hora, tipo, cod(r.detalhe), r.explica];
      }));
  }

  function secaoRegistro(e, antes) {
    const novas = antes ? e.registro.filter(r => !antes.has(r.linha)) : [];
    return P.secao("Últimas mensagens do servidor (o DORA)",
      P.el("p", {class: "dica"}, "Lido com ", cod("journalctl -u isc-dhcp-server -n 30 --no-pager -o short-iso"),
        " no gw, só as linhas DHCP. DORA = Discover, Offer, Request, ACK, sobre UDP (servidor 67, cliente 68)."),
      antes && novas.length ? [P.el("p", {}, forte(`Mensagens novas desde o clique (${novas.length}):`)),
                               tabelaRegistro(novas, null),
                               P.el("p", {}, "Registro completo (as novas estão marcadas):")] : null,
      antes && !novas.length ? P.el("p", {}, "Nenhuma mensagem nova desde o clique.") : null,
      e.registro.length ? tabelaRegistro(e.registro, antes)
                        : P.el("p", {}, "Nenhuma mensagem DHCP nas últimas 30 linhas do registro."));
  }

  function secaoLeases(e) {
    return P.secao("Clientes que receberam IP (leases ativos)",
      P.el("p", {class: "dica"}, "Lido de /var/lib/dhcp/dhcpd.leases no gw. O arquivo só cresce (cada renovação " +
        "acrescenta um bloco); vale o último bloco de cada IP. Horários na hora local do gw."),
      e.leases.length
        ? P.tabela(["IP", "MAC", "Nome", "Início", "Fim", "Restam"],
            e.leases.map(l => [
              l.e_o_cliente ? [cod(l.ip), " (VM 4)"] : cod(l.ip), cod(l.mac), l.nome || "—", l.inicio, l.fim,
              l.restam === null ? "—" : l.restam > 0 ? `${Math.floor(l.restam / 60)} min ${l.restam % 60} s` : "venceu",
            ]))
        : P.el("p", {class: "falha"}, "Nenhum lease ativo."));
  }

  P.registrar({
    id: "dhcp",
    async montar(el) {
      let e = await P.estado("dhcp");
      if (!e.lido) el.append(P.el("p", {class: "falha"}, `Não consegui ler ${e.arquivo} no gw.`));
      // Partes que mudam depois de renovar o IP: a tela lê o estado de novo e redesenha só elas.
      const cliente = P.el("div"), depois = P.el("div");
      const desenhar = antes => {
        cliente.replaceChildren(secaoCliente(e));
        depois.replaceChildren(secaoRegistro(e, antes), secaoLeases(e));
      };
      desenhar(null);
      el.append(
        secaoServidor(e),
        secaoEscopo(e),
        secaoCampos(e),
        cliente,
        P.secao("Renovar o IP do cliente",
          P.el("p", {class: "dica"}, "No fim, a tela lê de novo o registro do servidor e marca as mensagens " +
            "novas do DORA, logo abaixo."),
          P.botao("dhcp", "renovar", {
            depois: async () => {
              const antes = new Set(e.registro.map(r => r.linha));
              try { e = await P.estado("dhcp"); } catch (x) { return; }
              desenhar(antes);
            },
          })),
        depois,
        P.arquivos("dhcp"),
      );
    },
  });
})();
