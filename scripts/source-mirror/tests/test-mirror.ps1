$ErrorActionPreference = 'Stop'
$scriptPath = Join-Path $PSScriptRoot '..\ARGWS-Source-Mirror.ps1'
$tokens = $null
$errors = $null
$null = [System.Management.Automation.Language.Parser]::ParseFile($scriptPath,[ref]$tokens,[ref]$errors)
if ($errors.Count -gt 0) { throw ($errors | Out-String) }
$work = Join-Path ([IO.Path]::GetTempPath()) ('argws-mirror-test-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory $work | Out-Null
$priorPath = $env:PATH
try {
    Copy-Item $scriptPath (Join-Path $work 'ARGWS-Source-Mirror.ps1')
    Copy-Item (Join-Path $PSScriptRoot 'mock-gh.ps1') (Join-Path $work 'mock-gh.ps1')
    @'
@echo off
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0mock-gh.ps1" %*
exit /b %ERRORLEVEL%
'@ | Set-Content (Join-Path $work 'gh.cmd') -Encoding Ascii
    $env:PATH = "$work;$priorPath"
    $env:ARGWS_TEST_LOG = Join-Path $work 'calls.log'
    $env:ARGWS_TEST_MODE = 'preview'
    $selected = Get-Command gh
    if ($selected.Source -ne (Join-Path $work 'gh.cmd')) { throw 'Mock command not selected; refusing external calls.' }
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $work 'ARGWS-Source-Mirror.ps1')
    if ($LASTEXITCODE -ne 0) { throw 'Preview failed' }
    $report = Get-ChildItem $work -Filter 'ARGWS-Source-Mirror-*.json' | Select-Object -First 1
    $inventory = Get-Content $report.FullName -Raw | ConvertFrom-Json
    if (@($inventory).Count -ne 2 -or @($inventory | Where-Object archived).Count -ne 1) { throw 'Incorrect all-public inventory' }
    if (Get-Content $env:ARGWS_TEST_LOG | Select-String 'POST|PUT|PATCH') { throw 'Preview issued a write' }
    Remove-Item $report.FullName
    $env:ARGWS_TEST_MODE = 'fork'
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $work 'ARGWS-Source-Mirror.ps1') -Mode Fork -Scope AllPublic -Execute
    if ($LASTEXITCODE -ne 0) { throw 'Fork mock failed' }
    $report = Get-ChildItem $work -Filter 'ARGWS-Source-Mirror-*.json' | Select-Object -First 1
    $result = Get-Content $report.FullName -Raw | ConvertFrom-Json
    if (@($result | Where-Object status -eq 'fork-requested').Count -ne 1) { throw 'Missing fork request' }
    if (@($result | Where-Object status -eq 'already-forked').Count -ne 1) { throw 'Existing fork not detected' }
    $writes = @(Get-Content $env:ARGWS_TEST_LOG | Select-String 'POST')
    if ($writes.Count -ne 1 -or $writes[0].Line -notmatch 'default_branch_only=false') { throw 'Unexpected write request' }
    Write-Host 'PASS: PowerShell parsed, preview is read-only, public inventory includes archived, fork requests are idempotent.'
} finally {
    $env:PATH = $priorPath
    Remove-Item Env:ARGWS_TEST_LOG -ErrorAction SilentlyContinue
    Remove-Item Env:ARGWS_TEST_MODE -ErrorAction SilentlyContinue
    Remove-Item -LiteralPath $work -Recurse -Force
}
