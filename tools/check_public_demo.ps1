#requires -Version 5.1
<#
.SYNOPSIS
  铁证 IronProof 公开 Demo 只读巡检脚本（Windows PowerShell 5.1）。

.DESCRIPTION
  依次检查主演示（ModelScope 创空间）的 /healthz、/api/meta、创空间页面，
  以及 GitHub Pages 备用离线页。只做公开 GET，不登录、不携带任何凭据、
  不输出响应全文或任何敏感字段；仅输出白名单内的状态字段。

  任一关键检查异常时退出码为 1；全部通过时退出码为 0。

.PARAMETER TimeoutSec
  单个请求超时时间（秒），默认 20，允许范围 1–120。

.PARAMETER JsonOut
  可选：将巡检结果写入 JSON 文件（不含敏感字段）。相对路径以当前目录解析。

.PARAMETER ExpectedVersion
  期望的 /api/meta version，默认 0.3.0。

.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File tools\check_public_demo.ps1
  powershell -NoProfile -ExecutionPolicy Bypass -File tools\check_public_demo.ps1 -TimeoutSec 30 -JsonOut digital_team\reports\public_demo_check.json
#>
[CmdletBinding()]
param(
    [ValidateRange(1, 120)]
    [int]$TimeoutSec = 20,
    [string]$JsonOut = '',
    [string]$ExpectedVersion = '0.3.0'
)

$ErrorActionPreference = 'Stop'
try {
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12 -bor [Net.SecurityProtocolType]::Tls11
} catch {
    # 老系统不支持组合时忽略，后续请求仍会使用默认协议
}

$UserAgent = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'

function Invoke-HttpProbe {
    param(
        [string]$Name,
        [string]$Url
    )
    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    $statusCode = 0
    $body = ''
    $err = ''
    try {
        $resp = Invoke-WebRequest -Uri $Url -UseBasicParsing -UserAgent $UserAgent -TimeoutSec $TimeoutSec -MaximumRedirection 5
        $statusCode = [int]$resp.StatusCode
        if ($resp.Content -is [byte[]]) {
            $body = [System.Text.Encoding]::UTF8.GetString($resp.Content)
        } else {
            $body = [string]$resp.Content
        }
    } catch {
        $err = $_.Exception.Message
        if ($_.Exception.Response) {
            try { $statusCode = [int]$_.Exception.Response.StatusCode } catch { $statusCode = 0 }
        }
    }
    $sw.Stop()
    return [pscustomobject]@{
        Name       = $Name
        Url        = $Url
        StatusCode = $statusCode
        ElapsedMs  = [int]$sw.ElapsedMilliseconds
        Body       = $body
        Error      = $err
    }
}

function ConvertFrom-JsonSafe {
    param([string]$Text)
    if ([string]::IsNullOrWhiteSpace($Text)) { return $null }
    try {
        return ($Text | ConvertFrom-Json)
    } catch {
        return $null
    }
}

function Get-PathValue {
    param($Object, [string[]]$Path)
    $current = $Object
    foreach ($segment in $Path) {
        if ($null -eq $current) { return $null }
        $prop = $current.PSObject.Properties[$segment]
        if ($null -eq $prop) { return $null }
        $current = $prop.Value
    }
    return $current
}

$results = New-Object System.Collections.Generic.List[object]

# 1) /healthz
$healthProbe = Invoke-HttpProbe -Name 'healthz' -Url 'https://gsym236998-ironproof.ms.show/healthz'
$healthJson = ConvertFrom-JsonSafe $healthProbe.Body
$healthOk = ($healthProbe.StatusCode -eq 200 -and $null -ne $healthJson -and (Get-PathValue $healthJson @('status')) -eq 'ok')
$healthDetail = if ($null -ne $healthJson) {
    'status={0}; service={1}; version={2}' -f (Get-PathValue $healthJson @('status')), (Get-PathValue $healthJson @('service')), (Get-PathValue $healthJson @('version'))
} elseif ($healthProbe.StatusCode -eq 0) {
    'request failed: ' + $healthProbe.Error
} else {
    'non-JSON or empty response'
}
$results.Add([pscustomobject]@{
    name       = 'main_healthz'
    url        = $healthProbe.Url
    status     = $healthProbe.StatusCode
    elapsed_ms = $healthProbe.ElapsedMs
    ok         = [bool]$healthOk
    detail     = $healthDetail
})

