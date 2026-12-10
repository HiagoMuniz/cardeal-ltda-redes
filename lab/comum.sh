# lab/comum.sh — variáveis e funções usadas pelo atualizar-lab.sh (não rodar sozinho).
# Roda no PC (host), não nas VMs: Git Bash no Windows, ou bash no Linux/macOS.

# Variáveis que podem vir de fora. Os padrões servem para as 4 VMs chamadas gw, srv-app,
# srv-mail e cliente no VirtualBox. Ex.: PORTA_PAINEL=8090 bash lab/atualizar-lab.sh
PREFIXO=${PREFIXO:-}               # prefixo no nome das VMs no VirtualBox
REDE=${REDE:-lan-cardeal}          # nome da Rede Interna (README da raiz)
PORTA=${PORTA:-2201}               # porta no PC que chega no SSH do gw (regra "ssh" do NAT do gw)
PORTA_PAINEL=${PORTA_PAINEL:-8080} # porta no PC que chega no painel do gw (porta 8080 da VM)
GRUPO=${GRUPO:-/Cardeal}           # grupo onde as VMs aparecem no VirtualBox
VMS=(gw srv-app srv-mail cliente)
SENHA=cardeal123                   # senha de laboratório do usuário "aluno" e do root (README da raiz)

# Chave, config e known_hosts do SSH. Sem espaço no caminho (o ProxyJump quebra).
CHAVE=${CHAVE:-$HOME/.ssh/cardeal_lab}                        # chave SSH só do laboratório
SSHCFG=${SSHCFG:-$HOME/.ssh/${PREFIXO}cardeal_lab_config}     # ssh -F "$SSHCFG" gw
KNOWN=${KNOWN:-$HOME/.ssh/${PREFIXO}cardeal_lab_known_hosts}

# Acha o VBoxManage (Windows, Linux ou macOS).
VBM=$(command -v VBoxManage 2>/dev/null || true)
for c in "/c/Program Files/Oracle/VirtualBox/VBoxManage.exe" \
         "/Applications/VirtualBox.app/Contents/MacOS/VBoxManage"; do
  [ -n "$VBM" ] || { [ -x "$c" ] && VBM=$c; }
done
[ -n "$VBM" ] || { echo "ERRO: VBoxManage não encontrado. Instale o VirtualBox 7."; exit 1; }

# Git Bash: não converter argumentos que começam com "/" (ex.: --groups /Cardeal)
# em caminhos do Windows. Só no VBoxManage: o git precisa da conversão.
vbox() { MSYS_NO_PATHCONV=1 MSYS2_ARG_CONV_EXCL='*' "$VBM" "$@"; }

# Caminho no formato que o VBoxManage entende (no Windows, C:\...).
nativo() { if command -v cygpath >/dev/null; then cygpath -w "$1"; else echo "$1"; fi; }

existe_vm() { vbox list vms | tr -d '\r' | grep -q "^\"$1\" "; }

estado() { vbox showvminfo "$1" --machinereadable | tr -d '\r' | sed -n 's/^VMState="\(.*\)"/\1/p'; }

desligar() {  # desligar <vm>: pede o desligamento (botão ACPI) e espera
  [ "$(estado "$1")" = poweroff ] && return 0
  vbox controlvm "$1" acpipowerbutton
  until [ "$(estado "$1")" = poweroff ]; do sleep 2; done
}

pasta_vm() {  # pasta da VM no disco (onde fica o .vbox)
  vbox showvminfo "$1" --machinereadable | tr -d '\r' \
    | sed -n 's/^CfgFile="\(.*\)"/\1/p' | sed 's#\\\\#/#g; s#/[^/]*$##'
}

mac() {  # MAC do adaptador 1, no formato 08:00:27:aa:bb:cc
  vbox showvminfo "$1" --machinereadable | tr -d '\r' \
    | sed -n 's/^macaddress1="\(.*\)"/\1/p' | sed 's/../&:/g; s/:$//' | tr 'A-F' 'a-f'
}

gerar_sshcfg() {  # escreve o $SSHCFG: root com a $CHAVE; gw pela $PORTA; as outras pulam pelo gw
  local t='~'    # grava "~" no lugar da home: o arquivo fica igual em qualquer PC
  mkdir -p "$(dirname "$SSHCFG")"
  cat > "$SSHCFG" <<EOF
# Gerado por lab/atualizar-lab.sh. Uso:  ssh -F ${SSHCFG/#$HOME/$t} gw
Host *
    User root
    IdentityFile ${CHAVE/#$HOME/$t}
    IdentitiesOnly yes
    UserKnownHostsFile ${KNOWN/#$HOME/$t}
    StrictHostKeyChecking accept-new
    ConnectTimeout 10
    ServerAliveInterval 15
# VM 1: pelo redirecionamento de porta do NAT do VirtualBox
Host gw
    HostName 127.0.0.1
    Port $PORTA
# VMs 2, 3, 4: só existem na Rede Interna; o SSH pula pelo gw
Host srv-app
    HostName 192.168.10.2
    ProxyJump gw
Host srv-mail
    HostName 192.168.10.3
    ProxyJump gw
# IP do cliente vem do DHCP:  ssh -F ... -o HostName=192.168.10.1xx cliente
Host cliente
    HostName 192.168.10.100
    ProxyJump gw
EOF
}

S() { ssh -F "$SSHCFG" "$@"; }    # S gw 'comando'   ·   S srv-app 'comando'

esperar_ssh() {  # esperar_ssh <host> <segundos> [opções extras do ssh]
  local host=$1 limite=$2 t0; shift 2; t0=$(date +%s)
  until S -o BatchMode=yes -o ConnectTimeout=5 "$@" "$host" true 2>/dev/null; do
    [ $(( $(date +%s) - t0 )) -lt "$limite" ] || { echo "ERRO: $host não respondeu ao SSH em ${limite}s."; return 1; }
    sleep 5
  done
}

etapa() { echo; echo "=================== $*"; }
