$ErrorActionPreference = 'Stop'
$line = $args -join ' '
Add-Content -LiteralPath $env:ARGWS_TEST_LOG -Value $line
if ($line -eq 'api user --jq .login') { Write-Output 'wkarts'; exit 0 }
if ($line -like 'api --method GET --paginate --slurp orgs/opnsense/repos*') {
    Write-Output '[ [{"name":"core","private":false,"default_branch":"master","size":1234,"archived":false,"license":{"spdx_id":"BSD-2-Clause"}},{"name":"old","private":false,"default_branch":"main","size":42,"archived":true,"license":null}] ]'
    exit 0
}
if ($env:ARGWS_TEST_MODE -ne 'fork') { throw "Unexpected command in preview: $line" }
if ($line -eq 'api repos/wkarts/argws-firewall-core') {
    Write-Output '{"full_name":"wkarts/argws-firewall-core","fork":true,"parent":{"full_name":"opnsense/core"}}'
    exit 0
}
if ($line -eq 'api repos/wkarts/argws-firewall-old') {
    [Console]::Error.WriteLine('gh: Not Found (HTTP 404)')
    exit 1
}
if ($line -like 'api --method POST repos/opnsense/old/forks*') {
    Write-Output '{"full_name":"wkarts/argws-firewall-old","fork":true}'
    exit 0
}
throw "Unexpected mock call: $line"
