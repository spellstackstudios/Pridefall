function Get-AimeInputs {
    $catalog=New-Object -ComObject SAPI.SpInprocRecognizer
    foreach($item in $catalog.GetAudioInputs()){
        [pscustomobject]@{name=$item.GetDescription();id=$item.Id}
    }
}
function Set-AimeInput($engine,$id){
    if(!$id){$engine.SetInputToDefaultAudioDevice();return}
    $catalog=New-Object -ComObject SAPI.SpInprocRecognizer
    $token=$catalog.GetAudioInputs() | Where-Object {$_.Id -eq $id} | Select-Object -First 1
    if(!$token){throw 'Selected microphone disconnected. Right-click AI.Me and choose Microphone.'}
    # Windows PowerShell System.Speech exposes only the default endpoint publicly.
    $flags=[Reflection.BindingFlags]'Instance,NonPublic,Public'
    $sapi=$engine.GetType().GetField('_sapiRecognizer',$flags).GetValue($engine)
    $core=$engine.GetType().GetField('_recognizerBase',$flags).GetValue($engine)
    if(!$sapi -or !$core){throw 'Windows speech adapter unsupported. Choose Windows default.'}
    $audio=$token.CreateInstance()
    $sapi.GetType().GetMethod('SetInput',$flags).Invoke($sapi,[object[]]@($audio,$true))
    $core.GetType().GetField('_haveInputSource',$flags).SetValue($core,$true)
}
function Get-AimeSelected {
    $file=Join-Path $PSScriptRoot 'microphone.json'
    if(Test-Path $file){return (Get-Content $file -Raw -Encoding UTF8|ConvertFrom-Json).id}
}


