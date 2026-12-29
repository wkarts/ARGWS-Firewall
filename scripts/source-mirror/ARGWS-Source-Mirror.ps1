#requires -Version 5.1
<#
.SYNOPSIS
  Inventaria e replica os repositorios publicos do projeto de origem no GitHub.
.DESCRIPTION
  Nenhum fonte e clonado para seu computador. Preview e o comportamento padrao.
  Fork: copia server-side. Independent: repos novos + GitHub Actions para importar
  branches/tags, com um token restrito fornecido pelo operador.
#>
[CmdletBinding()]
param(
    [ValidateSet('Fork','Independent')][string]$Mode = 'Fork',
    [ValidateSet('AllPublic','Build')][string]$Scope = 'AllPublic',
    [ValidatePattern('^[A-Za-z0-9][A-Za-z0-9-]{0,38}$')][string]$Owner = 'wkarts',
    [ValidatePattern('^[A-Za-z0-9][A-Za-z0-9_.-]{0,49}$')][string]$Prefix = 'argws-firewall',
    [switch]$Execute,
    [switch]$Private,
    [switch]$Resume
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$SourceOrg = 'opnsense'
$CoreSources = @('core','src','ports','plugins','tools','installer')
$Orchestrator = 'ARGWS-Firewall-Source-Mirror'
$OrchestratorMarker = 'ARGWS source migration orchestrator v1 (managed by its owner)'
$ReportPath = Join-Path $PSScriptRoot ('ARGWS-Source-Mirror-' + (Get-Date -Format 'yyyyMMdd-HHmmss') + '.json')

function Invoke-Gh {
    param([Parameter(Mandatory=$true)][string[]]$Arguments)
    $previous = $ErrorActionPreference
    try { $ErrorActionPreference = 'Continue'; $output = & gh @Arguments 2>&1; $code = $LASTEXITCODE }
    finally { $ErrorActionPreference = $previous }
    if ($code -ne 0) { throw ('gh falhou: ' + ($output -join "`n")) }
    return ($output -join "`n")
}
function Get-Repo {
    param([string]$FullName)
    $previous = $ErrorActionPreference
    try { $ErrorActionPreference = 'Continue'; $output = & gh api "repos/$FullName" 2>&1; $code = $LASTEXITCODE }
    finally { $ErrorActionPreference = $previous }
    $body = $output -join "`n"
    if ($code -eq 0) { return ($body | ConvertFrom-Json) }
    if ($body -match 'HTTP 404|Not Found') { return $null }
    throw "Falha ao consultar $FullName : $body"
}
function Save-Report {
    param([object[]]$Entries)
    @($Entries) | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $ReportPath -Encoding UTF8
}
function New-IndependentRepo {
    param([string]$Name,[string]$Description,[bool]$IsPrivate,[bool]$Init)
    $argsList = @('api','--method','POST','user/repos','-f',"name=$Name",'-f',"description=$Description",
        '-F',"private=$($IsPrivate.ToString().ToLowerInvariant())",'-F',"auto_init=$($Init.ToString().ToLowerInvariant())")
    return ((Invoke-Gh -Arguments $argsList) | ConvertFrom-Json)
}
if (-not (Get-Command gh -ErrorAction SilentlyContinue)) {
    throw 'Instale GitHub CLI: winget install --id GitHub.cli'
}
$authenticated = (Invoke-Gh -Arguments @('api','user','--jq','.login')).Trim()
if ($authenticated -ine $Owner) {
    throw "Sessao GitHub ativa: $authenticated. Este script exige autenticacao na conta $Owner. Use gh auth login."
}
if ($Mode -eq 'Fork' -and $Private) { throw 'Fork de repositorio publico permanece publico. Use Independent -Private.' }
if ($Mode -eq 'Fork' -and $Resume) { throw 'Resume destina-se ao modo Independent.' }

# Slurp receives pages from GitHub; this retrieves only metadata, never source files.
$pages = (Invoke-Gh -Arguments @('api','--method','GET','--paginate','--slurp',"orgs/$SourceOrg/repos",'-f','type=public','-F','per_page=100')) | ConvertFrom-Json
$catalog = @()
foreach ($page in @($pages)) {
    foreach ($item in @($page)) {
        if ($null -ne $item -and -not $item.private) { $catalog += $item }
    }
}
if ($catalog.Count -eq 0) { throw 'Inventario publico vazio. Nenhuma operacao realizada.' }
if ($Scope -eq 'Build') {
    $catalog = @($catalog | Where-Object { $CoreSources -contains $_.name })
    $missing = @($CoreSources | Where-Object { $_ -notin $catalog.name })
    if ($missing.Count -gt 0) { throw "Repositorios fundamentais ausentes: $($missing -join ', ')" }
}
$catalog = @($catalog | Sort-Object name)
$plan = @(
    foreach ($source in $catalog) {
        [pscustomobject]@{
            source = "$SourceOrg/$($source.name)"
            destination = "$Owner/$Prefix-$($source.name)"
            default_branch = [string]$source.default_branch
            size_kib = [long]$source.size
            archived = [bool]$source.archived
            license = if ($source.license) { $source.license.spdx_id } else { $null }
            mode = $Mode
            status = 'planned'
            detail = ''
        }
    }
)
Write-Host "`nARGWS Firewall - inventario de $($plan.Count) repositorios publicos"
$plan | Format-Table source,destination,default_branch,size_kib,archived -AutoSize
Save-Report -Entries $plan
Write-Host "Relatorio: $ReportPath"
if (-not $Execute) {
    Write-Host 'PREVIEW: nenhum repositorio criado ou alterado.'
    Write-Host 'Use -Execute para iniciar; -Mode Fork e o caminho server-side mais rapido.'
    exit 0
}
$pending = @()
foreach ($entry in $plan) {
    try {
        $target = Get-Repo -FullName $entry.destination
        $targetName = ($entry.destination -split '/',2)[1]
        if ($Mode -eq 'Fork') {
            if ($target) {
                if ($target.fork -and $target.PSObject.Properties['parent'] -and $target.parent.full_name -ieq $entry.source) {
                    $entry.status = 'already-forked'
                    Save-Report -Entries $plan
                    continue
                }
                throw 'Destino ja existe e nao e o fork direto esperado. Nunca sera sobrescrito.'
            }
            $result = (Invoke-Gh -Arguments @('api','--method','POST',"repos/$($entry.source)/forks",'-f',"name=$targetName",'-F','default_branch_only=false')) | ConvertFrom-Json
            if ($result.full_name -ine $entry.destination -or -not $result.fork) { throw 'Resposta inesperada ao criar fork.' }
            $entry.status = 'fork-requested'
            $entry.detail = 'GitHub cria os objetos de forma assincrona; confirme os refs antes do build.'
            Write-Host "Solicitado: $($entry.destination)"
        } else {
            $marker = "ARGWS independent source import: $($entry.source)"
            if ($target) {
                if ($target.fork -or $target.description -cne $marker) { throw 'Destino existente nao pertence a este importador; preservado.' }
                if (-not $Resume) { throw 'Destino ja existe; use -Resume somente para retomar esta importacao.' }
                if ([bool]$target.private -ne [bool]$Private) { throw 'Visibilidade existente difere do plano; preservada.' }
            } else {
                $target = New-IndependentRepo -Name $targetName -Description $marker -IsPrivate ([bool]$Private) -Init $false
                if ($target.full_name -ine $entry.destination -or $target.fork) { throw 'Resposta inesperada ao criar destino.' }
            }
            # Prevent imported upstream workflows from auto-running. Only newly
            # created or explicitly resumed import targets are affected.
            $null = Invoke-Gh -Arguments @('api','--method','PUT',"repos/$($entry.destination)/actions/permissions",'-F','enabled=false')
            $entry.status = 'ready-for-import'
            $pending += $entry
        }
    } catch {
        $entry.status = 'failed'
        $entry.detail = $_.Exception.Message
        Write-Warning "$($entry.source): $($entry.detail)"
    }
    Save-Report -Entries $plan
}

if ($Mode -eq 'Independent' -and $pending.Count -gt 0) {
    # Uploaded to a dedicated private repository; no checkout/source data on Windows.
    $workflow = @'
name: ARGWS independent source import
on:
  workflow_dispatch:
    inputs:
      plan:
        description: JSON array of selected source/destination pairs
        required: true
        type: string
permissions:
  contents: read
concurrency:
  group: source-import
  cancel-in-progress: false
jobs:
  import:
    strategy:
      fail-fast: false
      max-parallel: 2
      matrix:
        entry: ${{ fromJSON(inputs.plan) }}
    runs-on: ubuntu-24.04
    timeout-minutes: 360
    env:
      SOURCE: ${{ matrix.entry.source }}
      DEST: ${{ matrix.entry.destination }}
      DEFAULT_BRANCH: ${{ matrix.entry.default_branch }}
      GH_TOKEN: ${{ secrets.ARGWS_SOURCE_IMPORT_TOKEN }}
    steps:
      - name: Clone upstream and push branches and tags without force
        shell: bash
        run: |
          set -euo pipefail
          [[ "$SOURCE" =~ ^opnsense/[A-Za-z0-9_.-]+$ ]]
          [[ "$DEST" =~ ^[A-Za-z0-9-]+/[A-Za-z0-9_.-]+$ ]]
          [[ "${DEST%%/*}" == "${GITHUB_REPOSITORY%%/*}" ]]
          test -n "$GH_TOKEN"
          marker=$(gh api "repos/$DEST" --jq .description)
          [[ "$marker" == "ARGWS independent source import: $SOURCE" ]]
          [[ "$(gh api "repos/$DEST" --jq .fork)" == false ]]
          [[ "$(gh api "repos/$DEST/actions/permissions" --jq .enabled)" == false ]]
          git check-ref-format "refs/heads/$DEFAULT_BRANCH"
          gh auth setup-git
          git clone --bare "https://github.com/$SOURCE.git" source.git
          cd source.git
          git remote add destination "https://github.com/$DEST.git"
          git config push.followTags false
          git config remote.destination.mirror false
          echo "Available space:"
          df -h .
          if command -v git-lfs >/dev/null && test -n "$(git lfs ls-files --all)"; then
            git lfs fetch --all origin
            git lfs push --all destination
          fi
          # Never force, delete, or mirror refs/pull. For a 2 GiB pack refusal,
          # advance a branch in bounded first-parent batches and retry smaller.
          push_branch() {
            local ref="$1" current tip step idx pos sha remote_ref
            tip=$(git rev-parse "$ref")
            current=$(git ls-remote destination "$ref" | awk '{print $1}')
            if [[ -n "$current" ]]; then
              if ! git cat-file -e "$current^{commit}" 2>/dev/null; then
                git fetch --no-tags destination "$ref:refs/argws-check/$(basename "$ref")"
              fi
              git merge-base --is-ancestor "$current" "$tip" || {
                echo "Destination diverged: $ref. Refusing to overwrite."; return 1;
              }
              [[ "$current" != "$tip" ]] || return 0
            fi
            if git push destination "$ref:$ref"; then return 0; fi
            mapfile -t history < <(git rev-list --first-parent --reverse "$tip")
            pos=0
            if [[ -n "$current" ]]; then
              for ((idx=0; idx<${#history[@]}; idx++)); do
                if [[ "${history[idx]}" == "$current" ]]; then pos=$((idx+1)); break; fi
              done
              # Current can be a merge side; never replace it non-fast-forward.
              [[ "$pos" -gt 0 ]] || { echo "Destination not on first-parent path: $ref"; return 1; }
            fi
            step=1000
            while ((pos < ${#history[@]})); do
              idx=$((pos + step - 1))
              ((idx < ${#history[@]})) || idx=$(("${#history[@]}" - 1))
              sha=${history[idx]}
              if git push destination "$sha:$ref"; then
                pos=$((idx+1))
              elif ((step > 1)); then
                step=$((step/2))
              else
                echo "One commit could not be transferred. Stop without rewriting history."
                return 1
              fi
            done
          }
          push_branch "refs/heads/$DEFAULT_BRANCH"
          while IFS= read -r ref; do
            [[ "$ref" == "refs/heads/$DEFAULT_BRANCH" ]] || push_branch "$ref"
          done < <(git for-each-ref --format='%(refname)' refs/heads)
          # Tags are sent without force; an existing divergent tag fails the job.
          if ! git push destination --tags; then
            while IFS= read -r ref; do git push destination "$ref:$ref"; done < <(git for-each-ref --format='%(refname)' refs/tags)
          fi
          git for-each-ref --format='%(objectname)%09%(refname)' refs/heads refs/tags | sort > /tmp/source-refs
          git ls-remote --refs destination 'refs/heads/*' 'refs/tags/*' | sort > /tmp/destination-refs
          # Extra ARGWS branches are allowed, but every upstream branch/tag must match.
          if [[ -n "$(comm -23 /tmp/source-refs /tmp/destination-refs)" ]]; then
            echo "Missing or divergent source refs"; comm -23 /tmp/source-refs /tmp/destination-refs; exit 1
          fi
          gh api --method PATCH "repos/$DEST" -f "default_branch=$DEFAULT_BRANCH" >/dev/null
          echo "Validated refs: $(wc -l </tmp/source-refs)"
          echo "Imported $SOURCE to $DEST"
'@
    $orchestratorFull = "$Owner/$Orchestrator"
    $controller = Get-Repo -FullName $orchestratorFull
    if (-not $controller) {
        $controller = New-IndependentRepo -Name $Orchestrator -Description $OrchestratorMarker -IsPrivate $true -Init $true
    } elseif ($controller.description -cne $OrchestratorMarker -or -not $controller.private -or $controller.fork) {
        throw 'Repositorio orquestrador existente nao e o repositorio privado esperado; preservado.'
    }
    $workflowPath = "repos/$orchestratorFull/contents/.github/workflows/mirror.yml"
    $previous = $ErrorActionPreference
    try { $ErrorActionPreference = 'Continue'; $existing = & gh api $workflowPath 2>&1; $existingCode = $LASTEXITCODE }
    finally { $ErrorActionPreference = $previous }
    $bytes = [Text.Encoding]::UTF8.GetBytes($workflow)
    if ($existingCode -eq 0) {
        $remoteWorkflow = (($existing -join "`n") | ConvertFrom-Json).content
        $remoteText = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($remoteWorkflow))
        if ($remoteText -cne $workflow) { throw 'Workflow existente difere; revise manualmente. Nao sera sobrescrito.' }
    } else {
        if (($existing -join "`n") -notmatch 'HTTP 404|Not Found') { throw 'Falha ao verificar workflow existente.' }
        $payload = @{ message='ci: configure independent ARGWS source import'; content=[Convert]::ToBase64String($bytes); branch=$controller.default_branch } | ConvertTo-Json -Compress
        $payload | & gh api --method PUT $workflowPath --input - | Out-Null
        if ($LASTEXITCODE -ne 0) { throw 'Nao foi possivel criar workflow. Verifique a permissao workflow da sessao gh.' }
    }
    Write-Host "`nCrie um fine-grained PAT em https://github.com/settings/personal-access-tokens/new"
    Write-Host 'Selecione SOMENTE os repositorios de destino novos. Contents: read/write; Workflows: read/write; Metadata: read.'
    Write-Host 'Administration: read/write para verificar Actions desativadas e configurar a branch padrao.'
    Write-Host 'Defina prazo curto. O token nunca sera impresso nem salvo no relatorio.'
    $secure = Read-Host 'Cole o token restrito' -AsSecureString
    $ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
    try {
        $plain = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr)
        if ([string]::IsNullOrWhiteSpace($plain)) { throw 'Token vazio.' }
        $plain | & gh secret set ARGWS_SOURCE_IMPORT_TOKEN --repo $orchestratorFull
        if ($LASTEXITCODE -ne 0) { throw 'Nao foi possivel cadastrar secret.' }
    } finally {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr)
        Remove-Variable plain -ErrorAction SilentlyContinue
        $secure.Dispose()
    }
    if ($pending.Count -gt 256) { throw 'Mais de 256 repositorios: reduza o escopo ou divida o plano em lotes.' }
    $matrix = @($pending | ForEach-Object { @{source=$_.source;destination=$_.destination;default_branch=$_.default_branch} })
    $matrixJson = ConvertTo-Json -InputObject $matrix -Depth 4 -Compress
    # Give GitHub time to index the new workflow, then dispatch an exact plan.
    Start-Sleep -Seconds 5
    $dispatch = @{ plan = $matrixJson } | ConvertTo-Json -Compress
    $dispatch | & gh workflow run mirror.yml --repo $orchestratorFull --ref $controller.default_branch --json
    if ($LASTEXITCODE -ne 0) { throw 'Falha ao disparar a importacao; verifique Actions no orquestrador.' }
    foreach ($entry in $pending) { $entry.status = 'workflow-dispatched'; $entry.detail = "https://github.com/$orchestratorFull/actions" }
    Save-Report -Entries $plan
    Write-Host "Imports disparados: https://github.com/$orchestratorFull/actions"
    Write-Host 'Apos todos os jobs, revogue o PAT e remova ARGWS_SOURCE_IMPORT_TOKEN do orquestrador.'
}
Save-Report -Entries $plan
$plan | Format-Table source,destination,status -AutoSize
if (@($plan | Where-Object status -eq 'failed').Count -gt 0) { exit 2 }
exit 0
