// Tela "Arquivos": o Samba do srv-app. O compartilhamento [producao] explicado, os botões
// de smbclient no cliente (a alice cria, o bob lê e edita), a pasta no servidor (dono,
// grupo e setgid) e as sessões, que se atualizam depois de cada botão, e o [global].
P.registrar({
  id: "arquivos",
  async montar(el) {
    let e = await P.estado("arquivos");
    const b = e.blocos;
    const noSrvApp = (est, chave) => P.el("p", {class: "dica"}, "No srv-app: ", P.el("code", {}, est.blocos[chave].comando));
    const tabelaCampos = campos => campos && campos.length
      ? P.tabela(["Campo", "Valor", "O que faz"], campos.map(c => [P.el("code", {}, c.campo), P.el("code", {}, c.valor), c.explicacao]))
      : P.el("p", {class: "falha"}, "Seção não encontrada no smb.conf.");

    // ------------------------------------------------ a pasta no servidor
    // antes: Map nome -> "tamanho|data" da leitura anterior, para marcar o que mudou.
    const secaoPasta = (est, antes) => {
      const linhas = est.itens.map(i => {
        let marca = "";
        if (antes && i.nome !== ".") {
          if (!antes.has(i.nome)) marca = " (novo)";
          else if (antes.get(i.nome) !== `${i.tamanho}|${i.modificado}`) marca = " (alterado)";
        }
        return [P.el("code", {}, i.permissoes), i.dono, i.grupo, i.tamanho, i.modificado,
                i.nome === "." ? [P.el("code", {}, "."), " (a própria pasta)"]
                               : marca ? P.el("b", {}, i.nome + marca) : i.nome];
      });
      const apagados = antes ? [...antes.keys()].filter(n => n !== "." && !est.itens.some(i => i.nome === n)) : [];
      return P.secao("A pasta no servidor",
        P.el("p", {}, P.el("code", {}, est.pasta), ": ", P.el("code", {}, est.blocos.stat.saida || "?"),
          " (permissões em octal, em texto, dono e grupo)"),
        P.el("p", {class: "dica"}, "O 2 de 2770 é o setgid: o s no lugar do x do grupo, em drwxrws---. Tudo o que é criado ",
          "aqui fica com o grupo cardeal, e não com o grupo pessoal de quem criou. Com o create mask 0660 o grupo lê e ",
          "escreve, por isso o bob edita o arquivo da alice. O 0 do fim deixa os outros sem acesso nenhum."),
        P.tabela(["Permissões", "Dono", "Grupo", "Bytes", "Modificado", "Nome"], linhas),
        apagados.length ? P.el("p", {}, P.el("b", {}, "Apagado: " + apagados.join(", "))) : null,
        noSrvApp(est, "ls"));
    };

    // ------------------------------------------------ sessões abertas
    const secaoSessoes = est => P.secao("Sessões abertas (smbstatus)",
      P.el("p", {}, est.n_sessoes ? `${est.n_sessoes} sessão(ões) aberta(s) agora.` : "Nenhuma sessão aberta agora."),
      P.el("p", {class: "dica"}, "Uma sessão aparece aqui enquanto alguém está conectado, com o usuário e o IP. O smbclient dos ",
        "botões conecta, roda os comandos e desconecta, por isso a lista costuma estar vazia."),
      P.pre(est.blocos.sessoes.saida), noSrvApp(est, "sessoes"));

    let secPasta = secaoPasta(e, null);
    let secSessoes = secaoSessoes(e);
    const atualizar = async () => {
      try {
        const novo = await P.estado("arquivos");
        const antes = new Map(e.itens.map(i => [i.nome, `${i.tamanho}|${i.modificado}`]));
        const p = secaoPasta(novo, antes), s = secaoSessoes(novo);
        secPasta.replaceWith(p); secSessoes.replaceWith(s);
        secPasta = p; secSessoes = s; e = novo;
      } catch (err) {
        secPasta.append(P.el("p", {class: "falha"}, "Não consegui ler a pasta de novo: " + err.message));
      }
    };

    // ------------------------------------------------ botões (smbclient no cliente)
    const usuario = P.el("select", {}, e.usuarios.map(u => P.el("option", {value: u}, u)));
    const nome = P.el("input", {value: "relatorio.txt", size: 18, maxlength: 60});
    const texto = P.el("input", {value: "Pedido 101: 40 caixas", size: 36, maxlength: 200});
    const params = () => ({usuario: usuario.value, nome: nome.value, texto: texto.value});
    const saida = P.saida();
    const botao = acao => P.botao("arquivos", acao, {saida, params, depois: atualizar});

    const servico = s => s.trim() || "?";
    el.append(
      e.erro ? P.el("p", {class: "falha"}, "Não consegui ler o srv-app: " + e.erro) : "",
      P.el("p", {},
        "Samba no srv-app (192.168.10.2): smbd ", P.selo(servico(b.smbd.saida) === "active", "ativo", servico(b.smbd.saida)),
        " · porta TCP 445: ", P.selo(b.porta.saida.trim() !== "", "escutando", "fechada"),
        " · testparm -s: ", P.selo(/Loaded services file OK/.test(b.testparm.saida), "sem erros", "com erro"),
        ` · nmbd (NetBIOS): ${servico(b.nmbd.saida)}, desligado de propósito (disable netbios)`),

      P.secao("Compartilhamento [producao]",
        P.el("p", {class: "dica"}, "Lido agora do /etc/samba/smb.conf do srv-app. No cliente, a pasta é ",
          P.el("code", {}, e.compartilhamento), "."),
        tabelaCampos(e.secoes.producao)),

      P.secao("Usar a pasta a partir do cliente",
        P.el("p", {class: "dica"}, "Cada botão roda o smbclient no cliente (VM 4), com o usuário escolhido e a senha de ",
          "laboratório, como os testes 13 a 15 do testar.sh. Para trocar de usuário: a alice cria o arquivo; troque para ",
          "bob, leia e acrescente uma linha; volte para alice e leia de novo."),
        P.el("div", {class: "campos"},
          P.el("label", {}, "Usuário ", usuario), P.el("label", {}, "Nome ", nome), P.el("label", {}, "Texto ", texto)),
        P.el("div", {class: "campos"},
          ["criar", "listar", "ler", "acrescentar", "apagar"].map(a => [botao(a), " "])),
        P.el("p", {class: "dica"}, "O smbclient trabalha como o FTP (get e put): para editar, traz uma cópia, muda e manda de ",
          "volta. No Windows, o arquivo seria aberto direto na pasta compartilhada."),
        saida),

      secPasta,
      secSessoes,

      P.secao("Acesso sem usuário ou com senha errada",
        P.el("p", {class: "dica"}, "map to guest = never e restrict anonymous = 2: quem não tem usuário e senha válidos não entra."),
        P.botao("arquivos", "anonimo"),
        P.botao("arquivos", "senha_errada", {params: () => ({usuario: usuario.value})})),

      P.secao("Configuração geral [global]", tabelaCampos(e.secoes.global)),

      P.secao("Quem pode entrar",
        P.tabela(["Onde", "Usuários", "Comando no srv-app"], [
          ["Grupo Linux cardeal (o valid users = @cardeal)", e.membros.join(", ") || "(nenhum)", P.el("code", {}, b.grupo.comando)],
          ["Banco de senhas do Samba (smbpasswd)", e.contas.join(", ") || "(nenhum)", P.el("code", {}, b.contas.comando)],
        ]),
        P.el("p", {class: "dica"}, "São dois bancos. A conta Linux (useradd, sem home e sem shell) é a dona dos arquivos. ",
          "A senha do SMB fica no banco do Samba, porque o /etc/shadow não a guarda no formato que o protocolo usa.")),

      P.arquivos("arquivos"),
    );
  },
});
