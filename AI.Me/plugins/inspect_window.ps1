# Windows UI Automation bridge. Only JSON travels over stdin/stdout.
$ErrorActionPreference='Stop'
[Console]::InputEncoding=[Text.UTF8Encoding]::new()
[Console]::OutputEncoding=[Text.UTF8Encoding]::new()
Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes,WindowsBase,PresentationCore
$ae=[Windows.Automation.AutomationElement]
function Get-Box($node){
    $b=$node.Current.BoundingRectangle
    if ($b.IsEmpty){return ''}
    return (@($b.X,$b.Y,$b.Width,$b.Height) | ForEach-Object {[int]$_}) -join ','
}
function Get-Label($node){
    $s=($node.Current.Name -replace '[\x00-\x1f\u202a-\u202e\u2066-\u2069]',' ').Trim()
    return $s.Substring(0,[Math]::Min(100,$s.Length))
}
$null=$ae::RootElement
function Invoke-WindowRequest($line){
try {
    $req=$line | ConvertFrom-Json
    if($req.action -eq 'browser'){
        $answer=& "$PSScriptRoot\browser_tab.ps1" -req $req
        [Console]::WriteLine((@{result=[string]$answer}|ConvertTo-Json -Compress))
        return
    }
    $root=$ae::FromHandle([IntPtr]([long]$req.window.handle))
    if ($root.Current.ProcessId -ne $req.window.pid -or $root.Current.IsOffscreen){throw 'Window changed or minimized.'}
    if($req.action -eq 'focus'){
        if($root.Current.Name -cne $req.window.title){throw 'Window title changed.'}
        if($req.focusChild){
            # Some packaged app frames cannot receive keyboard focus themselves.
            # Focus a visible button inside the same root without invoking it.
            $buttons=[Windows.Automation.PropertyCondition]::new($ae::ControlTypeProperty,[Windows.Automation.ControlType]::Button)
            $target=$root.FindAll([Windows.Automation.TreeScope]::Descendants,$buttons) | Where-Object {
                $_.Current.IsKeyboardFocusable -and $_.Current.IsEnabled -and !$_.Current.IsOffscreen -and
                $_.Current.Name -notmatch '^(Close|Maximize|Minimize|Restore|Delete)$'
            } | Select-Object -First 1
            if(!$target){throw 'This window does not accept keyboard focus.'}
            if($root.Current.ProcessId -ne $req.window.pid -or $root.Current.Name -cne $req.window.title){throw 'Window changed.'}
            $target.SetFocus()
        }else{
            try {$root.SetFocus()} catch [System.Management.Automation.MethodInvocationException] {}
        }
        [Console]::WriteLine('{"result":"Focus requested."}')
        return
    }
    $rootId=$root.GetRuntimeId() -join '.'
    $rootName=$root.Current.Name
    $bounds=Get-Box $root
    $condition=[Windows.Automation.Condition]::TrueCondition
    $found=$root.FindAll([Windows.Automation.TreeScope]::Descendants,$condition)
    $items=[Collections.Generic.List[object]]::new()
    foreach ($e in $found){
        if($items.Count -ge 160){break}
        try {
            $kind=$e.Current.ControlType.ProgrammaticName.Split('.')[-1]
            if($kind -eq 'Document' -and !$req.task){continue}
            if($kind -notin 'Document','Button','Edit','MenuItem','Hyperlink','CheckBox','RadioButton','TabItem','ListItem','ComboBox','Text','TreeItem'){continue}
            if($e.Current.IsOffscreen -or $e.Current.IsPassword -or !$e.Current.IsEnabled){continue}
            $box=Get-Box $e
            if(!$box){continue}
            $name=Get-Label $e
            if(!$name -and $kind -notin 'Edit','Document'){continue}
            if($kind -eq 'Text'){
                $parent=[Windows.Automation.TreeWalker]::RawViewWalker.GetParent($e)
                if($parent -and ($parent.Current.IsPassword -or $parent.Current.ControlType.ProgrammaticName -in 'ControlType.Edit','ControlType.Button','ControlType.CheckBox','ControlType.TabItem')){continue}
            }
            $rid=$e.GetRuntimeId() -join '.'
            $op='guide'
            $state=''
            $pat=$null
            if($kind -eq 'Button' -and $e.TryGetCurrentPattern([Windows.Automation.InvokePattern]::Pattern,[ref]$pat)){
                $op='invoke'
            }elseif($kind -in 'Edit','Document' -and $e.TryGetCurrentPattern([Windows.Automation.ValuePattern]::Pattern,[ref]$pat)){
                if(!$pat.Current.IsReadOnly -and $pat.Current.Value -ceq ''){$op='fill'}
            }
            if($kind -eq 'TabItem' -and $e.TryGetCurrentPattern([Windows.Automation.SelectionItemPattern]::Pattern,[ref]$pat)){
                if(!$pat.Current.IsSelected){$op='select';$state='inactive'}elseif($req.task){$state='selected'}
            }
            if($kind -eq 'CheckBox' -and $e.TryGetCurrentPattern([Windows.Automation.TogglePattern]::Pattern,[ref]$pat)){
                $state=$pat.Current.ToggleState.ToString()
                if($state -in 'On','Off'){$op='toggle'}
            }
            if($req.task){
                if($kind -eq 'Button' -and $op -eq 'guide' -and $e.TryGetCurrentPattern([Windows.Automation.TogglePattern]::Pattern,[ref]$pat)){
                    switch($pat.Current.ToggleState.ToString()){
                        'Off' {$state='inactive';$op='select'}
                        'On' {$state='selected'}
                    }
                }
                if($kind -in 'Edit','Document' -and $req.action -eq 'read' -and $e.TryGetCurrentPattern([Windows.Automation.ValuePattern]::Pattern,[ref]$pat)){
                    $op='read'
                }
                if($kind -in 'RadioButton','ListItem','TreeItem' -and $e.TryGetCurrentPattern([Windows.Automation.SelectionItemPattern]::Pattern,[ref]$pat)){
                    if(!$pat.Current.IsSelected){$op='select';$state='inactive'}elseif($req.task){$state='selected'}
                }
                if($kind -in 'MenuItem','Hyperlink' -and $e.TryGetCurrentPattern([Windows.Automation.InvokePattern]::Pattern,[ref]$pat)){
                    $op='invoke'
                }
                if($kind -eq 'ComboBox' -and $e.TryGetCurrentPattern([Windows.Automation.ExpandCollapsePattern]::Pattern,[ref]$pat)){
                    $state=$pat.Current.ExpandCollapseState.ToString()
                    if($state -eq 'Collapsed'){$op='expand'}
                    if($state -eq 'Expanded'){$op='collapse'}
                }
            }
            if(!$rid -or $e.Current.Name.Length -gt 100){$op='guide'}
            $row=[ordered]@{kind=$kind;name=$name;box=$box;rid=$rid;op=$op;state=$state;id=$e.Current.AutomationId}
        }catch{continue}
        $items.Add($row)
        if($req.action -eq 'scan'){continue}
        $old=$req.target
        if($rid -cne $old.rid){continue}
        foreach($key in $row.Keys){
            if($key -eq 'op' -and $req.action -eq 'read' -and $kind -in 'Edit','Document'){continue}
            if($row[$key] -cne $old.$key){throw 'Control changed. Scan again.'}
        }
        if($req.bounds -cne $bounds -or $req.rootId -cne $rootId -or $req.rootName -cne $rootName){throw 'Window changed. Scan again.'}
        if($op -ne $req.action -or $op -eq 'guide'){throw 'Only a reviewed button or empty text field is supported.'}
        $rect=$e.Current.BoundingRectangle
        $pt=[Windows.Point]::new($rect.X+$rect.Width/2,$rect.Y+$rect.Height/2)
        $hit=$ae::FromPoint($pt)
        if($hit.Current.ControlType.ProgrammaticName -eq 'ControlType.Text'){
            $hit=[Windows.Automation.TreeWalker]::RawViewWalker.GetParent($hit)
        }
        # Explorer's Details view reports a cell as the hit. Require its exact
        # reviewed row as ancestor, never accept an adjacent or nested row.
        if($kind -eq 'ListItem' -and $op -eq 'select'){
            for($depth=0;$depth -lt 6 -and $hit;$depth++){
                if(($hit.GetRuntimeId() -join '.') -ceq $rid){break}
                $type=$hit.Current.ControlType.ProgrammaticName.Split('.')[-1]
                if($type -notin 'Edit','DataItem','Pane','Custom','Text','Image','Group'){break}
                $hit=[Windows.Automation.TreeWalker]::RawViewWalker.GetParent($hit)
            }
        }
        if(($hit.GetRuntimeId() -join '.') -cne $rid){
            # Some XAML tools hit-test to the enclosing island. Only accept an
            # actual ancestor pane of this exact toggle, never a sibling popup.
            $verifiedTool=$false
            if($kind -in 'Button','RadioButton' -and $op -eq 'select' -and
               $hit.Current.ProcessId -eq $e.Current.ProcessId -and
               $hit.Current.ControlType -eq [Windows.Automation.ControlType]::Pane){
                $paneId=$hit.GetRuntimeId() -join '.'
                $parent=$e
                for($depth=0;$parent -and $depth -lt 18;$depth++){
                    $parent=[Windows.Automation.TreeWalker]::RawViewWalker.GetParent($parent)
                    if(!$parent -or $parent.Current.ControlType -eq [Windows.Automation.ControlType]::Window){break}
                    if(($parent.GetRuntimeId() -join '.') -ceq $paneId){$verifiedTool=$true;break}
                }
            }
            if(!$verifiedTool){throw 'Target covered. Bring it into view and scan again.'}
        }
        if($e.Current.IsPassword -or !$e.Current.IsEnabled -or $e.Current.IsOffscreen -or (Get-Box $e) -cne $box -or (Get-Label $e) -cne $name){throw 'Target changed.'}
        if([DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds() -gt $req.until){throw 'Review expired.'}
        if([Windows.Input.Keyboard]::IsKeyDown([Windows.Input.Key]::Escape)){throw 'Cancelled.'}
        if($op -eq 'read'){
            $value=$pat.Current.Value
            if(!$value -or $value.Length -gt 4000){throw 'Select a nonempty field with at most 4000 characters.'}
            [Console]::WriteLine((@{result=$value}|ConvertTo-Json -Compress))
            return
        }elseif($op -in 'expand','collapse'){
            if($op -eq 'expand'){$pat.Expand()}else{$pat.Collapse()}
            $result='List change requested.'
        }elseif($op -eq 'select' -and $kind -eq 'Button'){
            if($pat.Current.ToggleState.ToString() -ne 'Off'){throw 'Tool selection changed.'}
            $pat.Toggle()
            $result='Tool selected.'
        }elseif($op -eq 'select'){
            if($pat.Current.IsSelected){throw 'Tab already selected.'}
            $pat.Select()
            $result='Selection requested. Check the application.'
        }elseif($op -eq 'toggle'){
            if($pat.Current.ToggleState.ToString() -cne $state){throw 'Checkbox changed.'}
            $pat.Toggle()
            $result='Checkbox state after request: '+$pat.Current.ToggleState.ToString()
        }elseif($op -eq 'invoke'){
            $pat.Invoke()
            $result='Button invoked. Check the application for the result.'
        }else{
            if($pat.Current.IsReadOnly -or $pat.Current.Value -cne '' -or !$req.text -or $req.text.Length -gt 500 -or $req.text -match '[\x00-\x1f]'){throw 'Requires an empty, writable, single-line target.'}
            if($req.submitSearch){
                if($kind -ne 'Edit' -or $name -notmatch '^search\b' -or $name -match 'address|url|location'){throw 'Not a search field.'}
                Add-Type -AssemblyName System.Windows.Forms
                $e.SetFocus()
                Start-Sleep -Milliseconds 120
                if(!$e.Current.HasKeyboardFocus -or ($ae::FocusedElement.GetRuntimeId() -join '.') -cne $rid){throw 'Search field lost focus.'}
            }
            $pat.SetValue($req.text)
            if($pat.Current.Value -cne $req.text){throw 'Text could not be verified. Check the field before retrying.'}
            $result='Text inserted and verified. No Enter sent.'
            if($req.submitSearch){
                if(!$e.Current.HasKeyboardFocus -or ([Windows.Automation.AutomationElement]::FocusedElement.GetRuntimeId() -join '.') -cne $rid -or [Windows.Forms.Control]::ModifierKeys -ne [Windows.Forms.Keys]::None){throw 'Search filled but focus changed. Enter was not sent.'}
                [Windows.Forms.SendKeys]::SendWait('{ENTER}')
                $result='Submitted search in the selected window.'
            }
        }
        [Console]::WriteLine((@{result=$result}|ConvertTo-Json -Compress))
        return
    }
    if($req.action -ne 'scan'){throw 'Target disappeared. Scan again.'}
    [Console]::WriteLine((@{items=$items.ToArray();rootName=$rootName;rootId=$rootId;bounds=$bounds}|ConvertTo-Json -Depth 5 -Compress))
}catch{
    [Console]::WriteLine((@{error=$_.Exception.Message}|ConvertTo-Json -Compress))
}
}
while ($null -ne ($line=[Console]::ReadLine())) {
    Invoke-WindowRequest $line
    [Console]::Out.Flush()
    $line=$null
    $Error.Clear()
}
