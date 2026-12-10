// painel/static/painel.js — menu, troca de tela e funções que todas as telas usam (objeto P).
// Cada tela fica em static/telas/<id>.js e chama P.registrar({id, montar(el, info)}).
"use strict";

const P = {
  telas: {},      // id -> {montar}
  info: {},       // id -> metadados de /api/telas (título, arquivos, ações)

  registrar(tela) { P.telas[tela.id] = tela; },

  // Cria um elemento: P.el("button", {class: "x", onclick: f}, "texto", outroElemento)
  el(tag, attrs, ...filhos) {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v === undefined || v === null || v === false) continue;
      if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
      else if (k === "class") e.className = v;
      else e.setAttribute(k, v === true ? "" : v);
    }
    for (const f of filhos.flat(Infinity)) {
      if (f === undefined || f === null || f === false) continue;
      e.append(f instanceof Node ? f : document.createTextNode(String(f)));
    }
    return e;
  },

  async get(url) {
    const r = await fetch(url, {cache: "no-store"});
    const dados = await r.json().catch(() => ({erro: `resposta inválida (${r.status})`}));
    if (!r.ok || dados.erro) throw new Error(dados.erro || `erro ${r.status}`);
    return dados;
  },

  estado(tela) { return P.get(`/api/${tela}/estado`); },

  secao(titulo, ...filhos) { return P.el("section", {}, P.el("h2", {}, titulo), ...filhos); },

  selo(ok, sim = "ok", nao = "falha") { return P.el("span", {class: ok ? "ok" : "falha"}, ok ? sim : nao); },

  pre(texto) { return P.el("pre", {}, (texto || "").replace(/\s+$/, "") || "(vazio)"); },

  // Tabela: cabeçalhos = ["A", "B"]; linhas = [[célula, célula], ...] (texto ou elemento)
  tabela(cabecalhos, linhas) {
    return P.el("table", {},
      P.el("thead", {}, P.el("tr", {}, cabecalhos.map(c => P.el("th", {}, c)))),
      P.el("tbody", {}, linhas.map(l => P.el("tr", {}, l.map(c => P.el("td", {}, c))))));
  },

  // Caixa onde aparece o que uma ação rodou (comandos e saída).
  saida() { return P.el("div", {class: "saida"}); },

  // Roda uma ação e mostra tudo na caixa `saida`. Devolve {ok, codigo, linhas, arquivos}.
  // opcoes.aoEvento(evento) é chamado a cada evento (para telas que montam tabelas ao vivo).
  async rodar(tela, acao, params, saida, opcoes = {}) {
    saida.replaceChildren();
    const pre = P.el("pre", {class: "terminal"});
    const status = P.el("p", {class: "status"}, "Rodando…");
    saida.append(pre, status);
    const res = {ok: false, codigo: null, linhas: [], arquivos: []};
    const linha = (texto, classe) => {
      pre.append(classe ? P.el("span", {class: classe}, texto) : texto, "\n");
      pre.scrollTop = pre.scrollHeight;
    };
    const tratar = ev => {
      if (opcoes.aoEvento) opcoes.aoEvento(ev);
      if (ev.tipo === "comando") {
        const prompt = ev.usuario === "root" ? `root@${ev.vm}:~# ` : `${ev.usuario}@${ev.vm}:~$ `;
        linha(prompt + ev.texto, "cmd");
      } else if (ev.tipo === "saida") {
        res.linhas.push(ev.texto); linha(ev.texto);
      } else if (ev.tipo === "aviso") {
        linha(ev.texto, "aviso");
      } else if (ev.tipo === "arquivo") {
        res.arquivos.push(ev);
        saida.insertBefore(P.el("p", {}, "Arquivo pronto: ", P.el("a", {href: ev.url, download: ev.nome}, ev.nome)), status);
      } else if (ev.tipo === "fim") {
        res.ok = ev.ok; res.codigo = ev.codigo;
        status.replaceChildren(ev.ok ? P.el("span", {class: "ok"}, "Concluído")
                                     : P.el("span", {class: "falha"}, `Falhou (código ${ev.codigo})`));
      }
    };
    try {
      const r = await fetch(`/api/${tela}/${acao}`, {
        method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(params || {}),
      });
      if (!r.ok) {
        const d = await r.json().catch(() => ({}));
        throw new Error(d.erro || `erro ${r.status}`);
      }
      const leitor = r.body.getReader();
      const dec = new TextDecoder();
      let resto = "";
      for (;;) {
        const {value, done} = await leitor.read();
        if (done) break;
        resto += dec.decode(value, {stream: true});
        const partes = resto.split("\n");
        resto = partes.pop();
        for (const p of partes) if (p.trim()) tratar(JSON.parse(p));
      }
      if (resto.trim()) tratar(JSON.parse(resto));
      if (res.codigo === null) status.replaceChildren(P.el("span", {class: "falha"}, "A conexão caiu antes do fim"));
    } catch (e) {
      status.replaceChildren(P.el("span", {class: "falha"}, "Erro: " + e.message));
    }
    return res;
  },

  // Botão de uma ação (o título vem do módulo Python). opcoes:
  //   params: () => objeto com os parâmetros (lidos dos campos na hora do clique)
  //   saida:  a caixa onde mostrar (padrão: uma nova, logo depois do botão)
  //   depois: (resultado) => chamado no fim (ex.: recarregar a tela)
  //   texto:  outro texto para o botão
  botao(tela, acao, opcoes = {}) {
    const meta = (P.info[tela] && P.info[tela].acoes[acao]) || {titulo: acao, descricao: ""};
    const saida = opcoes.saida || P.saida();
    const b = P.el("button", {
      title: meta.descricao,
      onclick: async () => {
        b.disabled = true;
        try {
          const params = opcoes.params ? opcoes.params() : {};
          const res = await P.rodar(tela, acao, params, saida, opcoes);
          if (opcoes.depois) await opcoes.depois(res);
        } finally { b.disabled = false; }
      },
    }, opcoes.texto || meta.titulo);
    return opcoes.saida ? b : P.el("div", {class: "acao"}, b, meta.descricao ? P.el("span", {class: "dica"}, " " + meta.descricao) : null, saida);
  },

  // Lista "Arquivos de configuração" da tela, com botão para ver o conteúdo lido da VM.
  arquivos(tela) {
    const lista = (P.info[tela] && P.info[tela].arquivos) || [];
    if (!lista.length) return null;
    return P.secao("Arquivos de configuração",
      P.el("p", {class: "dica"}, "Conteúdo lido agora da VM. Entre parênteses, onde o arquivo está no repositório."),
      lista.map((a, i) => {
        const caixa = P.el("div");
        const b = P.el("button", {onclick: async () => {
          if (caixa.childNodes.length) { caixa.replaceChildren(); b.textContent = "Ver"; return; }
          try {
            const d = await P.get(`/api/${tela}/arquivo/${i}`);
            caixa.replaceChildren(P.pre(d.conteudo));
            b.textContent = "Esconder";
          } catch (e) { caixa.replaceChildren(P.el("p", {class: "falha"}, e.message)); }
        }}, "Ver");
        return P.el("div", {class: "arquivo"}, b, " ", P.el("code", {}, `${a.vm}:${a.caminho}`),
                    P.el("span", {class: "dica"}, ` (${a.repo})`), caixa);
      }));
  },

  // Tela sem script próprio: botões das ações (com campos de texto) e os arquivos.
  generica(el, info) {
    el.append(P.secao("Ações", Object.entries(info.acoes).map(([id, a]) => {
      const campos = {};
      const inputs = a.params.map(p => { campos[p] = P.el("input", {placeholder: p}); return P.el("label", {}, p + " ", campos[p]); });
      return P.el("div", {}, inputs, P.botao(info.id, id, {params: () => Object.fromEntries(Object.entries(campos).map(([k, v]) => [k, v.value]))}));
    })), P.arquivos(info.id));
  },

  async mostrar(id) {
    const el = document.getElementById("tela");
    document.querySelectorAll("#menu a").forEach(a => a.classList.toggle("ativa", a.dataset.id === id));
    const info = P.info[id];
    el.replaceChildren(P.el("h1", {}, info.titulo), P.el("p", {class: "dica"}, "Carregando…"));
    const conteudo = P.el("div");
    try {
      if (P.telas[id]) await P.telas[id].montar(conteudo, info);
      else P.generica(conteudo, info);
      el.replaceChildren(P.el("h1", {}, info.titulo,
        P.el("button", {class: "recarregar", onclick: () => P.mostrar(id), title: "Ler de novo o estado das VMs"}, "Atualizar")),
        conteudo);
    } catch (e) {
      el.replaceChildren(P.el("h1", {}, info.titulo), P.el("p", {class: "falha"}, "Erro: " + e.message));
    }
  },

  async iniciar() {
    const menu = document.getElementById("menu");
    let lista;
    try { lista = await P.get("/api/telas"); } catch (e) {
      document.getElementById("tela").replaceChildren(P.el("p", {class: "falha"}, "Painel fora do ar: " + e.message));
      return;
    }
    // Carrega o script de cada tela (se não existir, a tela usa a versão genérica).
    await Promise.all(lista.map(t => new Promise(ok => {
      P.info[t.id] = t;
      const s = P.el("script", {src: `/static/telas/${t.id}.js`});
      s.onload = s.onerror = ok;
      document.body.append(s);
    })));
    menu.replaceChildren(...lista.map(t => P.el("a", {href: "#" + t.id, "data-id": t.id}, t.titulo)));
    const ir = () => {
      const id = location.hash.slice(1);
      P.mostrar(P.info[id] ? id : lista[0].id);
    };
    window.addEventListener("hashchange", ir);
    ir();
  },
};

P.iniciar();
