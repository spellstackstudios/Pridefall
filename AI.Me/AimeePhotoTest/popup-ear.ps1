param([ValidateSet("wake","dictate","confirm","test","continuous")] [string]$Mode)
$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [Text.UTF8Encoding]::new()
Add-Type -AssemblyName System.Speech
$r = [System.Speech.Recognition.SpeechRecognitionEngine]::new()
try {
    if ($Mode -eq "continuous") {
        . (Join-Path $PSScriptRoot 'input_device.ps1')
        $r.LoadGrammar([System.Speech.Recognition.DictationGrammar]::new())
        $id=Get-AimeSelected
        if($env:AIME_TEST_INPUT){$id=($env:AIME_TEST_INPUT | ConvertFrom-Json).id}
        Set-AimeInput $r $id
        $r.EndSilenceTimeout=[TimeSpan]::FromMilliseconds(650)
        Register-ObjectEvent $r SpeechDetected -SourceIdentifier heard | Out-Null
        Register-ObjectEvent $r SpeechRecognized -SourceIdentifier words | Out-Null
        Register-ObjectEvent $r SpeechRecognitionRejected -SourceIdentifier missed | Out-Null
        Register-ObjectEvent $r RecognizeCompleted -SourceIdentifier ended | Out-Null
        $r.RecognizeAsync([System.Speech.Recognition.RecognizeMode]::Multiple)
        [Console]::WriteLine('~ready')
        $owner=Get-Process -Id ([int]$env:AIME_PARENT)
        while (!$owner.HasExited) {
            $ev=Wait-Event -Timeout 1
            if(!$ev){continue}
            Remove-Event -EventIdentifier $ev.EventIdentifier
            switch ($ev.SourceIdentifier) {
                heard {[Console]::WriteLine('~speech')}
                words {[Console]::WriteLine('='+$ev.SourceEventArgs.Result.Text);[Console]::WriteLine('~ready')}
                missed {[Console]::WriteLine('~ready')}
                ended {return}
            }
        }
        return
    }
    if ($Mode -in "dictate","test") {
        $r.LoadGrammar([System.Speech.Recognition.DictationGrammar]::new())
    }
    if ($Mode -in "dictate","test") {
        $actions = [System.Speech.Recognition.Choices]::new([string[]]@("maximize maestro","restore maestro","minimize maestro","focus chat GPT","list windows"))
        $commands = [System.Speech.Recognition.GrammarBuilder]::new($actions)
        $commands.Culture = $r.RecognizerInfo.Culture
        $g = [System.Speech.Recognition.Grammar]::new($commands)
        $g.Priority = 1
        $r.LoadGrammar($g)
    }
    if ($Mode -ne "dictate") {
        $words = if ($Mode -eq "confirm") { @("send message","cancel") } else { @("hey maestro","hey maistro") }
        $choices = [System.Speech.Recognition.Choices]::new([string[]]$words)
        $builder = [System.Speech.Recognition.GrammarBuilder]::new($choices)
        $builder.Culture = $r.RecognizerInfo.Culture
        $r.LoadGrammar([System.Speech.Recognition.Grammar]::new($builder))
    }
    if ($Mode -eq "test") { $r.Grammars.Count; return }
    . (Join-Path $PSScriptRoot 'input_device.ps1')
    Set-AimeInput $r (Get-AimeSelected)
    $r.InitialSilenceTimeout = [TimeSpan]::FromSeconds(10)
    $r.EndSilenceTimeout = [TimeSpan]::FromSeconds(1)
    Register-ObjectEvent $r SpeechHypothesized -SourceIdentifier partial | Out-Null
    Register-ObjectEvent $r RecognizeCompleted -SourceIdentifier done | Out-Null
    do {
        [System.Media.SystemSounds]::Asterisk.Play()
        $r.RecognizeAsync([System.Speech.Recognition.RecognizeMode]::Single)
        [Console]::WriteLine("~Listening now")
        while ($true) {
            $e = Wait-Event
            Remove-Event -EventIdentifier $e.EventIdentifier
            $a = $e.SourceEventArgs
            if ($e.SourceIdentifier -eq "done") { break }
            if ($Mode -eq "dictate") { [Console]::WriteLine("~"+$a.Result.Text) }
        }
        if ($a.Error) { throw $a.Error }
        if ($a.Result -and ($Mode -eq "dictate" -or $a.Result.Confidence -ge 0.72)) {
            [Console]::WriteLine("="+$a.Result.Text)
            return
        }
    } while ($Mode -eq "wake")
} catch {
    if ($Mode -eq "continuous") {[Console]::WriteLine('!'+$_.Exception.Message)}
    else {throw}
} finally { $r.Dispose() }



