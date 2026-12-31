# Remasterização da ISO no GitHub Actions

A rota principal é transformar uma ISO existente — não compilar a distribuição. O workflow
`.github/workflows/remaster.yml` usa runner Ubuntu hospedado pelo GitHub, com VM FreeBSD 15.1
temporária via Cross Platform Actions fixada em commit exato. Nenhum runner próprio é necessário.
A alternativa anterior `build.sh` usa os conjuntos verificados do toolkit; não é acionada
pelo workflow GitHub.

## Processo

1. Baixar a mídia DVD amd64 26.7 oficial e sua assinatura exclusivamente de
   `https://pkg.opnsense.org/releases/26.7/`.
2. Validar a mídia compactada com hash indicado no anúncio 26.7; descompactar e validar a
   assinatura OpenSSL com a chave publicada na documentação oficial, armazenada em `trust/`.
   Não aceitar chave baixada do mesmo mirror como raiz de confiança. A lista não contém segredos.
   Origem: https://docs.opnsense.org/releases/CE_26.7.html e
   https://docs.opnsense.org/manual/install.html.
3. Montar somente leitura via dispositivo md em FreeBSD. Copiar a raiz DVD com metadados
   Rock Ridge para staging. Recusar pacote diferente de 26.7, arquivos divergentes ou telemetria
   identificada. Aplicar perfil correspondente, auditar e testar PHP com runtime do DVD.
4. Aplicar o branding de DVD: loader Lua e configuração persistente, metadados de apresentação,
   hostname inicial, senha bcrypt de fábrica, mensagem Live, MOTD e títulos do instalador.
   Recriar mtree e imagem de boot EFI com ferramentas nativas; atualizar em conjunto o label
   `ARGWS_INSTALL` e fstab. Não compilar kernel nem modificar o original.
5. Montar a nova ISO somente leitura, verificar todos os 28 alvos e comparar os arquivos
   críticos de boot. Conferir catálogo El Torito BIOS/UEFI no host Linux. Gerar ISO candidata,
   SHA-256, inventário de pacotes e relatórios de verificação; upload como artefato de CI.
   O hash da configuração é comparado após remontar a nova ISO.
6. Boot real em QEMU BIOS/UEFI com nenhuma NIC e verificação visual do menu, login Live,
   senha padrão root/installer e tela inicial do instalador; a pré-release só é publicada quando ambos passam.
   **Bloqueio de release estável:** homologação manual em disco é obrigatória (abaixo).

## Execução no GitHub

- Actions → ARGWS Firewall Professional - ISO candidata → Run workflow.
- PRs internas disparam para alterações relevantes; forks não geram a ISO.
- Squid: `auto` tenta integrar o proxy desligado e, se falhar, reconstrói o staging
  original a partir da mídia autenticada. `required` exige o pacote; `omit` não tenta
  instalar. A saída registra o diagnóstico e o estado real do proxy.
- Runner padrão ubuntu-24.04. VM convidada 4 GB/2 CPUs. Timeout 70 min, concorrência por ref.
- Nenhum secret adicional. O job de publicação da pré-release interna usa somente `contents: write`
  e `actions: read`; a construção e os testes usam leitura. Artifacts expiram em 14 dias.
- Não habilitar deploy automático. Em caso de falha, inspecione primeiro o log — a etapa
  seguinte não irá publicar candidato incompleto. A capacidade de disco/CPU do runner pode
  limitar a primeira execução.
- Artefato de saída: `ARGWS-Firewall-Professional-0.3.4-dev-26.7-amd64-candidate.iso`,
  arquivo `.sha256`, `iso-verify.json`, `iso-brand-verify.json`, `iso-packages.txt` `iso-squid-packages.txt`, `iso-squid-install.log` e `iso-boot-catalog.txt`.
- Senha de fábrica: `argws` para `root` e `installer`; hostname: `argws.internal`. A senha pública
  é estritamente de homologação; altere no instalador antes de habilitar interfaces.
- As referências internas de pacote, comandos, esquema XML, atualizações e avisos legais são
  preservadas intencionalmente. A personalização da mídia não é aplicada a instalações existentes.

## Executar alternativamente dentro de uma VM descartável

FreeBSD 15.1 amd64, rede HTTPS, Python 3, root exclusivo, disco com espaço livre.
Nunca execute no firewall real.

```sh
mkdir -p dist
sudo env ARGWS_CONFIRM_ISOLATED=YES /bin/sh iso/remaster.sh "$(pwd)/dist"
```

## Homologação obrigatória

1. Verificar SHA-256 e boot BIOS/UEFI em VM de teste; instalar em disco novo, ejetar DVD,
   reiniciar, confirmar persistência dos 28 arquivos e executar `verify` do Transformer.
2. Testar console, login, widgets, tema claro/escuro e portal cativo; revisar visual do instalador.
3. Testar regras PF, NAT, DHCP, VLAN, PPPoE, VPN e backup/restore sem mudar a rede de produção.
4. Capturar tráfego em segmento isolado durante boot, login, ociosidade, diagnósticos e
   agendamentos. Separar atualizações autorizadas e possíveis envios; auditar extensões.
5. A imagem oficial 26.7 é anterior à 26.7.11. Instalar em laboratório, atualizar de forma
   autenticada, reaplicar o perfil 26.7.11 e rever egress. Não implantar uma versão antiga
   na produção nem desativar atualizações. O pacote original permanece registrado; a
   checagem de integridade nativa dos arquivos alterados pode registrar diferenças.
6. Rever todos os avisos legais de distribuição, assinar candidato com chave ARGWS própria
   depois da aprovação e publicar. SHA-256 não é assinatura. Nenhuma chave privada no Git.

## Alternativa com sets (não usada na pipeline GitHub)

`iso/build.sh` e `iso/stage.sh` preservam a alternativa de construção via toolkit fixado.
Exigem sets base/kernel/packages autenticados exatamente 26.7.11, VM exclusiva, FreeBSD 15.1
e árvore toolkit limpa em c1f4bcd493064132bd3efa8e0ebc8143de49d4ea.
Disponibilidade dos sets da manutenção não foi comprovada. Não misturar versões. O gerador
recusa hashes ausentes ou divergentes.


## Tema e idioma

A mídia instala os temas nativos `argws` e `argws-dark`, verifica os assets compilados e o catálogo gettext pt_BR antes e depois da remontagem. O relatório `iso-themes-verify.json` acompanha a candidata. A configuração de fábrica seleciona `argws` e `pt_BR`. Consulte [TEMAS.md](../docs/TEMAS.md).
