# Pure result checks plus the Linux-only invocation used by the offline replay.
function Assert-TestReceipt([int]$code, [string[]]$lines) {
    if ($code -ne 0) { throw 'exit' }
    if ($lines -cmatch '[^\x20-\x7e]') { throw 'characters' }
    if (!$lines -or !$lines[-1].Equals('PASS', [StringComparison]::Ordinal) -or
        @($lines -cmatch '^PASS$').Count -ne 1) {
        throw 'summary'
    }
    if ($lines -cmatch '^\s*--- (FAIL|SKIP):') { throw 'incomplete' }
    [string[]]$starts = @()
    [string[]]$names = @()
    foreach ($line in $lines) {
        if ($line.Equals('PASS', [StringComparison]::Ordinal)) { continue }
        if ($line -cmatch '^=== RUN   (\S+)$') { $starts += $Matches[1]; continue }
        if ($line -cmatch '^\s*--- PASS: (\S+) \([0-9]+\.[0-9]+s\)$') { $names += $Matches[1]; continue }
        throw 'format'
    }
    if ($names.Count -ne 68 -or $starts.Count -ne 68) { throw 'count' }
    [Array]::Sort($starts, [StringComparer]::Ordinal)
    [Array]::Sort($names, [StringComparer]::Ordinal)
    if (![string]::Equals(($starts -join [char]10), ($names -join [char]10), [StringComparison]::Ordinal)) { throw 'inventory' }
    $raw = [Text.Encoding]::UTF8.GetBytes(($names -join [char]10) + [char]10)
    $digest = [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($raw))
    if ($digest -ne '2d58d87bd39482baf1abd3a7dfbc8a8b7f30b3a0079c2f1e0d65456789730edf') {
        throw 'inventory'
    }
}

function Invoke-LinuxTests([ValidateSet('native','guest')] [string]$arch) {
    $options = @('-test.v', '-test.count=1', '-test.timeout=120s')
    if ($arch -eq 'native') {
        $lines = & ./native.test @options 2>&1
    } else {
        $lines = & qemu-aarch64 ./guest.test @options 2>&1
    }
    return @{ Code = $LASTEXITCODE; Lines = $lines }
}
