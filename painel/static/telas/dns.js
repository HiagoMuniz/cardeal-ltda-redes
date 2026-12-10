// Tela "DNS": o servidor BIND, as zonas (registros), as opções do named.conf.options,
// os testes 7 a 11 do testar.sh e uma consulta dig livre, rodados no cliente.
(() => {
  "use strict";

  const cod = texto => P.el("code", {}, texto);

  // Resumo de uma saída completa do dig: status, flag aa e quem respondeu.
  function resumoDig(linhas) {
    const t = linhas.join("\n");
    const status = (t.match(/status: (\w+)/) || [])[1];
    if (!status) return null;
    const flags = ((t.match(/;; flags: ([^;]*);/) || [])[1] || "").split(/\s+/);
    const servidor = (t.match(/;; SERVER: (\S+)/) || [])[1] || "?";
    const respostas = ((t.match(/ANSWER: (\d+)/) || [])[1]) || "0";
    const aa = flags.includes("aa");
    const sentido = {
      NOERROR: "a pergunta foi respondida",
      NXDOMAIN: "o nome não existe",
      REFUSED: "o servidor recusou (fora da ACL)",
      SERVFAIL: "o servidor não conseguiu resolver",
    }[status] || "";
    return P.el("p", {},
      "Status: ", P.selo(status === "NOERROR", status, status), sentido ? ` (${sentido})` : "",
      ` · respostas: ${respostas}`,
      " · autoritativa (flag aa): ", aa ? "sim, veio do arquivo de zona do gw" : "não, veio dos forwarders ou do cache",
      " · respondido por ", cod(servidor));
  }

  function secaoServidor(e) {
    return P.secao("Servidor (BIND9 no gw)",
      P.el("p", {}, "Serviço named: ", P.selo(e.servico === "active", e.servico, e.servico),
        " · configuração válida (", cod("named-checkconf"), "): ", P.selo(e.checkconf.ok, "sim", "não")),
      e.checkconf.ok ? null : P.pre(e.checkconf.saida),
      P.el("p", {}, "Escutando agora na porta 53: ",
        e.escuta.length ? e.escuta.map((x, i) => [i ? ", " : "", cod(x.endereco), ` (${x.protocolos.join(" e ")})`])
                        : P.el("span", {class: "falha"}, "em nenhum endereço"),
        P.el("span", {class: "dica"}, "  (", cod("ss -lntu 'sport = :53'"), ")")),
      P.el("p", {class: "dica"},
        "O cliente pergunta a 192.168.10.1 porque recebeu este DNS do DHCP (option domain-name-servers, " +
        "tela DHCP). Para cardeal.local o gw é autoritativo: a resposta sai dos arquivos de zona abaixo, " +
        "com a flag aa. Para nomes de fora, ele repassa aos forwarders."));
  }

  function secaoZona(z, arquivoZonas) {
    const titulo = z.reversa ? `Zona reversa ${z.nome} (IP para nome)` : `Zona direta ${z.nome} (nome para IP)`;
    return P.secao(titulo,
      P.el("p", {class: "dica"},
        `Declarada em ${arquivoZonas} (linha ${z.linha}) como `, cod(`type ${z.tipo}`),
        ` (servidor primário). Arquivo `, cod(z.arquivo), z.serial ? `, serial ${z.serial}` : "",
        ". Registros lidos com ", cod(`named-checkzone -D ${z.nome} ${z.arquivo}`), ": ",
        P.selo(z.ok, "zona válida", "zona com erro")),
      z.reversa ? P.el("p", {class: "dica"},
        "10.168.192 é a rede 192.168.10 escrita ao contrário: o DNS lê o nome do mais geral (direita) " +
        "para o mais específico (esquerda). O nome 2.10.168.192.in-addr.arpa. é o IP 192.168.10.2.") : null,
      z.saida ? P.pre(z.saida) : null,
      z.registros.length
        ? P.tabela(["Nome", "Tipo", "Valor", "O que quer dizer"],
            z.registros.map(r => [cod(r.nome), r.tipo, cod(r.valor), r.explica]))
        : P.el("p", {class: "falha"}, "Nenhum registro lido."),
      z.reversa ? null : P.el("p", {class: "dica"},
        "Nome terminado em ponto é completo; sem o ponto, o BIND acrescenta o domínio da zona. " +
        "A cada edição do arquivo, o serial precisa subir."));
  }

  function secaoOpcoes(e) {
    return P.secao(`Opções do BIND (lidas agora de ${e.arquivo_opcoes} no gw)`,
      P.tabela(["Opção", "Valor", "O que faz"],
        e.opcoes.map(o => [
          [cod(o.opcao), P.el("br"), P.el("span", {class: "dica"}, o.linha ? `linha ${o.linha}` : "não está no arquivo")],
          o.valor === null ? P.el("span", {class: "falha"}, "(não definida)") : cod(o.valor),
          o.faz,
        ])));
  }

  function secaoTestes(e) {
    const saida = P.saida();
    const linhas = e.testes.map(t => {
      const resultado = P.el("span", {}, "—");
      const botao = P.botao("dns", t.id, {
        saida, texto: "Rodar",
        depois: res => {
          // Mesmo critério do testar.sh: alguma linha da saída casa com a regex esperada.
          const re = new RegExp(t.esperado);
          const ok = res.linhas.some(l => re.test(l));
          resultado.replaceChildren(P.selo(ok, "ok", "falhou"));
          if (t.id === "www") { const r = resumoDig(res.linhas); if (r) saida.append(r); }
          saida.append(P.el("p", {}, `Teste ${t.numero} — esperado (regex do testar.sh): `, cod(t.esperado),
                                     " → ", P.selo(ok, "ok", "falhou")));
        },
      });
      return [String(t.numero), cod(t.comando), t.mostra, botao, resultado];
    });
    return P.secao("Testes 7 a 11 do testar.sh (rodam no cliente)",
      P.el("p", {class: "dica"}, "Os mesmos comandos do relatorio/testar.sh. O resultado é conferido com a mesma " +
        "regex do script."),
      P.tabela(["#", "Comando", "O que mostra", "", "Resultado"], linhas),
      saida);
  }

  function secaoConsulta() {
    const nome = P.el("input", {value: "www.cardeal.local", size: 30});
    const tipo = P.el("select", {}, ["A", "MX", "NS", "SOA", "PTR"].map(t => P.el("option", {value: t}, t)));
    tipo.addEventListener("change", () => {
      if (tipo.value === "PTR" && !/^\d+\.\d+\.\d+\.\d+$/.test(nome.value.trim())) nome.value = "192.168.10.2";
    });
    const saida = P.saida();
    return P.secao("Consultar um nome (dig no cliente)",
      P.el("p", {class: "dica"}, "Nome de domínio ou, para PTR, um IP (o painel usa dig -x). " +
        "Ex.: arquivos.cardeal.local, cardeal.local (MX, NS, SOA), google.com."),
      P.el("div", {class: "campos"},
        P.el("label", {}, "Nome ", nome), P.el("label", {}, "Tipo ", tipo),
        P.botao("dns", "consultar", {
          saida,
          params: () => ({nome: nome.value.trim(), tipo: tipo.value}),
          depois: res => { const r = resumoDig(res.linhas); if (r) saida.append(r); },
        })),
      saida);
  }

  P.registrar({
    id: "dns",
    async montar(el) {
      const e = await P.estado("dns");
      el.append(
        secaoServidor(e),
        ...e.zonas.map(z => secaoZona(z, e.arquivo_zonas)),
        secaoOpcoes(e),
        secaoTestes(e),
        secaoConsulta(),
        P.arquivos("dns"),
      );
    },
  });
})();
