"""painel/telas — uma tela do painel por módulo (descoberta automática pelo painel.py).

Contrato de cada módulo (ver rede.py como exemplo):

  TITULO   = "DHCP"                 # nome no menu
  ORDEM    = 20                     # posição no menu (menor vem antes)
  VM       = "gw"                   # onde o serviço roda (só informativo)
  ARQUIVOS = [(vm, caminho_na_vm, caminho_no_repositorio), ...]
             # arquivos de configuração que a tela deixa ver (lidos da VM na hora)
  def estado() -> dict              # dados da tela, em JSON (GET /api/<tela>/estado)
  ACOES = {"id": nucleo.Acao(...)}  # botões (POST /api/<tela>/<id>)

A parte visual fica em static/telas/<módulo>.js.
"""
