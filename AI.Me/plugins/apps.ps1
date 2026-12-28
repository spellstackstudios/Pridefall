# List registered apps. No invocation, link arguments, network query or command parsing.
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[Text.UTF8Encoding]::new()
$apps=(New-Object -ComObject Shell.Application).NameSpace('shell:AppsFolder')
$rows=foreach($app in $apps.Items()){
    try {
        $name=[string]$app.Name
        $id=[string]$app.Path
        if($id -match '^[a-z0-9.-]+_[a-z0-9]{13}![a-z0-9._-]+$'){
            [pscustomobject]@{name=$name;package=$id}
            continue
        }
        $target=[string]$app.ExtendedProperty('System.Link.TargetParsingPath')
        $arguments=[string]$app.ExtendedProperty('System.Link.Arguments')
        if($target -match '^[a-z]:\\.+\.exe$' -and (!$arguments -or $arguments -eq '--source-shortcut-location=start-menu')){
            [pscustomobject]@{name=$name;path=$target}
        }
    }catch{continue}
}
[Console]::WriteLine((ConvertTo-Json -InputObject @($rows) -Compress))
