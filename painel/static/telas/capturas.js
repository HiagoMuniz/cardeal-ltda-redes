// Tela "Capturas": um botão por captura do wireshark/capturar.sh, o resumo que o
// script imprime, o .pcapng para baixar e o que procurar em cada um no Wireshark.
{
  // O que procurar no Wireshark. Os números ("No.") são os das capturas entregues
  // (wireshark/README.md e apresentacao/roteiro.tex); numa captura nova eles podem mudar.
  const GUIA = {
    dhcp: {
      titulo: "DHCP",
      pergunta: "Item 2a do enunciado: o IP de origem e o de destino de cada mensagem do DHCP.",
      filtros: ["dhcp"],
      pacotes: [
        ["Release", "IP do cliente → 192.168.10.1: devolve o IP antigo (fica fora do DORA).", "1"],
        ["Discover", "0.0.0.0 → 255.255.255.255, em broadcast: o cliente ainda não tem IP nem sabe quem é o servidor.", "2"],
        ["Offer", "192.168.10.1 → IP oferecido. Em \"Dynamic Host Configuration Protocol\": Your (client) IP address e as opções "
                  + "1 (máscara), 3 (roteador), 6 (DNS), 15 (domínio), 28 (broadcast), 51 (concessão de 600 s) e 54 (servidor).", "3"],
        ["Request", "0.0.0.0 → 255.255.255.255: pede o IP oferecido.", "4"],
        ["ACK", "192.168.10.1 → IP do cliente: confirma a concessão.", "5"],
      ],
      nota: "Discover, Offer, Request e ACK têm o mesmo Transaction ID (na captura entregue, 0xc91f2069, com o IP 192.168.10.102). "
          + "Offer e ACK vão em unicast porque o cliente deixou o Broadcast flag desligado.",
    },
    dns: {
      titulo: "DNS",
      pergunta: "Item 2b do enunciado: qual nome foi consultado e quem respondeu.",
      filtros: ["dns"],
      pacotes: [
        ["Consulta", "IP do cliente → 192.168.10.1, UDP 53: tipo A de www.cardeal.local.", "1"],
        ["Resposta", "192.168.10.1 → cliente: o endereço 192.168.10.2. Em Flags, Authoritative: yes (o BIND do gw é o dono da zona).", "2"],
      ],
      nota: "Resposta: o nome consultado é www.cardeal.local, e quem respondeu é o 192.168.10.1, o BIND do gw.",
    },
    http: {
      titulo: "HTTP",
      pergunta: "Item 2c do enunciado: qual URL foi acessada.",
      filtros: ["tcp.port == 80"],
      pacotes: [
        ["SYN, SYN/ACK, ACK", "O handshake de três vias entre o cliente e a porta 80 do 192.168.10.2.", "1 a 3"],
        ["GET / HTTP/1.1", "Com Host: www.cardeal.local. Em \"Hypertext Transfer Protocol\": Full request URI = http://www.cardeal.local/.", "4"],
        ["HTTP/1.1 200 OK", "A resposta do Apache, com a página.", "6"],
        ["FIN/ACK e ACK", "Cada lado fecha a conexão.", "8 a 10"],
      ],
      nota: "Resposta: a URL é http://www.cardeal.local/, o Host mais o caminho /. Botão direito no GET → Seguir → Fluxo TCP "
          + "mostra o pedido e a página inteira. O resumo do script usa o filtro tcp.flags.syn==1 or http.",
    },
    email: {
      titulo: "E-mail",
      pergunta: "Item 2d do enunciado: qual parte iniciou a comunicação.",
      filtros: ["tcp.port == 25", "tcp.port == 143"],
      pacotes: [
        ["SYN, SYN/ACK, ACK", "O cliente abre a conexão com a porta 25 do 192.168.10.3.", "1 a 3"],
        ["220 mail.cardeal.local ESMTP", "O banner: no SMTP, quem fala primeiro é o servidor.", "4"],
        ["EHLO, MAIL FROM, RCPT TO, DATA", "Os comandos do swaks, de alice para bob.", "6, 9, 11 e 13"],
        ["A mensagem e 250 2.0.0 Ok: queued", "O texto do e-mail e a confirmação do Postfix.", "15 e 16"],
        ["IMAP (filtro tcp.port == 143)", "Saudação * OK do Dovecot, a1 LOGIN bob cardeal123 em texto puro (sem TLS) e o FETCH com a mensagem.", "25, 27 e 31"],
      ],
      nota: "Resposta em dois níveis: no TCP, quem inicia é o cliente (o SYN); no SMTP, quem fala primeiro é o servidor (o 220).",
    },
  };

  const cod = texto => P.el("code", {style: "white-space: pre-wrap"}, texto);
  // Tabela de duas colunas: [rótulo, valor]
  const ficha = pares => P.el("table", {}, P.el("tbody", {},
    pares.filter(Boolean).map(([k, v]) => P.el("tr", {}, P.el("th", {style: "font-weight: normal; white-space: nowrap"}, k), P.el("td", {}, v)))));

  // Depois da captura: o link do .pcapng e o resumo que o capturar.sh imprimiu.
  const resultado = (caixa, c, g, res) => {
    if (!res.ok || !res.arquivos.length) {
      caixa.replaceChildren(P.el("p", {class: "falha"}, "A captura não terminou. Veja a saída do script abaixo."));
      return;
    }
    const a = res.arquivos[0];
    const i = res.linhas.findIndex(l => l.startsWith("---- resumo"));
    const m = i >= 0 ? /\((\d+) pacotes\)/.exec(res.linhas[i]) : null;
    const resumo = [];
    for (const l of i >= 0 ? res.linhas.slice(i + 1) : []) {
      if (!l.trim()) break;
      resumo.push(l);
    }
    caixa.replaceChildren(
      P.el("p", {}, P.el("span", {class: "ok"}, "Captura pronta: "),
        P.el("a", {href: a.url, download: a.nome}, a.nome), m ? ` (${m[1]} pacotes)` : "",
        ". Baixe e abra no Wireshark (Arquivo → Abrir), com o filtro ", P.el("code", {}, g.filtros[0]), "."),
      P.el("p", {class: "dica"}, "Resumo que o script imprime (",
        P.el("code", {}, `tshark -r ${c.nome}.pcapng -Y "${c.exibir || "…"}"`), "):"),
      P.pre(resumo.join("\n")));
  };

  P.registrar({
    id: "capturas",
    async montar(el, info) {
      const e = await P.estado("capturas");
      const acoes = info.acoes || {};
      if (e.aviso) el.append(P.el("p", {class: "falha"}, "Atenção: " + e.aviso));

      el.append(P.secao("Como funciona",
        P.el("p", {}, "Cada botão roda no cliente (VM 4", e.cliente ? `, ${e.cliente}` : "", "), como root, o mesmo ",
          P.el("code", {}, "wireshark/capturar.sh"), " das capturas entregues: ele liga o ", P.el("code", {}, "tshark"),
          " com o filtro de captura, espera a captura começar, dispara o gatilho, para a captura e imprime um resumo. ",
          "Depois, o painel traz o ", P.el("code", {}, ".pcapng"), " para baixar e abrir no Wireshark."),
        P.el("p", {class: "dica"}, "O script grava o arquivo na pasta ", P.el("code", {}, e.pasta || "wireshark/"),
          " do cliente, no lugar do que estava lá (as capturas entregues continuam no repositório). ",
          "Os números de pacote abaixo são os da coluna \"No.\" nas capturas entregues; numa captura nova eles podem mudar, ",
          "e o tráfego de outros testes rodando ao mesmo tempo pode aparecer.")));

      const botoes = [];
      for (const c of e.capturas) {
        const g = GUIA[c.nome];
        if (!g || !acoes[c.nome]) continue;
        const saida = P.saida();
        const caixa = P.el("div");
        const b = P.botao("capturas", c.nome, {
          saida,
          depois: res => { resultado(caixa, c, g, res); botoes.forEach(o => { o.disabled = false; }); },
        });
        // Uma captura por vez: a DHCP derruba a rede do cliente, e as outras dependem dela.
        b.addEventListener("click", () => {
          caixa.replaceChildren();
          botoes.forEach(o => { if (o !== b) o.disabled = true; });
        });
        botoes.push(b);
        const arq = c.arquivo
          ? `${c.nome}.pcapng, ${c.arquivo.tamanho.toLocaleString("pt-BR")} bytes, gravado em ${c.arquivo.data}`
          : "ainda não existe";

        el.append(P.secao(`${g.titulo} (${c.nome}.pcapng)`,
          P.el("p", {}, g.pergunta),
          ficha([
            c.filtro ? ["Filtro de captura", cod(c.filtro)] : null,
            c.gatilho ? [`Gatilho (${c.funcao})`, cod(c.gatilho)] : null,
            c.exibir ? ["Filtro do resumo", cod(c.exibir)] : null,
            "arquivo" in c ? ["Arquivo no cliente", arq] : null,   // sem a chave: não deu para ler o cliente
          ]),
          P.el("div", {class: "acao"}, b, P.el("span", {class: "dica"}, " " + acoes[c.nome].descricao)),
          caixa,
          saida,
          P.el("p", {}, P.el("b", {}, "No Wireshark: "), "filtro de exibição ",
            g.filtros.map((f, i) => [i ? " e depois " : "", P.el("code", {}, f)]), "."),
          P.tabela(["Pacote", "O que olhar", "No. na captura entregue"],
            g.pacotes.map(([p, o, n]) => [P.el("b", {}, p), o, n])),
          P.el("p", {class: "dica"}, g.nota)));
      }

      const arquivos = P.arquivos("capturas");    // null se a tela não listar arquivos
      if (arquivos) el.append(arquivos);
    },
  });
}