# 2) /api/meta
$metaProbe = Invoke-HttpProbe -Name 'api_meta' -Url 'https://gsym236998-ironproof.ms.show/api/meta'
$metaJson = ConvertFrom-JsonSafe $metaProbe.Body
$metaVersion = if ($null -ne $metaJson) { [string](Get-PathValue $metaJson @('version')) } else { '' }
$metaAiMode = if ($null -ne $metaJson) {
    $mode = Get-PathValue $metaJson @('ai', 'mode')
    if ($null -eq $mode) { $mode = Get-PathValue $metaJson @('mode') }
    [string]$mode
} else { '' }
$metaModelState = if ($null -ne $metaJson) {
    $state = Get-PathValue $metaJson @('ai', 'model_check', 'state')
    if ($null -eq $state) { $state = Get-PathValue $metaJson @('model_check', 'state') }
    [string]$state
} else { '' }
$metaOk = ($metaProbe.StatusCode -eq 200 -and $null -ne $metaJson -and $metaVersion -eq $ExpectedVersion -and $metaAiMode -eq 'live' -and $metaModelState -eq 'ok')
$metaDetail = if ($null -ne $metaJson) {
    'version={0}; ai.mode={1}; model_check.state={2}' -f $metaVersion, $metaAiMode, $metaModelState
} elseif ($metaProbe.StatusCode -eq 0) {
    'request failed: ' + $metaProbe.Error
} else {
    'non-JSON or empty response'
}
$results.Add([pscustomobject]@{
    name       = 'main_api_meta'
    url        = $metaProbe.Url
    status     = $metaProbe.StatusCode
    elapsed_ms = $metaProbe.ElapsedMs
    ok         = [bool]$metaOk
    detail     = $metaDetail
})

# 3) ModelScope studio page
$studioProbe = Invoke-HttpProbe -Name 'modelscope_studio' -Url 'https://www.modelscope.cn/studios/gsym236998/ironproof'
$studioExpired = ($studioProbe.Body -match '\\?"Status\\?"\s*:\s*\\?"Expired\\?"')
$studioOk = ($studioProbe.StatusCode -eq 200 -and -not $studioExpired)
$studioDetail = if ($studioProbe.StatusCode -eq 0) {
    'request failed: ' + $studioProbe.Error
} elseif ($studioProbe.StatusCode -ne 200) {
    'HTTP error'
} elseif ($studioExpired) {
    'page reached but embedded Status=Expired'
} else {
    'page reachable; no Expired marker'
}
$results.Add([pscustomobject]@{
    name       = 'modelscope_studio'
    url        = $studioProbe.Url
    status     = $studioProbe.StatusCode
    elapsed_ms = $studioProbe.ElapsedMs
    ok         = [bool]$studioOk
    detail     = $studioDetail
})

# 4) GitHub Pages offline fallback
$pagesProbe = Invoke-HttpProbe -Name 'github_pages' -Url 'https://yigenfeng0707-netizen.github.io/ironproof/'
$pagesMarker = ($pagesProbe.Body -match 'IronProof')
$pagesOk = ($pagesProbe.StatusCode -eq 200 -and $pagesMarker)
$pagesDetail = if ($pagesProbe.StatusCode -eq 0) {
    'request failed: ' + $pagesProbe.Error
} elseif ($pagesProbe.StatusCode -ne 200) {
    'HTTP error'
} elseif ($pagesMarker) {
    'page reachable; IronProof marker present'
} else {
    'page reachable but IronProof marker missing'
}
$results.Add([pscustomobject]@{
    name       = 'github_pages'
    url        = $pagesProbe.Url
    status     = $pagesProbe.StatusCode
    elapsed_ms = $pagesProbe.ElapsedMs
    ok         = [bool]$pagesOk
    detail     = $pagesDetail
})

$allOk = $true
foreach ($r in $results) {
    if (-not $r.ok) { $allOk = $false }
}

$checkedAt = [DateTime]::UtcNow.ToString('yyyy-MM-ddTHH:mm:ssZ')
Write-Output ('PUBLIC DEMO CHECK: ' + $(if ($allOk) { 'PASS' } else { 'FAIL' }) + ' | ' + $checkedAt + ' UTC')
foreach ($r in $results) {
    Write-Output ('{0} | {1} | HTTP {2} | {3} ms | {4} | {5}' -f $r.name, $(if ($r.ok) { 'PASS' } else { 'FAIL' }), $r.status, $r.elapsed_ms, $r.detail, $r.url)
}

if (-not [string]::IsNullOrWhiteSpace($JsonOut)) {
    $jsonPath = $JsonOut
    if (-not [System.IO.Path]::IsPathRooted($jsonPath)) {
        $jsonPath = Join-Path (Get-Location).Path $jsonPath
    }
    $jsonDir = Split-Path -Parent $jsonPath
    if ($jsonDir -and -not (Test-Path -LiteralPath $jsonDir)) {
        New-Item -ItemType Directory -Path $jsonDir -Force | Out-Null
    }
    $report = [pscustomobject]@{
        checked_at_utc   = $checkedAt
        timeout_sec      = $TimeoutSec
        expected_version = $ExpectedVersion
        overall          = $(if ($allOk) { 'PASS' } else { 'FAIL' })
        checks           = @($results | ForEach-Object {
            [pscustomobject]@{
                name       = $_.name
                url        = $_.url
                status     = $_.status
                elapsed_ms = $_.elapsed_ms
                ok         = $_.ok
                detail     = $_.detail
            }
        })
    }
    $jsonText = $report | ConvertTo-Json -Depth 6
    [System.IO.File]::WriteAllText($jsonPath, $jsonText, (New-Object System.Text.UTF8Encoding($false)))
    Write-Output ('JSON_OUT: ' + $jsonPath)
}

if ($allOk) { exit 0 } else { exit 1 }
