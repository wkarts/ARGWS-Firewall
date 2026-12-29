# Auditoria de privacidade e homologação

## Evidências de origem

Base: release Community 26.7.11. Cada caminho e blob exato consta em `payload/manifest.json`, com hash SHA-256 antes/depois. Os arquivos originais usados em fixtures são a referência do teste.

- Código do crash reporter: https://github.com/opnsense/core/blob/26.7.11/src/www/crash_reporter.php — a função de upload usava cURL para o endpoint de relatórios de falha; removida no perfil.
- Plugin ET Pro Telemetry: https://github.com/opnsense/plugins/tree/deb9d4f040d5ee95e36a19c1c679d9791a13e4b8/security/etpro-telemetry — scripts de heartbeat, telemetria, metadados e cron identificados. O procedimento de purga depende da instalação e das regras IDS. Não inclui remoção cega de arquivos do pacote.
- Tema e layout: arquivos da release listados no manifesto. As alterações se limitam a marca visível e links promocionais selecionados; créditos legais ficam intactos.

## Limitações

A inspeção não foi uma auditoria integral dos repositórios core, ports, src, plugins e update nem do conjunto de pacotes instalado. O inventário estático de código pode gerar falsos positivos e não abrange todos os caminhos executáveis, binários e integrações. Não há certificação de zero telemetria, pacote assinado, integração Licencys pronta ou imagem ISO. O perfil não é reaplicado automaticamente após upgrade.

## Critérios de homologação, antes de liberar qualquer instalação real

1. Instalar 26.7.11 limpa em FreeBSD/OPNsense AMD64 no Proxmox, com rede de teste e console local; tirar snapshot. Validar hashes do pacote real.
2. Executar inventário; revisar serviços, jobs, CRON, plugins, dados de telemetria e dependências, inclusive crash uploads, regras IDS e comunicação de cada pacote.
3. Migrar eventuais regras ET Pro e confirmar IDS/IPS operacional antes/depois da remoção, com regras livres compatíveis.
4. Aplicar o perfil em snapshot. Compilar templates/validar PHP no ambiente real e verificar login, ACL, CSRF, dashboard, telas de erro e navegação.
5. Testar NAT, PF, regras, VLAN, DHCP, DNS, VPN, multi-WAN e bridge em laboratório; conferir ausência de mudanças em config.xml e rotas.
6. Capturar DNS e conexões de saída do próprio appliance, incluindo boot, atualização, teste de falha e uso normal. Não confundir atualizações, NTP, DNS ou download de regras autorizadas com telemetria; não capturar tráfego de clientes para essa auditoria.
7. Revisar a marca completa: favicon, boot/console, portal cativo, módulos de terceiros, documentação exibida e avisos legais. Não renomear namespaces, ABI ou identificadores usados na atualização.
8. Testar atualização oficial em cópia, preparar perfil explícito da nova versão e validar rollback. Definir fluxo de assinatura e retenção de artefatos.
9. Registrar contrato autorizado com ARGWS Licencys (endpoint, autenticação, campos mínimos, opt-in e resiliência offline); implementar separadamente. Sem telemetria de parceiros.
10. Só depois de homologar, gerar ISO personalizada a partir do toolkit oficial e pacotes compatíveis; testar instalação offline, configuração inicial, atualização e instalação limpa.

## Reversão

O mecanismo de transação restaura apenas os arquivos cobertos. A remoção de ET Pro é uma operação independente, exige confirmação interativa e não é revertida automaticamente; recuperação completa mediante snapshot e backup. Não reintroduza envio externo em produção durante rollback.

## Ampliação 0.2.0-dev

- 21 arquivos com hashes de origem e destino, incluindo 4 binários (PNG/ICO).
- Console, portal cativo padrão (sem link comercial), temas e identidade ARGWS. Portais
  personalizados por administradores, outras skins, bootloader e UI do instalador ainda
  precisam ser revisados em ambiente real.
- `verify` reprova arquivos originais, divergentes, perfil anterior, ET Pro ou resíduos
  conhecidos, além de pacotes potencialmente exportadores quando executado no sistema real.
  O inventário não cobre toda configuração dinâmica nem binários; não é certificado de
  ausência absoluta de telemetria.
- Não se retira atualização de segurança, DNS, NTP, fontes de regras IDS autorizadas,
  validação de assinatura ou logs locais. Sem integração de licenciamento até que o
  contrato do ARGWS Licencys seja definido.
- Em instalação existente, extensões e configurações de exportação devem ser auditadas
  separadamente; remoção automática de qualquer plugin fora do ET Pro é proibida.
- Geração da ISO é manual e condicionada a conjuntos oficiais autenticados e FreeBSD 15.1.
  Ver [procedimento](../iso/README.md). Não há imagem produzida ou validação de tráfego real.
