# One hosted validation only. Source files are hash-checked before this script runs.
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

function Check([bool]$ok, [string]$reason) {
    if (!$ok) { Write-Host $reason; throw 'gate failed' }
}

function Digest([string]$path) {
    (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash
}

function VerifyMachine([string]$path, [bool]$object = $false, [bool]$driver = $false) {
    $bytes = [IO.File]::ReadAllBytes((Resolve-Path -LiteralPath $path).Path)
    $coff = 0
    if (!$object) {
        $pe = [BitConverter]::ToInt32($bytes, 60)
        Check ([BitConverter]::ToUInt32($bytes, $pe) -eq 0x4550) 'PE signature'
        $coff = $pe + 4
        if ($driver) {
            $opt = $coff + 20
            Check ([BitConverter]::ToUInt16($bytes, $opt) -eq 0x20b) 'PE32+'
            Check ([BitConverter]::ToUInt16($bytes, $opt + 68) -eq 1) 'native subsystem'
            Check ([BitConverter]::ToUInt32($bytes, $opt + 16) -gt 0) 'entry point'
        }
    }
    Check ([BitConverter]::ToUInt16($bytes, $coff) -eq 0xaa64) 'machine mismatch'
}

function TestToolbox {
    $env:GOENV = 'off'
    $env:GOWORK = 'off'
    $env:GOTOOLCHAIN = 'local'
    $env:GOPROXY = 'off'
    $env:CGO_ENABLED = '0'
    $env:GOFLAGS = ''
    $env:GOCACHE = Join-Path $PWD 'cache'
    $env:GOROOT = Join-Path $env:RUNNER_TOOL_CACHE 'go\1.27.5\arm64'
    $go = Join-Path $env:GOROOT 'bin\go.exe'
    Check (Test-Path -LiteralPath $go) 'cached native Go 1.27.5 absent'
    VerifyMachine $go
    $identity = & $go env GOVERSION GOHOSTOS GOHOSTARCH GOOS GOARCH
    Check ($LASTEXITCODE -eq 0 -and ($identity -join '/') -eq 'go1.27.5/windows/arm64/windows/arm64') 'Go identity'
    Write-Host "Go $identity SHA256 $(Digest $go)"
    & $go test -c -tags=purego -trimpath -buildvcs=false -o toolbox.test.exe *> compile.log
    Check ($LASTEXITCODE -eq 0) 'toolbox compilation failed'
    VerifyMachine 'toolbox.test.exe'
    Write-Host "Compiled toolbox tests ARM64 SHA256 $(Digest 'toolbox.test.exe')"
    $result = & .\toolbox.test.exe -test.v -test.count=1 -test.timeout=120s 2>&1
    $rc = $LASTEXITCODE
    [string[]]$names = foreach ($line in $result) {
        if ($line -match '^\s*--- PASS: (\S+) ') { $Matches[1] }
        if ($line -match '^\s*--- (SKIP|FAIL): (\S+) ') {
            Write-Host "Incomplete test $($Matches[2])"
            throw 'test failed or skipped'
        }
    }
    Check ($rc -eq 0 -and $names.Count -eq 68 -and $result[-1] -eq 'PASS') 'test count or exit'
    [Array]::Sort($names, [StringComparer]::Ordinal)
    $raw = [Text.Encoding]::UTF8.GetBytes(($names -join [char]10) + [char]10)
    $id = [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($raw))
    Check ($id -eq '2d58d87bd39482baf1abd3a7dfbc8a8b7f30b3a0079c2f1e0d65456789730edf') 'test inventory'
    Write-Host "Native Windows ARM64 user-mode tests passed 68 SHA256 $id"
}

function TestKit {
    $pf = [Environment]::GetFolderPath('ProgramFilesX86')
    $vswhere = Join-Path $pf 'Microsoft Visual Studio\Installer\vswhere.exe'
    $kits = Join-Path $pf 'Windows Kits\10'
    $installed = & $vswhere -all -products '*' -property installationVersion
    Check ($LASTEXITCODE -eq 0) 'VS inventory'
    $kit = '10.0.26100.0'
    $headers = Test-Path "$kits\Include\$kit\km\ntddk.h"
    $sdk = Test-Path "$kits\Include\$kit\um\Windows.h"
    $libs = Test-Path "$kits\Lib\$kit\km\arm64\ntoskrnl.lib"
    $wdk = @(Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*',
        'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*' |
        Where-Object { $_.PSObject.Properties['DisplayVersion'] -and $_.PSObject.Properties['DisplayName'] -and $_.DisplayName -match '^Windows Driver Kit( |$)' } |
        Select-Object -ExpandProperty DisplayVersion)
    Write-Host "VS $installed WDK $wdk SDK $kit headers=$sdk km=$headers ARM64lib=$libs"
    $vs = & $vswhere -latest -products '*' -version '[17.0,18.0)' -requires Microsoft.VisualStudio.Component.VC.Tools.ARM64 -property installationPath
    Check ($LASTEXITCODE -eq 0 -and !!$vs) 'blocked: supported VS2022 ARM64 tools absent'
    Check ($headers -and $sdk -and $libs -and ($wdk -contains '10.1.26100.6584')) 'blocked: matching WDK and SDK absent'
    $msbuild = Join-Path $vs 'MSBuild\Current\Bin\arm64\MSBuild.exe'
    $vc = Get-Content "$vs\VC\Auxiliary\Build\Microsoft.VCToolsVersion.default.txt" -Raw
    $tools = Join-Path $vs "VC\Tools\MSVC\$($vc.Trim())\bin\Hostarm64\arm64"
    foreach ($native in @("$tools\cl.exe", "$tools\link.exe")) { VerifyMachine $native }
    foreach ($exe in @($msbuild, "$tools\cl.exe", "$tools\link.exe", "$tools\dumpbin.exe")) {
        Check ((Get-AuthenticodeSignature -LiteralPath $exe).Status -eq 'Valid') 'tool signature'
        Write-Host "$([IO.Path]::GetFileName($exe)) $((Get-Item $exe).VersionInfo.FileVersion)"
    }
    $targets = "$vs\MSBuild\Microsoft\VC\v170\Platforms\ARM64\PlatformToolsets\WindowsKernelModeDriver10.0\Toolset.props"
    Check (Test-Path $targets) 'WDK platform toolset absent'
    $options = @('smoke.vcxproj','/nologo','/m:1','/nr:false','/p:Configuration=Release',
        '/p:Platform=ARM64','/p:PreferredToolArchitecture=arm64','/p:WindowsTargetPlatformVersion=10.0.26100.0')
    & $msbuild @options /t:ClCompile *> compile.log
    Check ($LASTEXITCODE -eq 0) 'WDK compile failed'
    VerifyMachine 'obj\smoke.obj' $true
    Write-Host "Compiled WDK ARM64 object SHA256 $(Digest 'obj\smoke.obj')"
    & $msbuild @options /t:Link *> link.log
    Check ($LASTEXITCODE -eq 0) 'WDK link failed'
    VerifyMachine 'bin\smoke.sys' $false $true
    $imports = & "$tools\dumpbin.exe" /nologo /imports bin\smoke.sys
    Check ($LASTEXITCODE -eq 0) 'import inspection'
    foreach ($line in $imports) {
        if ($line -match '^\s+(\S+\.(dll|exe|sys))\s*$') {
            Check ($Matches[1] -eq 'ntoskrnl.exe') 'unexpected import'
        }
    }
    Write-Host "Linked WDK ARM64 smoke only SHA256 $(Digest 'bin\smoke.sys')"
}

$failed = $false
foreach ($phase in 'toolbox','validation') {
    Push-Location $phase
    try {
        if ($phase -eq 'toolbox') { TestToolbox } else { TestKit }
    } catch {
        $failed = $true
        Write-Host "$phase incomplete at script line $($_.InvocationInfo.ScriptLineNumber)"
    } finally {
        Pop-Location
    }
}
if ($failed) { throw 'One or more validation gates did not pass' }
