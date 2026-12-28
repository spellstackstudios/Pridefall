param([switch]$Test,[string]$Phrase='Hey Maestro')
$ErrorActionPreference="Stop"
Add-Type -AssemblyName System.Speech
$r=[System.Speech.Recognition.SpeechRecognitionEngine]::new()
try {
 $words=[System.Speech.Recognition.Choices]::new([string[]]@($Phrase,"amy stop"))
 $builder=[System.Speech.Recognition.GrammarBuilder]::new($words)
 $builder.Culture=$r.RecognizerInfo.Culture
 $r.LoadGrammar([System.Speech.Recognition.Grammar]::new($builder))
 if($Test){$r.Grammars.Count;return}
 . (Join-Path $PSScriptRoot '../AimeePhotoTest/input_device.ps1')
    Set-AimeInput $r (Get-AimeSelected)
 while($true){
  $a=$r.Recognize([TimeSpan]::FromSeconds(3))
  if($a -and $a.Confidence -ge .72){"INTERRUPT";break}
 }
} finally {$r.Dispose()}

