# Windows PowerShell 5.1. No administrator rights or Python required.
param([ValidateSet('install','uninstall')] [string]$Action, [string]$Target='', [string]$Directory='', [switch]$LegacyPayload, [switch]$DevelopmentF5)
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
$exeHash='D4584FDAF6593CA08696715C8FB773A87BDE28727C92B6B7F796C9B01AAB16FE'
$loaderHash='8A450EEE6CC76A43848689F18A22ABFDFCCC53D0BD2F5AA7CFE6E2122E1784F0'
$legacyHash='67979E08F9712712038127F9882BBF8839673C21106EFA975F97362D6A8A2C76'
$previousBuild='3CA279A898FB5290EE2B93D25317C9148E8B52BB16AC63D8D5B36848D2A01924'
$older=@($previousBuild,'236E5F0693E8BDB58A45C51DD6057873B7FA945DC5A88380C62C57AC0BD609A9',
 '155e9ce640007ec513a3d33c42cee92cc25da7ce8389165547041554d78fa6fa',
 'b6e956f92c9592cf1742563af63c32a25548bf046932485c2d2444a220a855ae',
 '9a7c8cd43cc6b322fc90df265006933519f2517714fea60793c2aaa0665ed834',
 '40ac2fa64e9a54ce91400326551f984dfb3177890489ffb56b50b0b6100af75d',
 '586cc7f5fe0d1cf57cb5fe2d6e61611878fded5691fdf8dd0b43007c286b9090',
 '1ab612bd9c4fb6bdcfab44a18fec82ac70005d2f34b0fdea38c5f31c41aeb7aa',
 '9d843873954e02a35e9ee4c935e0c8732b1f313d581fc8321768176ceb70ef25')

