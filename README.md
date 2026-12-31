# ARGWS Firewall Professional

ARGWS Firewall é uma plataforma de segurança e administração de redes.
Este projeto fornece dois artefatos independentes para homologação: o Transformer para instalações compatíveis e a ISO ARGWS Firewall Professional. Os avisos legais e as licenças dos componentes distribuídos acompanham os artefatos.

## Estado atual

**ISO 0.3.4-dev — laboratório, NÃO utilizar em produção.** Perfis fixados em **26.7 (ISO oficial)**
e **26.7.11 (sistema atualizado)**. 28/29 arquivos por perfil. A ISO 26.7 é uma mídia de instalação
de lançamento, não a atualização de segurança 26.7.11. Após instalar, homologar atualizações da base em laboratório e aplicar o perfil correspondente; nunca misturar versões. O canal ARGWS assinado para o Transformer está documentado em [Firmware](docs/FIRMWARE.md); ainda não substitui o mirror nativo.

| Produto | Ação |
| --- | --- |
| ARGWS Firewall Transformer | GitHub Actions → ARGWS Firewall - validar → Artifacts |
| ARGWS Firewall Professional ISO | GitHub Actions → ARGWS Firewall Professional - ISO candidata → Artifacts |

A ISO é criada exclusivamente em uma VM **FreeBSD 15.1 amd64 descartável** dentro do GitHub Actions.
Não compila kernel/ports, não exige Windows, runner permanente, servidor pessoal ou token.
O processo baixa a ISO original, valida SHA-256 e assinatura com chave publicada no anúncio oficial,
aplica o Transformer à raiz do DVD, preserva o catálogo BIOS/UEFI, refaz o mtree e valida a imagem
resultante. O workflow não publica release estável automaticamente.

## Identidade e privacidade

Tema nativo ARGWS claro (padrão) e ARGWS escuro opcional, com paleta azul, componentes, navegação, painel e tela de login próprios. Português (Brasil) é o idioma de fábrica da interface web; traduções incompletas podem aparecer em inglês. [Temas e idioma](docs/TEMAS.md). Marca ARGWS no console e portal cativo padrão. [Prévia visual](branding/preview.html). Rotina de upload de crash report
removida no código auditado; diagnósticos permanecem locais. Detecção/purga interativa do ET Pro
Telemetry e verificação de resíduos e extensões conhecidas com potencial de exportação.
O Transformer não utiliza rede e não altera credenciais existentes. O perfil de arquivos do core continua na revisão 0.3.3-dev; o pacote 0.3.4-dev inclui instalador de temas separado que não altera configurações de appliances. A ISO candidata 0.3.4-dev
personaliza o bootloader, hostname de fábrica `argws.internal`, aviso Live, MOTD, títulos do
instalador e label `ARGWS_INSTALL`. A senha de fábrica da ISO é `argws` para `root` e `installer`;
altere-a antes de conectar a VM a qualquer rede. Não alteramos PF, NAT, VPN, PPPoE, VLAN,
topologia dos appliances instalados, assinaturas da base ou logs locais. Feed de notícias externo bloqueado no backend e removido da lista de widgets; menu, rodapé de login, assistente inicial e cabeçalhos HTTP personalizados. A página Sobre apresenta ARGWS e os avisos legais de componentes ficam disponíveis em uma seção local expansível, sem links externos. DHCP/RA de fábrica desligados na ISO; Squid opcional, sem proxy ativo por padrão. Veja [Recursos](docs/RECURSOS.md). A auditoria estática não certifica ausência
de toda telemetria; plugins, instalação em disco, interface web e tráfego real exigem homologação.

## Instalação do Transformer em laboratório

Extraia o artefato no appliance e faça snapshot, backup e teste com console disponível.
A versão do pacote core é detectada no sistema real; perfis incompatíveis são recusados.

```sh
python3 transformer.py discover
python3 transformer.py audit
# Somente se ET Pro estiver instalado e as regras dependentes tiverem sido substituídas:
python3 transformer.py --confirm purge-etpro
python3 transformer.py --confirm apply
python3 transformer.py verify
# Reversão de arquivos usando identificador da transação:
python3 transformer.py --confirm rollback IDENTIFICADOR
```

Para a versão 26.7 ou 26.7.11, a flag `--profile` seleciona explicitamente o perfil em
fixtures/staging. Em appliance real, sempre confira o pacote e hashes. Rollback pode reintroduzir
o uploader original e não restaura pacotes excluídos; snapshot é rollback integral. Não desabilite
verificação de assinatura ou atualizações. Veja [auditoria](docs/AUDITORIA.md).

## Execução no GitHub

Em Actions, selecione **ARGWS Firewall Professional - ISO candidata**, escolha a branch revisada
e execute Run workflow. PRs internas que alterem arquivos relevantes também iniciam a validação.
O workflow **ARGWS Firewall - validar** roda os testes e empacota o Transformer. Os artefatos
ficam por 14 dias; não são releases assinadas. Veja [remasterização e critérios de aceite](iso/README.md).
Não depende de runner Forgejo nem altera outros repositórios.

## Professional

A intenção é uma edição única, sem bloqueio artificial dos módulos próprios ou abertos.
Recursos nativos Community permanecem intactos. [Matriz de recursos e pendências](docs/PROFESSIONAL.md).
Não inclui, desbloqueia ou simula componentes licenciados de terceiros. Gerenciamento central,
WAF integrado, monitoramento e ARGWS Licencys ainda não estão implementados; não fazemos alegações
de equivalência com a edição Business. A integração Licencys depende do contrato real.

## Licenças

Veja [licença upstream](docs/OPNsense-LICENSE.txt). A licença de cada componente distribuído
permanece aplicável. Não há afiliação com o projeto de origem.

