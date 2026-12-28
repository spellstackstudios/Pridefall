param([string]$Id)
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[Text.UTF8Encoding]::new()
. (Join-Path $PSScriptRoot 'input_device.ps1')
if(!$Id){ConvertTo-Json -InputObject @(Get-AimeInputs) -Compress;return}
Add-Type -AssemblyName System.Speech
$r=[System.Speech.Recognition.SpeechRecognitionEngine]::new()
try{
    $r.LoadGrammar([System.Speech.Recognition.DictationGrammar]::new())
    if($Id -eq 'default'){$Id=''}
    Set-AimeInput $r $Id
    $r.InitialSilenceTimeout=[TimeSpan]::FromSeconds(30)
    $r.RecognizeAsync([System.Speech.Recognition.RecognizeMode]::Multiple)
    1..200 | ForEach-Object {
        [Console]::WriteLine($r.AudioLevel)
        Start-Sleep -Milliseconds 80
    }
}finally{$r.Dispose()}