function Get-SetupText([string]$Chinese,[string]$English) {
    if ($env:HIO4_SETUP_LANG -eq 'zh' -or ($env:HIO4_SETUP_LANG -ne 'en' -and [Globalization.CultureInfo]::CurrentUICulture.TwoLetterISOLanguageName -eq 'zh')) {return $Chinese}
    return $English
}
function Assert-PlainPath([string]$path) {
    if ((Test-Path -LiteralPath $path) -and ((Get-Item -Force -LiteralPath $path).Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw (Get-SetupText "不处理链接或联接目录 $path" "Linked folders and reparse points are not supported $path")
    }
}
function Read-Digest([string]$path) {
    Assert-PlainPath $path
    if (!(Test-Path -LiteralPath $path)) {return 'absent'}
    if (![IO.File]::Exists($path)) {throw (Get-SetupText "文件路径已被占用 $path" "Path occupied $path")}
    $stream=[IO.File]::OpenRead($path)
    $sha=[Security.Cryptography.SHA256]::Create()
    try {return [BitConverter]::ToString($sha.ComputeHash($stream)).Replace('-','')}
    finally {$sha.Dispose();$stream.Dispose()}
}
function Find-GameRoot {
    $steam=(Get-ItemProperty 'HKCU:\Software\Valve\Steam' -ErrorAction SilentlyContinue | Select-Object -ExpandProperty SteamPath -ErrorAction SilentlyContinue)
    $machine=Get-ItemProperty 'HKLM:\SOFTWARE\WOW6432Node\Valve\Steam' -ErrorAction SilentlyContinue | Select-Object -ExpandProperty InstallPath -ErrorAction SilentlyContinue
    $roots=@($steam,$machine,"${env:ProgramFiles(x86)}\Steam") | Where-Object {$_}
    $libraries=@($roots)
    foreach ($root in $roots) {
        $file=Join-Path $root 'steamapps\libraryfolders.vdf'
        if ([IO.File]::Exists($file)) {
            foreach ($line in [IO.File]::ReadLines($file)) {
                if ($line -match '^\s*"path"\s*"([^"]+)"') {$libraries+=$Matches[1].Replace('\\','\')}
            }
        }
    }
    $found=@($libraries | ForEach-Object {
        $candidate=[IO.Path]::GetFullPath((Join-Path $_ 'steamapps\common\Hearts of Iron IV'))
        if ([IO.File]::Exists((Join-Path $candidate 'hoi4.exe'))) {$candidate}
    } | Sort-Object -Unique)
    if ($found.Count -eq 1) {return $found[0]}
    $found | ForEach-Object {Write-Host $_}
    return (Read-Host (Get-SetupText '请指定含 hoi4.exe 的游戏目录' "Enter the full path to the folder containing hoi4.exe")).Trim('"')
}
function Set-VerifiedFile($dest,$before,$source,$after) {
    if ((Read-Digest $dest) -ne $before) {throw (Get-SetupText "文件已发生变化 $dest" "The file has changed $dest")}
    if ($after -eq $before) {return}
    if ($after -eq 'absent') {[IO.File]::Delete($dest);return}
    $tmp=$dest+'.'+[guid]::NewGuid().ToString('N')+'.tmp'
    try {
        [IO.File]::Copy($source,$tmp)
        if ((Read-Digest $tmp) -ne $after -or (Read-Digest $dest) -ne $before) {throw (Get-SetupText "写入前校验失败 $dest" "Pre-write verification failed $dest")}
        if ($before -eq 'absent') {[IO.File]::Move($tmp,$dest)}
        else {[IO.File]::Replace($tmp,$dest,[System.Management.Automation.Language.NullString]::Value)}
    } finally {if ([IO.File]::Exists($tmp)) {[IO.File]::Delete($tmp)}}
}
function Invoke-ModelSetup {
    $sourceTree=$PSScriptRoot.EndsWith('\ModelManager\kernel',[StringComparison]::OrdinalIgnoreCase)
    # A legacy single-work export may still carry the pre-F1 reader.
    # Never accept that installer as an upgrade for a multi-work installation.
    $legacy=$LegacyPayload.IsPresent
    if ($legacy -and $sourceTree) {throw (Get-SetupText '仅旧版单作品工具可选用旧插件。' "Only legacy single-mod tools may select the old plugin.")}
    $modelHash='D429C08BFECD8BD7A6F5E666013AC36A68F8A41F12138A34DBE4938522AA69EB'
    $version='0.9.27 F3.1 (F4)'
    Write-Host 'HIO4 Model Plugin'
    $known=@($previousBuild,'98A696251A5811950FB916C37FBFE1E5E53DB2630BD09D5FED292D7859D2B46A')
    if ($legacy) {
        $modelHash=$legacyHash
        $version='0.9.27.1 (legacy)'
        $older=$script:older+$known
    } else {
        $known+=@($legacyHash,
            '8A89D25B36B70F51C1A9C67342879B4EA736697BF2FB74B6DAF3EAB453A475A6',
            'B1A67D07AB8EC3491F51AD2FCFD71CCC7049755D6F95EB63BEFE70A3CA45F20F',
            '0F70227C72417B375A38E3D8042238DAC39DAD332A8DD01909DBAEB9501FA41A')
        $older=$script:older+$known+@('73A483F7C9955390844F8B6AD4D59C994A79BE07637658549639EB49BEF803C8')
    }
    if ($DevelopmentF5) {
        if (!$sourceTree -or $legacy) {throw (Get-SetupText 'F5 仅用于开发源码目录。' "F5 requires the development source tree.")}
        $older+=@($modelHash,'3F173629AA8980D9B18C73B1E914F11945DA9146F4CBC951AB1799C5E4ECBA0E')
        $known+=@($modelHash,'3F173629AA8980D9B18C73B1E914F11945DA9146F4CBC951AB1799C5E4ECBA0E')
        $modelHash='FC08174807C6A41F9AB9605643C312A7BC1201E2EF392BF253F09B9E3524A0AE'
        $version='0.9.27 F5.1'
    }
    $known+=@($modelHash)
    $preview=$Target -eq 'check'
    $pauseModel=$Action -eq 'uninstall' -and $Target -eq 'disable'
    $resumeModel=$Action -eq 'install' -and $Target -eq 'restore'
    if ($preview -or $pauseModel -or $resumeModel) {$path=$Directory}
    elseif ($Directory) {throw (Get-SetupText '参数无效' "Invalid argument.")}
    else {$path=$Target}
    if (!$path) {$path=Find-GameRoot}
    if (!$path -or ![IO.Path]::IsPathRooted($path)) {throw (Get-SetupText '请指定完整游戏目录' "Enter the full game folder path.")}
    $game=[IO.Path]::GetFullPath($path).TrimEnd('\')
    Write-Host (Get-SetupText "目标 $game" "Target $game")
    if ($PSScriptRoot -eq $game -or $PSScriptRoot -eq (Join-Path $game 'plugins')) {
        throw (Get-SetupText '请将安装工具解压至游戏目录外，再执行操作。' "Extract the installer outside the game folder first.")
    }
    Assert-PlainPath $game
    $exe=Read-Digest (Join-Path $game 'hoi4.exe')
    if ($exe -eq 'absent' -or (($Action -eq 'install' -or $pauseModel) -and $exe -ne $exeHash)) {throw (Get-SetupText '游戏版本未通过校验，不执行安装。' "Unsupported game executable. Installation stopped.")}
    if (!$preview -and (Get-Process -Name hoi4 -ErrorAction SilentlyContinue)) {throw (Get-SetupText '请先退出游戏。' "Exit the game first.")}
    $plugins=Join-Path $game 'plugins'
    Assert-PlainPath $plugins
    $loader=Join-Path $game 'version.dll'
    $oldPath=Join-Path $plugins 'hio4_names.dll'
    $newPath=Join-Path $plugins 'hio4_model_plugin.dll'
    $oldPresent=(Read-Digest $oldPath) -ne 'absent'
    $newPresent=(Read-Digest $newPath) -ne 'absent'
    if (($oldPresent -and $newPresent) -or ($legacy -and $newPresent)) {
        throw (Get-SetupText '检测到新旧插件冲突，请保留文件并先核对安装记录。' "Conflicting old and new plugins. Keep both files and check the installation record.")
    }
    $migrate=$oldPresent -and !$legacy
    $model=if ($oldPresent -or $legacy) {$oldPath} else {$newPath}
    $l=Read-Digest $loader
    $m=Read-Digest $model
    $id=[BitConverter]::ToString([Security.Cryptography.SHA256]::Create().ComputeHash([Text.Encoding]::UTF8.GetBytes($game.ToLowerInvariant()))).Replace('-','')
    $base=Join-Path $env:LOCALAPPDATA 'HIO4ModelPlugin'
    $data=Join-Path $base $id
    Assert-PlainPath $base
    Assert-PlainPath $data
    $receipt=Join-Path $data 'install.json'
    $oldPause=Join-Path $data 'disabled.dll.bak'
    $newPause=Join-Path $data 'disabled-model.dll.bak'
    $hasOldPause=(Read-Digest $oldPause) -ne 'absent'
    $hasNewPause=(Read-Digest $newPause) -ne 'absent'
    if (($hasOldPause -and $hasNewPause) -or ($legacy -and $hasNewPause)) {throw (Get-SetupText '暂停记录冲突，请核对备份。' "Conflicting pause records. Check your backups.")}
    $paused=if ($hasOldPause -or (!$hasNewPause -and $model -eq $oldPath)) {$oldPause} else {$newPause}
    $saved=Read-Digest $paused
    if ($resumeModel) {
        $expected=if ($hasOldPause) {$oldPath} else {$newPath}
        if (($newPresent -or $oldPresent) -and $model -ne $expected) {throw (Get-SetupText '检测到另一名称的插件，无法安全恢复。' "A plugin with a different name prevents safe restoration.")}
        $model=$expected
    }
    $tracked=(Read-Digest $receipt) -ne 'absent'
    if ($m -notin (@('absent',$modelHash)+$older)) {throw (Get-SetupText '未识别或更新的模型 DLL，拒绝覆盖或删除。' "Unknown or newer plugin preserved. No files replaced or removed.")}
    if ($pauseModel -or $resumeModel) {
        if ($pauseModel) {
            if ($m -eq 'absent' -or $saved -ne 'absent') {throw (Get-SetupText '没有可暂停的模型插件，或已有待恢复副本。' "No plugin to disable, or a paused copy already exists.")}
            [void][IO.Directory]::CreateDirectory($data)
            Set-VerifiedFile $paused 'absent' $model $m
            Set-VerifiedFile $model $m $null 'absent'
            Write-Host (Get-SetupText "已暂存模型插件 $paused 。使用安装脚本 restore 恢复。" "Plugin paused at $paused. Use the install script with restore to resume.")
        } else {
            if ($saved -notin (@($modelHash)+$older) -or $m -notin @('absent',$saved)) {throw (Get-SetupText '无法安全恢复暂存副本。' "Cannot restore the saved copy safely.")}
            [void][IO.Directory]::CreateDirectory($plugins)
            Set-VerifiedFile $model $m $paused $saved
            Set-VerifiedFile $paused $saved $null 'absent'
            Write-Host (Get-SetupText '已恢复暂停前的模型插件。' "Paused plugin restored.")
        }
        return
    }
    if ($saved -ne 'absent') {throw (Get-SetupText '检测到无插件对照副本。请先运行安装模型插件.cmd restore，再安装或卸载。' "Restore the paused plugin before installing or uninstalling.")}
    $restoreOld=$oldPresent
    if ($tracked) {
        $record=[IO.File]::ReadAllText($receipt) | ConvertFrom-Json
        if ($record.game -ne $game -or $record.installed -notin $known -or $record.previous -notin (@('absent',$modelHash)+$older) -or $record.addedLoader -isnot [bool]) {throw (Get-SetupText '安装记录无效或来自其他版本。' "Invalid installation record or incompatible version.")}
        $restoreOld=$true
        if ($record.PSObject.Properties['previousLegacyName']) {
            if ($record.previousLegacyName -isnot [bool]) {throw (Get-SetupText '安装记录中的原文件名无效。' "Invalid original file name in the installation record.")}
            $restoreOld=$record.previousLegacyName
        }
        $before=$record.previous
        $added=$record.addedLoader
        if ($m -notin @($before,$modelHash,$record.installed)) {throw (Get-SetupText '模型插件已被外部修改。' "The model plugin has been modified externally.")}
    } else {
        $before=$m
        $added=$l -eq 'absent'
    }
    $backup=Join-Path $data ($before+'.bak')
    if ($tracked -and $before -in $older -and (Read-Digest $backup) -ne $before) {
        # An earlier tool may have supplied only a missing loader, without
        # replacing the then-current DLL. Never reconstruct from changed bytes.
        if ($before -ne $record.installed -or $m -ne $before -or (Read-Digest $backup) -ne 'absent') {
            throw (Get-SetupText '旧版备份校验失败，保留现状。' "Backup verification failed. Current files preserved.")
        }
        if (!$preview -and $Action -eq 'install') {Set-VerifiedFile $backup 'absent' $model $before}
    }
    if ($Action -eq 'uninstall') {
        if (!$tracked) {Write-Host (Get-SetupText '没有本工具的安装记录，保留已有文件。临时停用已知版本可用 disable。' "No installation record found. Existing files preserved. Use disable to pause a known version.");return}
        $others=@(Get-ChildItem -LiteralPath $plugins -Filter '*.dll' -File -Force | Where-Object {$_.Name -ne [IO.Path]::GetFileName($model)})
        $remove=$added -and $l -eq $loaderHash -and !$others.Count
        Write-Host (Get-SetupText "还原模型 DLL 至 $before ，移除本工具新增且未共享的加载器 $remove" "Restore model DLL to $before. Remove the unshared loader added by this tool $remove")
        if ($preview) {return}
        Set-VerifiedFile $model $m $backup $before
        if ($before -ne 'absent') {
            $restorePath=if ($restoreOld) {$oldPath} else {$newPath}
            if ($model -ne $restorePath) {[IO.File]::Move($model,$restorePath)}
        }
        if ($remove) {Set-VerifiedFile $loader $loaderHash $null 'absent'}
        [IO.File]::Delete($receipt)
        if ($before -ne 'absent') {Write-Host (Get-SetupText '安装前已有模型插件，当前仍有插件。' "A previous model plugin was restored and remains active.")}
        return
    }
    if ($l -notin @('absent',$loaderHash)) {throw (Get-SetupText '未知 version.dll，保留现状。' "Unknown version.dll preserved.")}
    if ($tracked -and !$added -and $l -eq 'absent') {throw (Get-SetupText '原有加载器已被移除，需先核对安装环境。' "The original loader is missing. Check the installation first.")}
    if ($sourceTree) {
        $root=Split-Path (Split-Path $PSScriptRoot)
        $loaderSrc=Join-Path (Split-Path $root) 'HOI4-Perf-Accelerator-main\release\version.dll'
        $modelSrc=Join-Path $root 'local\Offline027F\F3\hoi4-v1\hio4_names.dll'
        if ($DevelopmentF5) {$modelSrc=Join-Path $root 'local\Offline027F\F5\hoi4-v1\hio4_names.dll'}
    } else {
        $loaderSrc=Join-Path $PSScriptRoot 'version.dll'
        $payload=if ($legacy) {'hio4_names.dll'} else {'hio4_model_plugin.dll'}
        $modelSrc=Join-Path $PSScriptRoot $payload
    }
    if (!$modelSrc -or (Read-Digest $modelSrc) -ne $modelHash -or ($l -eq 'absent' -and (Read-Digest $loaderSrc) -ne $loaderHash)) {throw (Get-SetupText '通用插件或加载器来源校验失败。' "Plugin or loader source verification failed.")}
    Write-Host (Get-SetupText "通用插件 $version，安装前 $before ，备份目录 $data" "HIO4 Model Plugin $version, previous $before, backup folder $data")
    if (!$migrate -and $m -eq $modelHash -and $l -eq $loaderHash -and (!$tracked -or $record.installed -eq $modelHash)) {Write-Host (Get-SetupText '已是目标版本，保留现有文件。' "Already up to date. Existing files preserved.");return}
    if ($preview) {return}
    [void][IO.Directory]::CreateDirectory($data)
    [void][IO.Directory]::CreateDirectory($plugins)
    $createdBackup=$false
    if (!$tracked) {
        if ($before -in $older) {
            $existing=Read-Digest $backup
            if ($existing -notin @('absent',$before)) {throw (Get-SetupText '已有备份异常。' "The existing backup is invalid.")}
            Set-VerifiedFile $backup $existing $model $before
            $createdBackup=$existing -eq 'absent'
        }
        $json=@{previousLegacyName=$restoreOld;game=$game;installed=$modelHash;previous=$before;addedLoader=$added} | ConvertTo-Json
        $draft=$receipt+'.'+[guid]::NewGuid()
        [IO.File]::WriteAllText($draft,$json)
        [IO.File]::Move($draft,$receipt)
    }
    try {
        Set-VerifiedFile $loader $l $loaderSrc $loaderHash
        if ($migrate) {
            if ((Read-Digest $oldPath) -ne $m) {throw (Get-SetupText '旧插件已变化，停止迁移。' "The old plugin changed. Migration stopped.")}
            [IO.File]::Move($oldPath,$newPath)
            $model=$newPath
        }
        Set-VerifiedFile $model $m $modelSrc $modelHash
    } catch {
        if ($migrate -and $model -eq $newPath -and (Read-Digest $newPath) -eq $m) {
            [IO.File]::Move($newPath,$oldPath)
            $model=$oldPath
        }
        if ($l -eq 'absent' -and (Read-Digest $loader) -eq $loaderHash) {Set-VerifiedFile $loader $loaderHash $null 'absent'}
        if (!$tracked -and (Read-Digest $model) -eq $before -and (Read-Digest $loader) -eq $l) {
            [IO.File]::Delete($receipt)
            # Only discard our own new copy after both live files are restored.
            if ($createdBackup -and (Read-Digest $backup) -eq $before) {
                Set-VerifiedFile $backup $before $null 'absent'
            }
        }
        throw
    }
    if ($tracked -and $record.installed -ne $modelHash) {
        $record.installed=$modelHash
        $draft=$receipt+'.'+[guid]::NewGuid()
        [IO.File]::WriteAllText($draft,($record | ConvertTo-Json))
        [IO.File]::Replace($draft,$receipt,[System.Management.Automation.Language.NullString]::Value)
    }
    Write-Host (Get-SetupText '已安装通用模型插件。所有启用的增强 Mod 共用此版本。' "HIO4 Model Plugin installed. All enabled enhanced mods share this copy.")
}
$mutex=New-Object Threading.Mutex($false,'Local\HIO4ModelPlugin027')
try {
    if (!$mutex.WaitOne(0)) {throw (Get-SetupText '另一个安装任务正在运行。' "Another installation task is running.")}
    try {Invoke-ModelSetup} finally {$mutex.ReleaseMutex()}
} catch {Write-Host $_.Exception.Message -ForegroundColor Red;exit 1}
finally {$mutex.Dispose()}
