// Tela "Site": o Apache do srv-app. A página como o cliente recebe, os VirtualHosts
// (sites-enabled e o cardeal.conf explicado), o teste 12 do testar.sh e os últimos
// acessos do log do site, que se atualizam depois de cada botão.

// Separa a saída do "curl -v": "> " é o que o cliente mandou, "< " é a resposta
// (status e cabeçalhos), "* " e "{ [" são avisos do próprio curl; o resto é o corpo.
function siteLerCurl(linhas) {
  const r = {pedido: [], status: "", cabecalhos: [], corpo: []};
  for (const l of linhas) {
    if (/^>( |$)/.test(l)) {
      if (l.slice(2)) r.pedido.push(l.slice(2));
    } else if (/^<( |$)/.test(l)) {
      const t = l.slice(2);
      if (!t) continue;
      if (!r.status) { r.status = t; continue; }
      const i = t.indexOf(":");
      r.cabecalhos.push([t.slice(0, i), t.slice(i + 1).trim()]);
    } else if (!/^\* /.test(l) && !/^[{}] \[/.test(l)) {
      r.corpo.push(l);
    }
  }
  while (r.corpo.length && !r.corpo[r.corpo.length - 1].trim()) r.corpo.pop();
  return r;
}

// Separa a saída do botão "Pedir pelo NAT": primeiro o "dig +short" (IPs, ou nomes
// terminados em "." quando há CNAME), depois os cabeçalhos do curl (a linha de status
// "HTTP/... 200" e "nome: valor") e, no fim, a linha "(conectou em IP, porta N)".
function siteLerFora(linhas) {
  const r = {dns: [], status: "", cabecalhos: [], ip: "", porta: ""};
  let noCurl = false;
  for (const l of linhas) {
    let m;
    if ((m = l.match(/^\(conectou em ([^,]*), porta (\d*)\)$/))) { r.ip = m[1]; r.porta = m[2]; }
    else if (/^HTTP\/[\d.]+ \d{3}/.test(l)) { noCurl = true; if (!r.status) r.status = l.trim(); }
    else if (noCurl && l.includes(":")) {
      const i = l.indexOf(":");
      r.cabecalhos.push([l.slice(0, i), l.slice(i + 1).trim()]);
    } else if (!noCurl && l.trim()) r.dns.push(l.trim());
  }
  return r;
}

// Códigos de saída do curl mais comuns quando a internet não responde.
const SITE_ERROS_CURL = {
  6: "o nome não foi resolvido: o DNS não achou o site (o nome está certo? o notebook tem internet?).",
  7: "a conexão foi recusada: o servidor existe, mas não aceita conexões nessa porta.",
  28: "tempo esgotado: nenhuma resposta em 10 s (o notebook está sem internet?).",
  35: "erro no TLS (HTTPS): a conexão segura não foi negociada.",
  60: "certificado HTTPS inválido. Se for em vários sites, confira o relógio da VM (date).",
};

P.registrar({
  id: "site",
  async montar(el) {
    let e = await P.estado("site");
    const b = e.blocos;
    const noSrvApp = chave => P.el("p", {class: "dica"}, "No srv-app: ", P.el("code", {}, b[chave].comando));

    // ------------------------------------------------ últimos acessos (log do site)
    const secaoLog = (est, antes) => P.secao("Últimos acessos (log do site)",
      P.el("p", {class: "dica"}, `${est.log} no srv-app, o CustomLog do cardeal.conf. O IP de origem é quem `,
        "fez a requisição: o cliente aparece com o IP que recebeu do DHCP",
        est.ip_cliente ? ` (agora ${est.ip_cliente}).` : "."),
      est.acessos.length
        ? P.tabela(["Quando", "IP de origem", "Requisição", "Código", "Bytes", "Programa"],
            est.acessos.map(a => {
              const novo = antes && !antes.has(a.linha);
              return [novo ? P.el("b", {}, a.quando + " (novo)") : a.quando,
                      [P.el("code", {}, a.ip), a.origem ? ` ${a.origem}` : ""],
                      P.el("code", {}, a.requisicao), a.codigo, a.bytes, a.programa];
            }))
        : P.el("p", {}, "Nenhum acesso no log (ele recomeça vazio quando o logrotate o troca)."),
      P.el("p", {class: "dica"}, "No srv-app: ", P.el("code", {}, est.blocos.log.comando)));
    let secLog = secaoLog(e, null);
    const atualizarLog = async () => {
      try {
        const novo = await P.estado("site");
        const s = secaoLog(novo, new Set(e.acessos.map(a => a.linha)));
        secLog.replaceWith(s);
        secLog = s;
        e = novo;
      } catch (err) {
        secLog.append(P.el("p", {class: "falha"}, "Não consegui ler o log de novo: " + err.message));
      }
    };

    // ------------------------------------------------ a página como o cliente recebe
    const endereco = P.el("select", {}, e.enderecos.map(x => P.el("option", {value: x.endereco}, `${x.endereco} (${x.rotulo})`)));
    const resultado = P.el("div");
    const saidaPagina = P.saida();
    const mostrarPagina = res => {
      const r = siteLerCurl(res.linhas);
      if (!r.status) {
        resultado.replaceChildren(P.el("p", {class: "falha"}, "O cliente não recebeu resposta HTTP (ver a saída abaixo)."));
        return;
      }
      resultado.replaceChildren(
        P.el("p", {class: "dica"}, "O que o cliente mandou (linhas \"> \" do curl). O Host: é o nome que o Apache compara com o ServerName:"),
        P.pre(r.pedido.join("\n")),
        P.el("p", {class: "dica"}, "O que o srv-app respondeu (linhas \"< \" do curl):"),
        P.tabela(["Cabeçalho", "Valor"], [[P.el("b", {}, "Status"), P.el("b", {}, r.status)],
                                         ...r.cabecalhos.map(([k, v]) => [P.el("code", {}, k), v])]),
        P.el("p", {class: "dica"}, "O HTML recebido, desenhado aqui sem rodar scripts:"),
        P.el("iframe", {sandbox: true, srcdoc: r.corpo.join("\n"), title: "Página recebida pelo cliente",
                        style: "width:100%; height:620px; border:1px solid #bbb; background:#fff"}));
    };
    const botaoPagina = P.botao("site", "pagina", {
      saida: saidaPagina,
      params: () => ({endereco: endereco.value}),
      depois: async res => { mostrarPagina(res); await atualizarLog(); },
    });

    // ------------------------------------------------ sites de fora da rede (NAT)
    const livre = P.el("input", {size: 45, value: "portal.ufpel.edu.br", placeholder: "portal.ufpel.edu.br"});
    const resultadoFora = P.el("div");
    const saidaFora = P.saida();
    const mostrarFora = res => {
      const r = siteLerFora(res.linhas);
      if (!r.status) {
        const motivo = SITE_ERROS_CURL[res.codigo];
        resultadoFora.replaceChildren(P.el("p", {class: "falha"},
          "O cliente não recebeu resposta" + (motivo ? ": " + motivo : " (ver a saída abaixo).")));
        return;
      }
      const codigo = +r.status.split(" ")[1];
      const local = r.cabecalhos.find(([k]) => k.toLowerCase() === "location");
      resultadoFora.replaceChildren(
        P.tabela(["Passo", "Resultado"], [
          ["1. DNS: o cliente pergunta ao gw (192.168.10.1), que repassa aos forwarders",
           r.dns.length ? P.el("code", {}, r.dns.join(" → ")) : "(sem resposta do dig)"],
          ["2. Conexão: o cliente abre TCP com o servidor; se ele é de fora, o pacote vai pelo gateway padrão (o gw)",
           r.ip ? [P.el("code", {}, `${r.ip}, porta ${r.porta}`), " ",
                   r.ip.startsWith("192.168.10.")
                     ? P.el("span", {class: "dica"}, "dentro da rede da Cardeal: vai direto pela LAN, sem passar pelo NAT")
                     : P.selo(true, "fora da rede da Cardeal: passou pelo NAT do gw")] : "?"],
          ["3. HTTP: a resposta do site", [P.el("b", {}, r.status), " ",
           P.selo(codigo < 400, "o site respondeu", "o site respondeu com erro")]],
        ]),
        codigo >= 300 && codigo < 400 && local
          ? P.el("p", {class: "dica"}, `${codigo} = redirecionamento: o site manda pedir outro endereço (cabeçalho Location): `,
              P.el("code", {}, local[1]), ". Mesmo assim, a resposta mostra que o caminho até a internet funcionou.")
          : "",
        P.el("details", {}, P.el("summary", {}, `Todos os cabeçalhos da resposta (${r.cabecalhos.length})`),
          P.tabela(["Cabeçalho", "Valor"], r.cabecalhos.map(([k, v]) => [P.el("code", {}, k), v]))));
    };
    const botaoFora = P.botao("site", "fora", {
      saida: saidaFora,
      params: () => ({endereco: livre.value}),
      depois: mostrarFora,
    });

    // ------------------------------------------------ teste 12 do testar.sh
    const saida12 = P.saida();
    const conferencia = P.el("p");
    const botao12 = P.botao("site", "teste12", {
      saida: saida12,
      depois: async res => {
        const achou = res.linhas.some(l => /< HTTP\/1\.1 200 OK/.test(l));
        conferencia.replaceChildren("Esperado pelo testar.sh: ", P.el("code", {}, "< HTTP/1.1 200 OK"), " ",
                                    P.selo(achou, "encontrado", "não encontrado"));
        await atualizarLog();
      },
    });

    const servico = b.servico.saida.trim();
    el.append(
      e.erro ? P.el("p", {class: "falha"}, "Não consegui ler o srv-app: " + e.erro) : "",
      P.el("p", {},
        "Apache no srv-app (192.168.10.2): ", P.selo(servico === "active", "ativo", servico || "?"),
        " · configuração (apache2ctl configtest): ", P.selo(/Syntax OK/.test(b.configtest.saida), "Syntax OK", "com erro"),
        " · porta TCP 80: ", P.selo(b.porta.saida.trim() !== "", "escutando", "fechada")),

      P.secao("A página como o cliente recebe",
        P.el("p", {class: "dica"}, "O cliente (VM 4) pede a página com o curl, como um navegador faria: ",
          "DNS no gw, conexão TCP na porta 80 do srv-app, GET / e a resposta."),
        P.el("div", {class: "campos"}, P.el("label", {}, "Endereço ", endereco), botaoPagina),
        resultado, saidaPagina),

      P.secao("Sites de fora da rede (pelo NAT do gw)",
        P.el("p", {class: "dica"}, "O cliente pede um site da internet, como um navegador faria. O pedido sai pelo gateway ",
          "padrão (o gw, 192.168.10.1); no gw, o MASQUERADE troca o IP de origem do cliente pelo IP da WAN (10.0.2.15), e o ",
          "NAT do VirtualBox leva o pacote até a internet pela placa do notebook. A resposta volta pelo mesmo caminho: ",
          "o FORWARD do gw deixa entrar porque é resposta de uma conexão que o cliente abriu (conntrack). ",
          "O painel mostra só os cabeçalhos da resposta; a página em si não é desenhada aqui."),
        P.el("div", {class: "campos"}, P.el("label", {}, "Endereço ", livre), botaoFora,
          P.el("span", {class: "dica"}, " Ex.: portal.ufpel.edu.br, https://example.com, www.google.com")),
        resultadoFora, saidaFora),

      P.secao("VirtualHost por nome",
        P.el("p", {}, "Vários sites podem dividir o mesmo IP e a mesma porta 80. Para escolher qual responde, ",
          "o Apache compara o cabeçalho ", P.el("code", {}, "Host:"), " da requisição (o nome que o cliente pediu) com o ",
          P.el("code", {}, "ServerName"), " de cada VirtualHost. Se nenhum bater, por exemplo pedindo pelo IP, vale o ",
          "primeiro VirtualHost da porta 80. Como o site padrão do Debian (", P.el("code", {}, "000-default"),
          ") está desativado, o primeiro e único é o da Cardeal."),
        P.el("p", {class: "dica"}, "VirtualHosts que o Apache carregou:"), noSrvApp("vhosts"), P.pre(b.vhosts.saida),
        P.el("p", {class: "dica"}, "Ativar um site é criar um link em sites-enabled/ (a2ensite); desativar é apagar o link ",
          "(a2dissite). O Apache só lê o que está em sites-enabled/."),
        P.tabela(["Site (sites-available/)", "Em sites-enabled/", "O que é"],
          e.sites.map(s => [P.el("code", {}, s.nome), s.ativo ? "ativo" : "desativado", s.explicacao])),
        noSrvApp("ativos"), P.pre(b.ativos.saida),
        P.el("p", {class: "dica"}, "O cardeal.conf, linha por linha (sem os comentários):"),
        P.tabela(["Diretiva", "Valor", "O que faz"],
          e.diretivas.map(d => [P.el("code", {}, d.diretiva), P.el("code", {}, d.valor), d.explicacao]))),

      P.secao("Teste 12 do testar.sh (http)",
        P.el("div", {class: "acao"}, botao12, P.el("span", {class: "dica"}, " O mesmo comando do relatorio/testar.sh, rodado no cliente. Depois, o acesso novo aparece no log abaixo.")),
        saida12, conferencia),

      secLog,
      P.arquivos("site"),
    );
  },
});
