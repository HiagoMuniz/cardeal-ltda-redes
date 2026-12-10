// Tela "Rede": as 4 VMs, o diagrama e o gateway (interfaces, rotas, NAT e firewall).
P.registrar({
  id: "rede",
  async montar(el) {
    const e = await P.estado("rede");
    const servicosGw = Object.entries(e.servicos_gw).map(([s, st]) => [s, " ", P.selo(st === "active", st, st), " "]);
    el.append(
      P.secao("As 4 VMs",
        P.tabela(["VM", "IP", "Função", "No ar (ping a partir do gw)", "Serviços (porta TCP aberta)"],
          e.vms.map(v => [
            P.el("code", {}, v.vm), v.ip, v.papel, P.selo(v.no_ar, "sim", "não"),
            v.vm === "gw" ? P.el("span", {}, servicosGw, v.portas.map(p => [`${p.servico} ${p.porta} `, P.selo(p.ok), " "]))
                          : v.portas.length ? v.portas.map(p => [`${p.servico} ${p.porta} `, P.selo(p.ok), " "]) : "—",
          ])),
        P.el("p", {}, P.el("img", {class: "diagrama", src: "/static/topologia.png", alt: "Diagrama da rede",
                                    onerror: function () { this.remove(); }}))),
      P.secao("Rede do cliente", P.botao("rede", "testar")),
      P.secao("Gateway (gw)",
        P.el("p", {}, "Encaminhamento de pacotes (ip_forward): ", P.selo(e.ip_forward === "1", "ligado (1)", `desligado (${e.ip_forward || "?"})`)),
        P.el("p", {class: "dica"}, "Interfaces: enp0s3 é a WAN (NAT do VirtualBox), enp0s8 é a LAN."),
        P.pre(e.interfaces),
        P.el("p", {class: "dica"}, "Rotas:"), P.pre(e.rotas),
        P.el("p", {class: "dica"}, "NAT (tabela nat, POSTROUTING): a LAN sai para a internet com o IP da WAN."), P.pre(e.nat),
        P.el("p", {class: "dica"}, "Firewall (tabela filter, FORWARD): o que pode atravessar o gw."), P.pre(e.firewall)),
      P.arquivos("rede"),
    );
  },
});
