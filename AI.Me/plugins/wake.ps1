# Closed grammar on the same local Windows input as manual dictation.
$ErrorActionPreference='Stop'
[Console]::InputEncoding=[Text.UTF8Encoding]::new()
[Console]::OutputEncoding=[Text.UTF8Encoding]::new()
$c=[Console]::In.ReadToEnd() | ConvertFrom-Json
Add-Type -AssemblyName System.Speech
$r=[System.Speech.Recognition.SpeechRecognitionEngine]::new()
try {
    $b=[System.Speech.Recognition.GrammarBuilder]::new()
    $b.Culture=$r.RecognizerInfo.Culture
    $b.Append([string]$c.phrase)
    $g=[System.Speech.Recognition.Grammar]::new($b)
    $g.Name='wake'
    $r.LoadGrammar($g)
    if($c.check){'VALID';return}
    if($c.wav){
        $r.SetInputToWaveFile([string]$c.wav)
    } else {
        . (Join-Path $PSScriptRoot '../AimeePhotoTest/input_device.ps1')
        Set-AimeInput $r (Get-AimeSelected)
    }
    # The phrase alone is matched to almost anything similar. Replay a hit against ordinary
    # speech as well, and ignore it when the words fit something else better.
    $second=[System.Speech.Recognition.SpeechRecognitionEngine]::new($r.RecognizerInfo)
    $b2=[System.Speech.Recognition.GrammarBuilder]::new()
    $b2.Culture=$r.RecognizerInfo.Culture
    $b2.Append([string]$c.phrase)
    $g2=[System.Speech.Recognition.Grammar]::new($b2)
    $g2.Name='wake'
    $second.LoadGrammar($g2)
    $other=[System.Speech.Recognition.DictationGrammar]::new()
    $other.Name='other'
    $second.LoadGrammar($other)
    function Test-Wake($hit){
        $m=[IO.MemoryStream]::new()
        $hit.Audio.WriteToWaveStream($m)
        $m.Position=0
        $second.SetInputToWaveStream($m)
        $again=$second.Recognize([TimeSpan]::FromSeconds(3))
        $second.SetInputToNull()
        return !($again -and $again.Grammar.Name -eq 'other')
    }
    $r.EndSilenceTimeout=[TimeSpan]::FromMilliseconds(350)
    while($true){
        $a=$r.Recognize([TimeSpan]::FromSeconds(3))
        if($a -and $a.Grammar.Name -eq 'wake' -and $a.Confidence -ge .75 -and $a.Text -ieq $c.phrase -and (Test-Wake $a)){
            'WAKE'
            break
        }
        if($c.wav){'QUIET';break}
        if(!(Get-Process -Id $c.parent -ErrorAction SilentlyContinue)){break}
    }
} finally {if($second){$second.Dispose()};$r.Dispose()}
