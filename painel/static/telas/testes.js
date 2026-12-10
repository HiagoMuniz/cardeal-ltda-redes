// Tela "Testes": o checklist do relatorio/testar.sh, rodado no cliente, com a tabela
// preenchida ao vivo, e as evidências (RESUMO.md e o .txt de cada teste).
{
  // Linha que o testar.sh imprime a cada teste: "7   dns-www   ✅ ok" ou "... ❌ FALHOU"
  const LINHA_TESTE = /^(\d+)\s+(\S+)\s+.*\b(ok|FALHOU)\s*$/;
  const PLACAR = /^==> (\d+)\/(\d+) testes ok/;
  // Linha da tabela do RESUMO.md: | 7 | dns-www | `dig www.cardeal.local` | ✅ ok |
  const LINHA_RESUMO = /^\|\s*(\d+)\s*\|\s*([^|]+?)\s*\|\s*`(.*)`\s*\|\s*(.+?)\s*\|\s*$/;
  const PLACAR_RESUMO = /\*\*(\d+)\/(\d+) testes ok\.\*\*/;

  // Comando longo quebra de linha dentro da célula (o CSS comum deixa `td code` sem quebra).
  const cod = texto => P.el("code", {style: "white-space: pre-wrap; overflow-wrap: anywhere"}, texto);
  const arquivoDo = (n, nome) => `${String(n).padStart(2, "0")}-${nome}.txt`;
  const resultado = texto => /FALHOU/.test(texto) ? P.selo(false, "", "falhou")
                           : /\bok\b/.test(texto) ? P.selo(true, "ok") : texto;

  // Linhas clicáveis: ao clicar, mostra o .txt da evidência daquele teste na `caixa`.
  const clicavel = (tr, todas, caixa, n, nome) => {
    tr.style.cursor = "pointer";
    tr.title = `Clique para ver evidencias/${arquivoDo(n, nome)}`;
    tr.onclick = async () => {
      todas.forEach(o => { o.style.background = ""; });
      tr.style.background = "#f0f0f0";
      const saida = P.saida();
      caixa.replaceChildren(
        P.el("p", {}, P.el("b", {}, `Evidência do teste ${n} (${nome}): `), P.el("code", {}, `evidencias/${arquivoDo(n, nome)}`), " ",
          P.el("button", {onclick: () => { caixa.replaceChildren(); tr.style.background = ""; }}, "Fechar")),
        saida);
      caixa.scrollIntoView({block: "nearest"});
      await P.rodar("testes", "evidencia", {arquivo: arquivoDo(n, nome)}, saida);
    };
  };

  P.registrar({
    id: "testes",
    async montar(el, info) {
      const e = await P.estado("testes");
      const acoes = info.acoes || {};
      if (e.aviso) el.append(P.el("p", {class: "falha"}, "Atenção: " + e.aviso));

      // ------------------------------------------------ checklist (antes, durante e depois)
      const linhas = {};                 // n -> {tr, res, nome}
      const todas = [];
      const caixaEvidencia = P.el("div");
      const corpo = P.el("tbody");
      let grupo = null;
      for (const t of e.testes) {
        if (t.grupo !== grupo) {
          grupo = t.grupo;
          corpo.append(P.el("tr", {}, P.el("th", {colspan: 4}, grupo || "Testes")));
        }
        const res = P.el("td", {}, "—");
        const tr = P.el("tr", {},
          P.el("td", {}, t.n), P.el("td", {}, P.el("code", {}, t.nome)),
          P.el("td", {}, cod(t.comando), P.el("div", {class: "dica"}, "espera na saída: ", cod(t.esperado))),
          res);
        linhas[t.n] = {tr, res, nome: t.nome};
        todas.push(tr);
        corpo.append(tr);
      }
      const tabela = P.el("table", {},
        P.el("thead", {}, P.el("tr", {}, ["#", "Teste", "Comando (e o que o teste espera na saída)", "Resultado"].map(c => P.el("th", {}, c)))),
        corpo);

      const placar = P.el("span", {style: "margin-left: 14px; font-size: 17px"});
      const terminal = P.saida();
      let terminou = false, feitos = 0;
      const total = e.testes.length;
      const marcar = (n, conteudo) => { if (linhas[n]) linhas[n].res.replaceChildren(conteudo); };

      const aoEvento = ev => {
        if (ev.tipo === "comando") {                   // começou: limpa a tabela
          terminou = false; feitos = 0;
          for (const l of Object.values(linhas)) {
            l.res.replaceChildren("—");
            l.tr.onclick = null; l.tr.style.cursor = ""; l.tr.style.background = ""; l.tr.title = "";
          }
          caixaEvidencia.replaceChildren();
          placar.replaceChildren(`Rodando: 0 de ${total}`);
          marcar(1, "rodando…");
        } else if (ev.tipo === "saida") {
          let m = LINHA_TESTE.exec(ev.texto);
          if (m && linhas[m[1]] && linhas[m[1]].nome === m[2]) {
            const n = Number(m[1]);
            marcar(n, P.selo(m[3] === "ok", "ok", "falhou"));
            clicavel(linhas[n].tr, todas, caixaEvidencia, n, m[2]);
            feitos += 1;
            if (!terminou) placar.replaceChildren(`Rodando: ${feitos} de ${total}`);
            marcar(n + 1, "rodando…");
          } else if ((m = PLACAR.exec(ev.texto))) {
            terminou = true;
            placar.replaceChildren(P.el("span", {class: m[1] === m[2] ? "ok" : "falha"}, `Placar: ${m[1]}/${m[2]} testes ok`));
          }
        } else if (ev.tipo === "fim") {
          for (const l of Object.values(linhas)) {
            if (l.res.textContent === "rodando…") l.res.replaceChildren(P.el("span", {class: "falha"}, "não terminou"));
          }
          if (!terminou) placar.replaceChildren(P.el("span", {class: "falha"}, `O testar.sh não terminou (código ${ev.codigo})`));
        }
      };

      const botaoRodar = P.botao("testes", "rodar", {
        saida: terminal, aoEvento,
        texto: total ? `Rodar os ${total} testes` : undefined,
      });

      const temToken = e.testes.some(t => /\$TOKEN/.test(t.comando + t.esperado));
      el.append(P.secao("Checklist de testes (relatorio/testar.sh)",
        P.el("p", {}, "Os testes do relatório (seção 7), lidos agora do ", P.el("code", {}, "testar.sh"),
          " que está no cliente (", P.el("code", {}, e.script || "testar.sh"), e.cliente ? `, VM 4, ${e.cliente}` : "", "). ",
          "Para cada teste, o script roda o comando, grava o comando e a saída em ", P.el("code", {}, "evidencias/NN-nome.txt"),
          " e confere a saída com o resultado esperado (uma expressão regular). O código de saída é o número de testes que falharam."),
        e.ultima ? P.el("p", {class: "dica"}, `Última execução (RESUMO.md no cliente): ${e.ultima}`,
                        e.ultimo_placar ? `, ${e.ultimo_placar}` : "", ".") : null,
        P.el("div", {class: "acao"}, botaoRodar, placar,
          P.el("div", {class: "dica"}, (acoes.rodar && acoes.rodar.descricao) || "",
               " Cada linha da saída marca o teste na tabela; depois, clique numa linha para ver a evidência.")),
        total ? tabela : P.el("p", {class: "falha"}, "Não achei os testes no testar.sh do cliente."),
        temToken ? P.el("p", {class: "dica"}, P.el("code", {}, "$TOKEN"),
          " é um nome criado a cada execução (", P.el("code", {}, "teste-"), " e a data e hora): o nome do arquivo enviado ao SMB ",
          "e o assunto do e-mail, que o teste do IMAP procura.") : null,
        caixaEvidencia,
        P.el("details", {open: true}, P.el("summary", {class: "dica"}, "Saída do testar.sh, como no terminal"), terminal)));

      // ------------------------------------------------ evidências (RESUMO.md)
      const resumo = P.el("div");
      const caixaResumo = P.el("div");
      const terminalResumo = P.saida();
      const detalhes = P.el("details", {}, P.el("summary", {class: "dica"}, "Comando e saída (o RESUMO.md como está no cliente)"), terminalResumo);
      const mostrarResumo = res => {
        caixaResumo.replaceChildren();
        if (!res.ok) {
          detalhes.open = true;
          resumo.replaceChildren(P.el("p", {class: "falha"}, "Não consegui ler o RESUMO.md. Rode os testes primeiro."));
          return;
        }
        const titulo = res.linhas.find(l => l.startsWith("# "));
        const pl = res.linhas.map(l => PLACAR_RESUMO.exec(l)).find(Boolean);
        const trs = [];
        const corpoR = P.el("tbody");
        for (const l of res.linhas) {
          const m = LINHA_RESUMO.exec(l);
          if (!m) continue;
          const comando = m[3].replace(/\\\|/g, "|");      // o RESUMO.md escapa o | da tabela
          const tr = P.el("tr", {}, P.el("td", {}, m[1]), P.el("td", {}, P.el("code", {}, m[2])),
                          P.el("td", {}, cod(comando)), P.el("td", {}, resultado(m[4])));
          clicavel(tr, trs, caixaResumo, Number(m[1]), m[2]);
          trs.push(tr);
          corpoR.append(tr);
        }
        // Dentro de um P.el, que pula o que for null (o replaceChildren escreveria "null").
        resumo.replaceChildren(P.el("div", {},
          titulo ? P.el("p", {}, P.el("b", {}, titulo.replace(/^#\s*/, ""))) : null,
          pl ? P.el("p", {}, P.el("span", {class: pl[1] === pl[2] ? "ok" : "falha", style: "font-size: 17px"}, `${pl[1]}/${pl[2]} testes ok`)) : null,
          P.el("p", {class: "dica"}, "Clique numa linha para ver o arquivo de evidência do teste (data, comando e saída completa)."),
          P.el("table", {}, P.el("thead", {}, P.el("tr", {}, ["#", "Teste", "Comando", "Resultado"].map(c => P.el("th", {}, c)))), corpoR)));
      };
      const botaoResumo = P.botao("testes", "resumo", {saida: terminalResumo, depois: mostrarResumo});
      el.append(P.secao("Evidências (relatorio/evidencias/ no cliente)",
        P.el("p", {}, "O ", P.el("code", {}, "RESUMO.md"), " é a tabela que o ", P.el("code", {}, "testar.sh"),
          " gera no fim de cada execução, e cada teste tem o seu ", P.el("code", {}, "NN-nome.txt"),
          " com a data, o comando e a saída completa. São esses arquivos que vão para a pasta ",
          P.el("code", {}, "relatorio/evidencias/"), " da entrega."),
        P.el("div", {class: "acao"}, botaoResumo,
          P.el("span", {class: "dica"}, " ", (acoes.resumo && acoes.resumo.descricao) || "")),
        resumo, caixaResumo, detalhes));

      const arquivos = P.arquivos("testes");      // null se a tela não listar arquivos
      if (arquivos) el.append(arquivos);
    },
  });
}
