// Tela "E-mail": Postfix e Dovecot no srv-mail; enviar e ler mensagens a partir do cliente.
(() => {
  const USUARIOS = ["alice", "bob"];

  const escolher = padrao => P.el("select", {}, USUARIOS.map(u => P.el("option", {value: u, selected: u === padrao}, u)));
  const esperar = ms => new Promise(ok => setTimeout(ok, ms));
  const detalhes = (titulo, ...filhos) => P.el("details", {}, P.el("summary", {}, titulo), ...filhos);

  // Saída do IMAP com FETCH dos cabeçalhos: {login, total, msgs: [{n, de, assunto, data}]}.
  function lerCaixa(linhas) {
    const r = {login: null, total: null, msgs: []};
    let atual = null, campo = null;
    for (const l of linhas) {
      let m;
      if ((m = l.match(/^a1 (OK|NO|BAD)/))) r.login = m[1] === "OK";
      else if ((m = l.match(/^\* (\d+) EXISTS/))) r.total = +m[1];
      else if ((m = l.match(/^\* (\d+) FETCH /))) { atual = {n: +m[1], de: "", assunto: "", data: ""}; r.msgs.push(atual); campo = null; }
      else if (atual && l === ")") atual = null;
      else if (atual && (m = l.match(/^(From|Subject|Date):\s*(.*)$/i))) {
        campo = {from: "de", subject: "assunto", date: "data"}[m[1].toLowerCase()];
        atual[campo] = m[2];
      } else if (atual && campo && /^\s+\S/.test(l)) atual[campo] += " " + l.trim();   // cabeçalho dobrado
    }
    return r;
  }

  // Registro do srv-mail, com as entregas (status=sent) em verde e as que falharam em vermelho.
  function registro(texto) {
    const linhas = (texto || "").split("\n").filter(l => l.trim());
    if (!linhas.length) return P.pre("");
    const pre = P.el("pre", {}, linhas.map(l => [
      /status=sent/.test(l) ? P.el("span", {class: "ok"}, l)
        : /status=(bounced|deferred)|authentication failed|auth failed/i.test(l) ? P.el("span", {class: "falha"}, l) : l,
      "\n"]));
    requestAnimationFrame(() => { pre.scrollTop = pre.scrollHeight; });   // a linha mais nova fica à vista
    return pre;
  }

  function situacao(e) {
    const ativo = u => P.selo(e.servicos[u] === "active", e.servicos[u] || "?", e.servicos[u] || "?");
    const porta = p => [`${p} `, P.selo(e.portas[p], "escutando", "fechada")];
    const mxOk = /^10 mail\.cardeal\.local\.$/.test(e.dns.mx), aOk = e.dns.a === "192.168.10.3";
    return [
      P.tabela(["Serviço", "Unidade (systemd)", "Estado", "Porta TCP"], [
        ["Postfix: SMTP (recebe e entrega)", P.el("code", {}, "postfix@-"), ativo("postfix@-"), porta(25)],
        ["Dovecot: IMAP e POP3 (leitura)", P.el("code", {}, "dovecot"), ativo("dovecot"), [porta(143), " · ", porta(110)]],
      ]),
      detalhes("Quem escuta nas portas (ss -ltnp no srv-mail)", P.pre(e.ss)),
      P.el("p", {}, "No DNS do gw: ",
        P.el("code", {}, "MX cardeal.local"), " → ", P.el("code", {}, e.dns.mx || "(sem resposta)"), " ", P.selo(mxOk), " e ",
        P.el("code", {}, "mail.cardeal.local"), " → ", P.el("code", {}, e.dns.a || "(sem resposta)"), " ", P.selo(aOk)),
      P.el("p", {class: "dica"},
        "É assim que um servidor de fora acharia o nosso: MX do domínio → nome → IP → TCP 25. O cliente usa o mesmo ",
        "nome, mail.cardeal.local, para SMTP, IMAP e POP3. Comandos: ", P.el("code", {}, e.dns.cmd_mx), " e ",
        P.el("code", {}, e.dns.cmd_a), " (no gw)."),
      P.tabela(["Caixa", "Endereço", "Em ~/Maildir/new (ainda não vistas)", "Em ~/Maildir/cur (já vistas por IMAP)"],
        e.caixas.map(c => [c.usuario, `${c.usuario}@cardeal.local`, String(c.new), String(c.cur)])),
    ];
  }

  function entregas(e) {
    return [
      e.entregas.length
        ? P.tabela(["Hora", "Fila", "De", "Para", "Veio de (IP)", "Resultado"],
            e.entregas.flatMap(m => m.para.map(d => [d.hora, P.el("code", {}, m.fila), m.de || "—", d.para, m.origem || "—",
              [P.selo(d.status === "sent", "status=sent", "status=" + d.status), " ", d.detalhe]])))
        : P.el("p", {class: "dica"}, "Nenhuma entrega no registro recente."),
      P.el("p", {class: "dica"}, `As ${e.registro_mostradas} linhas mais recentes do registro (a última no fim):`),
      registro(e.registro),
      P.el("p", {class: "dica"}, "Comando, no srv-mail: ", P.el("code", {}, e.registro_cmd), ". No Debian 12 o Postfix roda ",
        "na unidade postfix@- (a postfix.service só dispara a instância), por isso journalctl -u postfix fica vazio. ",
        "As conexões do gw (192.168.10.1) que abrem e fecham sem comando são o teste de porta da tela Rede e ficam de fora."),
    ];
  }

  P.registrar({
    id: "email",
    async montar(el) {
      let e = await P.estado("email");
      if (e.erro) { el.append(P.el("p", {class: "falha"}, "srv-mail: " + e.erro), P.arquivos("email")); return; }

      // Partes que mudam depois de cada botão (as mensagens novas e o registro).
      const caixaSituacao = P.el("div"), caixaEntregas = P.el("div");
      const desenhar = () => {
        caixaSituacao.replaceChildren(...situacao(e));
        caixaEntregas.replaceChildren(...entregas(e));
      };
      const recarregar = async (ms = 0) => {
        if (ms) await esperar(ms);
        try {
          const novo = await P.estado("email");
          if (!novo.erro) { e = novo; desenhar(); }
        } catch (err) { /* fica o que já estava na tela */ }
      };
      desenhar();

      // ------------------------------------------------ escrever
      const hora = new Date().toLocaleTimeString("pt-BR");
      const de = escolher("alice"), para = escolher("bob");
      const assunto = P.el("input", {size: 50, value: `Teste do painel ${hora}`});
      const corpo = P.el("textarea", {rows: 3, cols: 70}, "Mensagem enviada pelo painel da Cardeal.");
      const escrever = P.secao("Escrever e-mail (SMTP, do cliente)",
        P.el("div", {class: "campos"}, P.el("label", {}, "De ", de, "@cardeal.local"), P.el("label", {}, "Para ", para, "@cardeal.local")),
        P.el("div", {class: "campos"}, P.el("label", {}, "Assunto ", assunto)),
        P.el("div", {class: "campos"}, P.el("label", {style: "vertical-align: top"}, "Texto "), corpo),
        P.botao("email", "enviar", {
          params: () => ({de: de.value, para: para.value, assunto: assunto.value, texto: corpo.value}),
          depois: () => recarregar(2000),          // dá tempo de o Postfix entregar no Maildir (como o sleep 2 do testar.sh)
        }),
        P.el("p", {class: "dica"},
          `O cliente (${e.cliente || "sem lease"}) abre a conexão com mail.cardeal.local na TCP 25. Na saída do swaks, `,
          "\"<-\" é o que o servidor responde e \"->\" é o que o cliente manda: 220 (o servidor fala primeiro), EHLO, ",
          "MAIL FROM, RCPT TO, DATA (354), a mensagem terminada por uma linha com \".\", 250 Ok: queued e QUIT (221). ",
          "É o mesmo diálogo da captura email.pcapng. Códigos: 2xx ok, 3xx continue, 4xx erro temporário, 5xx erro definitivo."));

      // ------------------------------------------------ caixa de entrada (IMAP)
      const leitor = escolher("bob");
      let lido = "bob";                              // de quem é a lista mostrada
      const lista = P.el("div");
      const saidaAbrir = P.saida();
      const numero = P.el("input", {size: 5, inputmode: "numeric"});
      const botaoAbrir = n => P.botao("email", "abrir", {
        params: () => ({usuario: lido, n: String(n)}), saida: saidaAbrir, texto: "Abrir",
        depois: () => recarregar(),
      });
      const imap = P.secao("Caixa de entrada (IMAP, do cliente)",
        P.el("div", {class: "campos"}, P.el("label", {}, "Usuário ", leitor)),
        P.botao("email", "caixa", {
          params: () => { lido = leitor.value; return {usuario: lido}; },
          depois: res => {
            const c = lerCaixa(res.linhas);
            if (c.login === false) { lista.replaceChildren(P.el("p", {class: "falha"}, "Login recusado pelo Dovecot.")); return recarregar(); }
            const msgs = c.msgs.slice().reverse().slice(0, 10);
            const total = c.total ?? c.msgs.length;
            lista.replaceChildren(
              P.el("p", {}, `Caixa de ${lido}@cardeal.local: ${total} mensage${total === 1 ? "m" : "ns"}`,
                !msgs.length ? "." : c.msgs.length > msgs.length ? ` (as ${msgs.length} mais recentes, a mais nova primeiro).`
                                                                 : " (a mais nova primeiro)."),
              msgs.length ? P.tabela(["Nº", "De", "Assunto", "Data", ""],
                msgs.map(m => [String(m.n), m.de, m.assunto, m.data, botaoAbrir(m.n)])) : null);
            return recarregar();
          },
        }),
        lista,
        P.el("div", {class: "campos"}, P.el("label", {}, "Abrir mensagem nº ", numero),
          P.botao("email", "abrir", {
            params: () => { lido = leitor.value; return {usuario: lido, n: numero.value}; },
            saida: saidaAbrir, texto: "Abrir", depois: () => recarregar(),
          }),
          P.el("span", {class: "dica"}, " " + P.info.email.acoes.abrir.descricao)),
        saidaAbrir,
        P.el("p", {class: "dica"},
          "Os comandos IMAP vão numerados (a1, a2...), e o servidor responde com o mesmo número: a1 OK Logged in. ",
          "SELECT INBOX diz quantas mensagens existem (* N EXISTS). O login vai em texto puro (ssl = no no Dovecot)."));

      // ------------------------------------------------ POP3
      const leitorPop = escolher("bob");
      const resumoPop = P.el("p");
      const pop3 = P.secao("POP3 (do cliente)",
        P.el("div", {class: "campos"}, P.el("label", {}, "Usuário ", leitorPop)),
        P.botao("email", "pop3", {
          params: () => ({usuario: leitorPop.value}),
          depois: res => {
            const stat = res.linhas.map(l => l.match(/^\+OK (\d+) (\d+)$/)).find(Boolean);
            resumoPop.replaceChildren(...(stat
              ? ["STAT: ", P.selo(true, `${stat[1]} mensagens, ${stat[2]} bytes`), ` na caixa de ${leitorPop.value}.`]
              : [P.selo(false, "", "Sem resposta ao STAT.")]));
            return recarregar();
          },
        }),
        resumoPop,
        P.el("p", {class: "dica"},
          "POP3 responde +OK ou -ERR a cada comando. STAT devolve quantas mensagens há e o tamanho total em bytes. ",
          "No POP3 o normal é baixar e apagar do servidor; no IMAP as mensagens ficam no servidor, em pastas."));

      // ------------------------------------------------ configuração
      const tabelaPostfix = P.tabela(["Campo", "Valor em uso", "O que faz"], e.postfix.map(c => [
        P.el("code", {}, c.campo),
        c.valor === undefined || c.valor === null ? P.selo(false, "", "não definido")
          : [P.el("code", {}, c.valor === "" ? "(vazio)" : c.valor),
             c.valor !== c.setup ? P.el("span", {class: "falha"}, ` (o setup grava ${c.setup || "vazio"})`) : null],
        c.explica,
      ]));
      const tabelaDovecot = P.tabela(["Campo", "Valor em uso", "O que faz"], e.dovecot.map(c => [
        P.el("code", {}, c.campo),
        c.valor === undefined || c.valor === null ? P.selo(false, "", "não lido")
          : [P.el("code", {}, c.valor),
             c.arquivo !== null && c.arquivo !== undefined && c.arquivo !== c.valor
               ? P.el("span", {class: "falha"}, ` (no local.conf: ${c.arquivo})`) : null],
        c.explica,
      ]));

      el.append(
        P.secao("Servidor de e-mail (srv-mail, 192.168.10.3)", caixaSituacao),
        escrever,
        imap,
        pop3,
        P.secao("Últimas entregas no servidor (registro do srv-mail)", caixaEntregas),
        P.secao("Postfix: /etc/postfix/main.cf",
          P.el("p", {class: "dica"}, "Lidos agora com postconf -n no srv-mail. São os parâmetros que o email/setup-postfix.sh ",
            "grava no main.cf com postconf -e, na mesma ordem."),
          tabelaPostfix,
          detalhes("Outros valores do main.cf (vêm do pacote do Debian; o setup não muda)", P.pre(e.postfix_outros))),
        P.secao("Dovecot: /etc/dovecot/local.conf",
          P.el("p", {class: "dica"}, "Campos do local.conf, com o valor em uso lido pelo doveconf no srv-mail. O dovecot.conf ",
            "do Debian inclui o local.conf por último, então estes valores vencem os do conf.d/. As duas últimas linhas ",
            "(autenticação) são do Debian e o setup não muda."),
          tabelaDovecot,
          detalhes("Configuração efetiva completa (doveconf -n)", P.pre(e.doveconf_n))),
        P.arquivos("email"),
      );
    },
  });
})();
