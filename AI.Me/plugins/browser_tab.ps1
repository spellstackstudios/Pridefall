# Fixed browser shortcuts only. Never interpolate text into keystrokes.
param($req)
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[Text.UTF8Encoding]::new()
Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes,WindowsBase,System.Windows.Forms
if(!('ActiveTab' -as [type])){
    Add-Type 'using System; using System.Runtime.InteropServices; public class ActiveTab { [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow(); }'
}
if(!$req){$req=[Console]::ReadLine() | ConvertFrom-Json}
$ae=[Windows.Automation.AutomationElement]
$walker=[Windows.Automation.TreeWalker]::ControlViewWalker
$handle=[IntPtr]([long]$req.window.handle)
function Check-Window {
    if([ActiveTab]::GetForegroundWindow() -ne $handle -or $root.Current.ProcessId -ne $req.window.pid){throw 'Browser lost focus. Select the intended browser and retry.'}
    if([Windows.Forms.Control]::ModifierKeys -ne [Windows.Forms.Keys]::None){throw 'Release modifier keys and retry.'}
}
function Browser-Control($el) {
    for($i=0;$el -and $i -lt 32;$i++){
        if($el.Current.ControlType -eq [Windows.Automation.ControlType]::Document){return $false}
        if($el.Current.NativeWindowHandle -eq $handle.ToInt64()){return $true}
        $el=$walker.GetParent($el)
    }
    return $false
}
function Address {
    # A tab can still be restoring its renderer. Retry focus only, never submission.
    for($attempt=0;$attempt -lt 2;$attempt++){
        Check-Window
        if($attempt -eq 0){
            $edits=[Windows.Automation.PropertyCondition]::new($ae::ControlTypeProperty,[Windows.Automation.ControlType]::Edit)
            $bars=@($root.FindAll([Windows.Automation.TreeScope]::Descendants,$edits) | Where-Object {
                $_.Current.Name -match 'address|search or enter|search or type|location' -and (Browser-Control $_)
            })
            Check-Window
            if($bars.Count -eq 1){$bars[0].SetFocus()}else{continue}
        }else{[Windows.Forms.SendKeys]::SendWait('^l')}
        for($poll=0;$poll -lt 5;$poll++){
            Start-Sleep -Milliseconds 110
            Check-Window
            $box=$ae::FocusedElement
            if($box.Current.ControlType -eq [Windows.Automation.ControlType]::Edit -and
               $box.Current.Name -match 'address|search or enter|search or type|location' -and
               (Browser-Control $box)){return $box}
        }
    }
    throw 'Address bar unavailable. Select the browser tab and retry.'
}
function Same-Site($value){
    if($value -notmatch '^https?://'){$value='https://'+$value}
    $uri=$value -as [uri]
    return ($uri -and $uri.IsAbsoluteUri -and $uri.Scheme -eq 'https' -and
            $uri.Host -in @($req.host,($req.host -replace '^www\.','')))
}
try {
    $root=$ae::FromHandle($handle)
    if($root.Current.ProcessId -ne $req.window.pid){throw 'Browser window changed.'}
    if([ActiveTab]::GetForegroundWindow() -ne $handle){
        $condition=[Windows.Automation.PropertyCondition]::new($ae::ControlTypeProperty,[Windows.Automation.ControlType]::TabItem)
        $matchesForSite=@($root.FindAll([Windows.Automation.TreeScope]::Descendants,$condition) | Where-Object {
            $_.Current.Name -match ('\b'+[regex]::Escape($req.site)+'\b') -and (Browser-Control $_)
        })
        if($matchesForSite.Count -ne 1){throw 'Select the intended browser tab and repeat your request.'}
        $matchesForSite[0].GetCurrentPattern([Windows.Automation.SelectionItemPattern]::Pattern).Select()
        $matchesForSite[0].SetFocus()
        Start-Sleep -Milliseconds 220
    }
    $box=Address
    $pattern=[Windows.Automation.ValuePattern]::Pattern
    $value=$box.GetCurrentPattern($pattern)
    if(!(Same-Site $value.Current.Value)){
        Check-Window
        # Selecting the tab moves focus. Synthetic Escape also trips Skydive's stop key.
        $condition=[Windows.Automation.PropertyCondition]::new($ae::ControlTypeProperty,[Windows.Automation.ControlType]::TabItem)
        $tabs=@($root.FindAll([Windows.Automation.TreeScope]::Descendants,$condition) | Where-Object {
            $_.Current.Name -match ('\b'+[regex]::Escape($req.site)+'\b') -and (Browser-Control $_)
        })
        if(!$tabs.Count){'MISSING';return}
        if($tabs.Count -ne 1){throw 'Multiple matching tabs. Select one, then repeat your request.'}
        Check-Window
        $tabs[0].GetCurrentPattern([Windows.Automation.SelectionItemPattern]::Pattern).Select()
        Start-Sleep -Milliseconds 260
        $box=Address
        $value=$box.GetCurrentPattern($pattern)
        if(!(Same-Site $value.Current.Value)){throw 'The selected tab is on a different site. Search cancelled.'}
    }
    Check-Window
    if($req.url){
        if(!$box.Current.HasKeyboardFocus -or !(Same-Site $req.url)){throw 'Search destination changed.'}
        $value.SetValue([string]$req.url)
        Start-Sleep -Milliseconds 80
        Check-Window
        if(!$box.Current.HasKeyboardFocus -or $value.Current.Value -cne $req.url){throw 'Address changed. Search cancelled.'}
        [Windows.Forms.SendKeys]::SendWait('{ENTER}')
        # Let the tab settle, then inspect the live document without typing again.
        $document=[Windows.Automation.PropertyCondition]::new($ae::ControlTypeProperty,[Windows.Automation.ControlType]::Document)
        $query=[uri]::UnescapeDataString(([uri]$req.url).Query.Split('=')[-1].Replace('+',' '))
        for($n=0;$n -lt 23;$n++){
            Start-Sleep -Milliseconds 220
            if([ActiveTab]::GetForegroundWindow() -ne $handle){break}
            $root=$ae::FromHandle($handle)
            if($root.Current.ProcessId -ne $req.window.pid){throw 'Browser changed during search.'}
            $doc=$root.FindFirst([Windows.Automation.TreeScope]::Descendants,$document)
            if(!$doc -or $doc.Current.IsOffscreen){continue}
            $vp=$null
            if(!$doc.TryGetCurrentPattern($pattern,[ref]$vp)){continue}
            $actual=$vp.Current.Value
            if(!(Same-Site $actual)){continue}
            $uri=[uri]$actual
            if($req.site -eq 'wikipedia' -and $uri.AbsolutePath.StartsWith('/wiki/')){
                $article=[uri]::UnescapeDataString($uri.AbsolutePath.Substring(6)).Replace('_',' ')
                if($article -eq $query -and $doc.Current.Name.StartsWith($article,[StringComparison]::OrdinalIgnoreCase)){
                    'ARTICLE';return
                }
            }
            if($uri.AbsolutePath -ne ([uri]$req.url).AbsolutePath){continue}
            $arg=([uri]$req.url).Query.TrimStart('?').Split('&')[-1].Split('=')[0]
            $found=$uri.Query.TrimStart('?').Split('&') | Where-Object {
                $_.StartsWith($arg+'=') -and [uri]::UnescapeDataString($_.Substring($arg.Length+1).Replace('+',' ')) -eq $query
            }
            if(!$found){continue}
            if($req.site -eq 'github' -and $doc.Current.Name -match 'search results.*GitHub'){
                'VERIFIED';return
            }
            if($doc.Current.Name -and $doc.Current.Name.IndexOf($query,[StringComparison]::OrdinalIgnoreCase) -ge 0){
                'VERIFIED';return
            }
        }
        'UNVERIFIED';return
    }else{
        $document=[Windows.Automation.PropertyCondition]::new($ae::ControlTypeProperty,[Windows.Automation.ControlType]::Document)
        $doc=$root.FindFirst([Windows.Automation.TreeScope]::Descendants,$document)
        Check-Window
        if($doc -and !$doc.Current.IsOffscreen){$doc.SetFocus()}
    }
    'OK'
}catch{throw}
