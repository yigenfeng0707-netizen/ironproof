#requires -Version 5.1
<#
.SYNOPSIS
  铁证 IronProof 提交材料安全打包脚本（Windows PowerShell 5.1，无 Python/Git 依赖）。

.DESCRIPTION
  按显式白名单收集提交材料，校验必需文件与真实用户证据，扫描文本密钥模式，
  生成 SHA256 清单并压缩为 zip。默认缺少材料即失败；-AllowIncomplete 可生成
  带“INCOMPLETE DRAFT”标记的草稿包用于测试；-DryRun 只打印清单，不写文件。

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File tools\build_submission_package.ps1 -DryRun -AllowIncomplete
  powershell -ExecutionPolicy Bypass -File tools\build_submission_package.ps1
#>
[CmdletBinding()]
param(
    [switch]$DryRun,
    [switch]$AllowIncomplete,
    [string]$OutputPath = ''
)

$ErrorActionPreference = 'Stop'
$Root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path.TrimEnd('\')
$RootPrefix = $Root + '\'
$BuildDir = Join-Path $Root 'build'
if ([string]::IsNullOrWhiteSpace($OutputPath)) {
    $OutputPath = Join-Path $BuildDir 'IronProof_作品材料_v1.zip'
} elseif (-not [System.IO.Path]::IsPathRooted($OutputPath)) {
    $OutputPath = Join-Path $Root $OutputPath
}

# 显式白名单：核心提交材料（必需）
$RequiredFiles = @(
    'submission\IronProof_PPT_v2.pdf',
    'submission\IronProof_PPT_v2.pptx',
    'submission\IronProof_PPT_v1_逐页内容与讲稿.md',
    'submission\IronProof_作品说明_v1.md',
    'submission\IronProof_3分钟实拍视频_分镜与口播.md',
    'submission\IronProof_Demo_3min_v1.mp4',
    'submission\IronProof_Demo_3min_v2.mp4',
    'submission\assets\ui-evidence.png',
    'submission\assets\ui-rootcause.png',
    'submission\assets\ui-report.png',
    'submission\assets\ui-ledger.png',
    'docs\evals\eval_report_20261226.md',
    'docs\evals\eval_run_20261226.json',
    'docs\evals\test_records.md',
    'docs\evals\cost-note.md',
    'docs\evals\ledger_redacted_20261230.csv',
    'docs\evals\ledger_redacted_20261231.csv',
    'docs\evals\artifact_8D_K-01_zh_20261231.docx',
    'studio\tests\golden.jsonl',
    'studio\app\static\demo\k01\README.md',
    'studio\app\static\demo\k01\k01_complaint.eml',
    'studio\app\static\demo\k01\k01_inspection.xlsx',
    'studio\app\static\demo\k01\k01_8d_history_2025.pdf',
    'studio\app\static\demo\k01\k01_photos\photo_2.jpg',
    'studio\app\static\demo\k01\k01_photos\photo_3.jpg',
    'README.md',
    'studio\README.md',
    'THIRD_PARTY_LICENSES.md',
    'docs\COMPLIANCE_PACK.md',
    'submission\OpenCSG提交页_字段核对清单.md',
    'submission\IronProof_官方规则逐条自评_v1.md',
    '07_专家团集体评估_v0.3.0.md',
    '08_项目进度与剩余冲刺清单_20261230.md'
)

# 真实用户证据：只纳入匿名摘要类 .md，明确不纳入原始录音/截图/客户文件。
$UserEvidencePatterns = @(
    'docs\interviews\insights_v1.md',
    'docs\interviews\INT-*_匿名纪要.md',
    'docs\advisor-feedback-v1.md',
    'docs\partners\DP-*_匿名反馈.md',
    'docs\partners\insights_v1.md'
)

$SensitivePathFragments = @(
    '\.env', '\.env\.', '\\secrets\\', '\\tokenAPI\\', '\\credentials\\', 'id_rsa', 'id_ed25519',
    '\.pem', '\.key', '\.pfx', '\.p12', '\\\.git\\', '__pycache__', 'node_modules'
)
$TextExtensions = @('.md', '.txt', '.json', '.jsonl', '.csv', '.py', '.js', '.html', '.css', '.yml', '.yaml', '.eml', '.svg', '.ps1')
$SecretPatterns = @(
    @{ Label = 'sk-'; Regex = 'sk-[A-Za-z0-9_\-]{16,}' },
    @{ Label = 'ms-'; Regex = 'ms-[A-Za-z0-9_\-]{24,}' },
    @{ Label = 'ghp_'; Regex = 'ghp_[A-Za-z0-9]{20,}' },
    @{ Label = 'github_pat_'; Regex = 'github_pat_[A-Za-z0-9_]{20,}' },
    @{ Label = 'AKIA'; Regex = 'AKIA[0-9A-Z]{16}' },
    @{ Label = 'private-key'; Regex = '-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----' }
)

function Get-RelativePathSafe {
    param([string]$FullPath)
    $full = [System.IO.Path]::GetFullPath($FullPath)
    if (-not $full.StartsWith($RootPrefix, [System.StringComparison]::OrdinalIgnoreCase)) {
        throw "路径越界（不在工作区内）：$FullPath"
    }
    return $full.Substring($RootPrefix.Length)
}

function Test-SensitivePath {
    param([string]$RelativePath)
    $normalized = $RelativePath.Replace('/', '\')
    foreach ($frag in $SensitivePathFragments) {
        if ($normalized -match $frag) { return $true }
    }
    return $false
}

function Test-SecretInFile {
    param([string]$FullPath, [string]$RelativePath)
    $ext = [System.IO.Path]::GetExtension($FullPath).ToLowerInvariant()
    if ($TextExtensions -notcontains $ext) { return @() }
    $hits = @()
    $lineNo = 0
    foreach ($line in [System.IO.File]::ReadAllLines($FullPath)) {
        $lineNo++
        foreach ($p in $SecretPatterns) {
            if ($line -match $p.Regex) {
                # 不输出命中值，只报告文件、行号与规则名。
                $hits += ('{0}:{1}:{2}' -f $RelativePath, $lineNo, $p.Label)
            }
        }
    }
    return $hits
}

$Selected = New-Object System.Collections.Generic.List[object]
$MissingRequired = New-Object System.Collections.Generic.List[string]
$SensitiveHits = New-Object System.Collections.Generic.List[string]

foreach ($rel in $RequiredFiles) {
    $full = Join-Path $Root $rel
    if (-not (Test-Path -LiteralPath $full -PathType Leaf)) {
        $MissingRequired.Add($rel)
        continue
    }
    if (Test-SensitivePath $rel) {
        throw "白名单中出现敏感路径，拒绝打包：$rel"
    }
    $Selected.Add([pscustomobject]@{ Relative = $rel; Full = (Resolve-Path -LiteralPath $full).Path; Group = 'required' })
}

# 可选真实用户证据：至少 1 份匿名摘要才视为齐全。
$EvidenceFound = New-Object System.Collections.Generic.List[object]
foreach ($pattern in $UserEvidencePatterns) {
    $fullPattern = Join-Path $Root $pattern
    $matches = @(Get-ChildItem -Path $fullPattern -File -ErrorAction SilentlyContinue)
    foreach ($m in $matches) {
        $rel = Get-RelativePathSafe $m.FullName
        if ($m.Extension.ToLowerInvariant() -ne '.md') { continue }
        if (Test-SensitivePath $rel) { continue }
        $already = $false
        foreach ($e in $EvidenceFound) { if ($e.Relative -ieq $rel) { $already = $true; break } }
        if (-not $already) {
            $EvidenceFound.Add([pscustomobject]@{ Relative = $rel; Full = $m.FullName; Group = 'user-evidence' })
        }
    }
}
foreach ($e in $EvidenceFound) { $Selected.Add($e) }
if ($EvidenceFound.Count -eq 0) {
    $MissingRequired.Add('docs\interviews\...匿名纪要/insights 或 docs\advisor-feedback-v1.md 或 docs\partners\DP-*_匿名反馈.md（至少 1 份真实匿名摘要）')
}

# 密钥扫描（仅文本文件；二进制文件在报告中注明未扫描）。
foreach ($item in $Selected) {
    $hits = Test-SecretInFile -FullPath $item.Full -RelativePath $item.Relative
    foreach ($h in $hits) { $SensitiveHits.Add($h) }
}

$Incomplete = ($MissingRequired.Count -gt 0)
if ($Incomplete -and -not $AllowIncomplete) {
    Write-Host 'PACKAGE: FAIL - 缺少必需材料（如需生成草稿测试包，请加 -AllowIncomplete）：'
    foreach ($m in $MissingRequired) { Write-Host ('  - ' + $m) }
    if ($SensitiveHits.Count -gt 0) {
        Write-Host 'SECRET SCAN: FAIL - 检测到疑似密钥模式：'
        foreach ($h in $SensitiveHits) { Write-Host ('  - ' + $h) }
    }
    exit 1
}
if ($SensitiveHits.Count -gt 0) {
    Write-Host 'PACKAGE: FAIL - 文本文件检测到疑似密钥模式，已拒绝打包：'
    foreach ($h in $SensitiveHits) { Write-Host ('  - ' + $h) }
    exit 1
}

Write-Host ('PACKAGE MODE: ' + $(if ($DryRun) { 'DRY-RUN' } else { 'BUILD' }))
Write-Host ('ROOT: ' + $Root)
Write-Host ('FILES TO INCLUDE: ' + $Selected.Count)
foreach ($item in $Selected) {
    Write-Host ('  [' + $item.Group + '] ' + $item.Relative)
}
if ($Incomplete) {
    Write-Host 'MISSING (ALLOWED BY -AllowIncomplete):'
    foreach ($m in $MissingRequired) { Write-Host ('  - ' + $m) }
} else {
    Write-Host 'MISSING: none'
}
Write-Host ('SECRET SCAN (text files): PASS (0 hits; binary files not scanned)')

if ($DryRun) {
    Write-Host ('OUTPUT (not created in DryRun): ' + $OutputPath)
    exit 0
}

$Staging = Join-Path $BuildDir ('_staging_' + [DateTime]::UtcNow.ToString('yyyyMMddHHmmss'))
if (Test-Path -LiteralPath $Staging) { Remove-Item -LiteralPath $Staging -Recurse -Force }
New-Item -ItemType Directory -Path $Staging -Force | Out-Null
try {
    foreach ($item in $Selected) {
        $dest = Join-Path $Staging $item.Relative
        $destDir = Split-Path -Parent $dest
        if (-not (Test-Path -LiteralPath $destDir)) { New-Item -ItemType Directory -Path $destDir -Force | Out-Null }
        Copy-Item -LiteralPath $item.Full -Destination $dest -Force
    }

    if ($Incomplete) {
        $statusLines = @(
            'INCOMPLETE DRAFT PACKAGE - NOT FOR SUBMISSION',
            'Generated (UTC): ' + [DateTime]::UtcNow.ToString('yyyy-MM-ddTHH:mm:ssZ'),
            'Missing items:',
            ($MissingRequired | ForEach-Object { '  - ' + $_ })
        )
        $statusPath = Join-Path $Staging '00_PACKAGE_STATUS.txt'
        [System.IO.File]::WriteAllLines($statusPath, [string[]]$statusLines, (New-Object System.Text.UTF8Encoding($false)))
    }

    $hashLines = New-Object System.Collections.Generic.List[string]
    $filesForHash = @(Get-ChildItem -LiteralPath $Staging -Recurse -File | Sort-Object FullName)
    foreach ($f in $filesForHash) {
        $rel = Get-RelativePathSafe $f.FullName
        if ($rel -ieq '00_SHA256SUMS.txt') { continue }
        $hash = (Get-FileHash -LiteralPath $f.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
        $hashLines.Add(($hash + '  ' + $rel.Replace('\', '/')))
    }
    $manifestPath = Join-Path $Staging '00_SHA256SUMS.txt'
    [System.IO.File]::WriteAllLines($manifestPath, $hashLines.ToArray(), (New-Object System.Text.UTF8Encoding($false)))

    if (-not (Test-Path -LiteralPath $BuildDir)) { New-Item -ItemType Directory -Path $BuildDir -Force | Out-Null }
    if (Test-Path -LiteralPath $OutputPath) { Remove-Item -LiteralPath $OutputPath -Force }
    $outDir = Split-Path -Parent $OutputPath
    if ($outDir -and -not (Test-Path -LiteralPath $outDir)) { New-Item -ItemType Directory -Path $outDir -Force | Out-Null }
    Compress-Archive -Path (Join-Path $Staging '*') -DestinationPath $OutputPath -CompressionLevel Optimal -Force

    $zip = Get-Item -LiteralPath $OutputPath
    $sizeMb = [math]::Round($zip.Length / 1MB, 2)
    Write-Host ('PACKAGE: ' + $(if ($Incomplete) { 'INCOMPLETE DRAFT CREATED' } else { 'OK' }))
    Write-Host ('OUTPUT: ' + $OutputPath)
    Write-Host ('SIZE_MB: ' + $sizeMb)
    Write-Host ('SHA256_MANIFEST: 00_SHA256SUMS.txt (' + $hashLines.Count + ' entries)')
    if ($Incomplete) { Write-Host 'WARNING: 草稿包包含缺失项，禁止作为正式提交材料。' }
    exit 0
}
finally {
    if (Test-Path -LiteralPath $Staging) { Remove-Item -LiteralPath $Staging -Recurse -Force -ErrorAction SilentlyContinue }
}
