# Tema ARGWS e português do Brasil

A ISO 0.3.4-dev seleciona o tema nativo `argws` (claro) e o idioma `pt_BR`
na configuração de fábrica; `argws-dark` é uma opção. O tema é construído a
partir dos assets compilados da mesma versão do core, mantendo fontes, diálogos,
tabelas, interações, regras, ícones funcionais e licenças. A camada CSS ARGWS,
as paletas e os logotipos são mantidos neste repositório. Não utiliza CDN, scripts
externos, sistemas de análise ou novas conexões. A interface usa gettext nativo;
traduções ausentes e a interface de console/instalador podem permanecer em inglês.
O fuso horário não é alterado pelo idioma.

## Instalação existente (apenas em laboratório)

Não é necessário reinstalar para adicionar os temas. Crie um snapshot e mantenha
o console disponível. Extraia o pacote Transformer 0.3.4-dev verificado,
aplique o perfil compatível seguindo o README e execute:

```sh
python3 branding/install_themes.py install --root / --confirm
python3 branding/install_themes.py verify --root /
```

Em Sistema → Configurações → Geral (System → Settings → General se ainda estiver
em inglês), selecione **Portuguese (Brazil)** e o tema **argws** (ou **argws-dark**),
salve e recarregue a interface. O seletor de idioma por usuário continua tendo
precedência e a configuração existente de rede permanece intacta.
O instalador de temas somente cria diretórios novos, recusa divergências em
arquivos já instalados, é idempotente e não edita config.xml, não executa
restarts, não mexe em DHCP, PPPoE, PF/NAT, certificados ou permissões de login.

## Testes e rollback

O CI verifica os catálogos e os arquivos de temas no staging e na ISO remontada,
realiza teste gettext pelo PHP da mídia e mantém os gates de boot BIOS/UEFI.
Homologar visualmente em VM: login, menu recolhido/expandido, painel de widgets,
tabelas de regras, diálogos, formulários, estados de erro e ambos os temas
em resoluções desktop e móvel. Verificar idioma por usuário e tradução do menu.
A prévia estática em branding/preview.html demonstra a identidade, sem acesso
ao firewall nem valores reais. Não substituir o firewall de produção.

Rollback: selecionar o tema anterior e o idioma anterior pela interface;
se houver problema de acesso, restaurar o snapshot. Em upgrade da base,
validar os temas contra os novos arquivos e utilizar a revisão compatível;
não substituir automaticamente assets divergentes. Os identificadores
técnicos e os avisos legais permanecem preservados.
