# ARGWS Firewall - cópia dos repositórios de origem

O script Windows usa o GitHub CLI para inventariar **todos os repositórios públicos** da organização
de origem, inclusive arquivados. Não baixa código-fonte para o computador, não compila, não altera
o firewall existente, não toca no Proxmox e não modifica outros repositórios.

## Pré-requisito

Instale GitHub CLI e autentique-se na sua conta:

```powershell
winget install --id GitHub.cli
gh auth login
gh auth status
```

Mantenha os arquivos BAT e PS1 no mesmo diretório e execute no PowerShell ou no CMD.

### 1. Inventário sem alterações (padrão)

```cmd
ARGWS-Source-Mirror.bat
```

O plano contém nome de origem/destino, branch, tamanho informado pelo GitHub, licença, situação
de arquivamento e estado. O relatório JSON é salvo ao lado dos scripts.

### 2. Forks server-side (recomendado para a primeira cópia)

```cmd
ARGWS-Source-Mirror.bat -Execute -Mode Fork -Scope AllPublic
```

O GitHub cria os forks no namespace `wkarts/argws-firewall-*` sem transferir os fontes ao Windows.
Pede todas as branches (não só a padrão). A conclusão de cada fork é assíncrona; valide os refs
após o GitHub terminar. GitHub pode impedir um segundo fork na mesma rede de forks ou um nome já usado.
Os forks públicos mantêm sua relação com a origem e não podem se tornar privados por este fluxo.
O script não sobrescreve nem exclui repos existentes.

### 3. Repositórios independentes (sem vínculo de fork)

```cmd
ARGWS-Source-Mirror.bat -Execute -Mode Independent -Scope AllPublic
```

Cria destinos vazios independentes e um orquestrador privado dedicado
`wkarts/ARGWS-Firewall-Source-Mirror`; envia um workflow que roda no GitHub Actions.
Crie o token fine-grained **depois** dos destinos serem criados. Selecione apenas os destinos,
com Contents e Workflows leitura/escrita, Metadata leitura e Administration leitura/escrita
para a seleção da branch padrão. Utilize prazo curto e revogue o token após o import.
O GitHub CLI precisa de autorização para cadastrar o workflow no orquestrador (se necessário,
`gh auth refresh -h github.com -s workflow`). Os Actions dos destinos novos ou explicitamente
retomados ficam desabilitados durante a importação para não executar workflows upstream.
O token restrito é informado de modo oculto e cadastrado como secret, sem entrar no código ou logs.

O workflow clona os repositórios em runners descartáveis, replica branches e tags sem force-push,
confere todos os refs de origem e configura a branch padrão. Se houver Git LFS, tenta transferir
também os objetos. Não copia issues, PRs, releases, assets, settings, segredos ou refs de pull request.
Clones grandes como FreeBSD e ports podem exceder disco/tempo do runner ou limites de push do GitHub.
O script tenta transferências graduais sem reescrever histórico; falhas são visíveis, não ignoradas.
Para retomar destinos criados pelo script, use `-Resume`:

```cmd
ARGWS-Source-Mirror.bat -Execute -Mode Independent -Scope AllPublic -Resume
```

Não misture `Fork` e `Independent` sobre o mesmo prefixo. Use `-Prefix argws-src` para um conjunto
separado ou escolha somente os seis repositórios centrais com `-Scope Build`.
Use `-Private` apenas no modo Independent se desejar destinos privados. Verifique requisitos de
licença de redistribuição e mantenha atribuições e histórico.

## O que é necessário para uma distribuição própria

| Repositório | Função |
|---|---|
| core | Interface e lógica do firewall |
| src | Base FreeBSD e kernel |
| ports | Catálogo e integração de software |
| plugins | Extensões |
| tools | Orquestração de build, pacotes e imagens |
| installer | Instalador |

O inventário completo inclui outros repositórios públicos sem exigir que todos sejam necessários ao
build. Uma distribuição própria exige escolher versões compatíveis, ajustar o toolkit para suas
cópias, provisionar builder FreeBSD e infraestrutura de pacotes, assinar atualizações e validar a ISO.
A cópia dos fontes, isoladamente, não produz uma distribuição nem concede acesso a módulos comerciais.
Preserve licenças, avisos, alinhamento com upstream e correções de segurança.
