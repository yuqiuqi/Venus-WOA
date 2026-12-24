# Launched only by tools.arguments inside a fresh private test directory.
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
if (!$IsLinux -or $PSVersionTable.PSVersion.ToString() -ne '7.6.11') {
    throw 'This reproducer requires PowerShell 7.6.11 on Linux'
}

if ($env:POWERSHELL_TELEMETRY_OPTOUT -ne '1' -or $env:POWERSHELL_UPDATECHECK -ne 'Off') {
    throw 'Offline environment missing'
}
Set-Location -LiteralPath $PSScriptRoot
if ((Get-FileHash ./native.test).Hash -ne '03a82e1800811b6fdd21357f2a1766268dc6cec97a5756a8d6c74d852bb7a2d1' -or
    (Get-FileHash ./guest.test).Hash -ne '1878b6a5cd847767a2d15cf6638772b8963bdabfcd4a482a06a7cd9b5d425d62') {
    throw 'Unexpected Linux executable'
}

# Recreate the unquoted invocation from the archived one-time validation.
$old = & ./native.test -test.v -test.count=1 -test.timeout=120s 2>&1
if ($LASTEXITCODE -ne 2 -or $old[0].ToString() -cne 'flag provided but not defined: -test') {
    throw 'Old invocation did not reproduce'
}
Write-Host 'Reproduced unquoted option failure (exit 2)'
. ./receipt.ps1

$script:misses = 0
function Reject([int]$rc, [string[]]$lines, [string]$reason) {
    try { Assert-TestReceipt $rc $lines } catch {
        if ($_.Exception.Message -cne $reason) { throw }
        return
    }
    Write-Host "Missed $reason"
    $script:misses++
}

foreach ($arch in 'native','guest') {
    $result = Invoke-LinuxTests $arch
    Assert-TestReceipt $result.Code $result.Lines
    [string[]]$good = $result.Lines
    Reject 0 ($good -creplace '^PASS$', ('PASS' + [char]0)) 'characters'
    Reject 0 ($good -creplace '=== RUN   TestWalk$', ('=== RUN   TestWalk' + [char]0)) 'characters'
    Reject 1 $good 'exit'
    Reject 0 ($good + 'PASS') 'summary'
    Reject 0 (@('PASS') + $good[0..($good.Count-2)]) 'summary'
    Reject 0 (@('--- FAIL: Extra (0.00s)') + $good) 'incomplete'
    Reject 0 (@('    --- SKIP: Extra (0.00s)') + $good) 'incomplete'
    Reject 0 ($good -cnotmatch '--- PASS: TestWalk ') 'count'
    Reject 0 ($good -creplace '--- PASS: TestWalk ', '--- PASS: TestBlock ') 'inventory'
    Reject 0 ($good -creplace '--- PASS: TestWalk ', '--- PASS: testwalk ') 'inventory'
    Reject 0 ($good -creplace '=== RUN   TestWalk$', '=== RUN   TestBlock') 'inventory'
    Reject 0 (@('malformed') + $good) 'format'
    Reject 0 ($good -cnotmatch '=== RUN   TestWalk$') 'count'
    Reject 0 ($good -creplace 'TestWalk', 'AnotherWalk') 'inventory'
    if (!$script:misses) { Write-Host "$arch passed 68 entries, rejected 14 faults" }
}
if ($script:misses) { exit 3 }
