# Windows media sessions: what is playing, where it is, and play, pause or jump. JSON lines on stdin/stdout.
$ErrorActionPreference='Stop'
[Console]::InputEncoding=[Text.UTF8Encoding]::new($false)
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null=[Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager,Windows.Media.Control,ContentType=WindowsRuntime]
$asTask=[System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {$_.Name -eq 'AsTask' -and $_.IsGenericMethod -and $_.GetParameters().Count -eq 1 -and $_.GetGenericArguments().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'} | Select-Object -First 1
function Wait-Result($operation,[type]$type){
    $task=$asTask.MakeGenericMethod($type).Invoke($null,@($operation))
    if(!$task.Wait(2500)){throw 'The player did not answer.'}
    $task.Result
}
$manager=Wait-Result ([Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager]::RequestAsync()) ([Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager])
function Read-Session($s){
    $title='';$artist=''
    try{
        $about=Wait-Result ($s.TryGetMediaPropertiesAsync()) ([Windows.Media.Control.GlobalSystemMediaTransportControlsSessionMediaProperties])
        $title=[string]$about.Title;$artist=[string]$about.Artist
    }catch{}
    $line=$s.GetTimelineProperties();$info=$s.GetPlaybackInfo()
    $age=([DateTimeOffset]::Now-$line.LastUpdatedTime).TotalSeconds
    if($age -lt 0 -or $age -gt 86400){$age=0}
    $rate=1.0
    if($null -ne $info.PlaybackRate){$rate=[double]$info.PlaybackRate}
    @{app=[string]$s.SourceAppUserModelId;title=$title;artist=$artist;status=[string]$info.PlaybackStatus;rate=$rate
      position=$line.Position.TotalSeconds;end=$line.EndTime.TotalSeconds;age=$age;seekable=[bool]$info.Controls.IsPlaybackPositionEnabled}
}
[Console]::WriteLine('{"ready":true}')
while($null -ne ($line=[Console]::ReadLine())){
    try{
        $req=$line | ConvertFrom-Json
        $sessions=@($manager.GetSessions())
        if($req.action -eq 'list'){
            $now=$manager.GetCurrentSession()
            $rows=@(foreach($s in $sessions){try{$row=Read-Session $s;$row.current=($null -ne $now -and $now.SourceAppUserModelId -eq $s.SourceAppUserModelId);$row}catch{}})
            [Console]::WriteLine((ConvertTo-Json -InputObject @{sessions=$rows} -Compress -Depth 4))
        }else{
            # The same player and the same title as when it was chosen, never merely the same position in the list.
            $hit=@(foreach($s in $sessions){if($s.SourceAppUserModelId -eq $req.app -and (Read-Session $s).title -eq $req.title){$s}})
            if($hit.Count -ne 1){throw 'What is playing has changed.'}
            $operation=switch($req.action){
                'play'{$hit[0].TryPlayAsync()}
                'pause'{$hit[0].TryPauseAsync()}
                'seek'{$hit[0].TryChangePlaybackPositionAsync([long]([double]$req.to*10000000))}
                default{throw 'Unknown action.'}
            }
            [Console]::WriteLine((@{ok=[bool](Wait-Result $operation ([bool]))}|ConvertTo-Json -Compress))
        }
    }catch{
        $why=$_.Exception;while($why.InnerException){$why=$why.InnerException}
        [Console]::WriteLine((@{error=[string]$why.Message}|ConvertTo-Json -Compress))
    }
}
