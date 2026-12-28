$ErrorActionPreference='Stop'
Add-Type -AssemblyName PresentationFramework
$f=New-Object Windows.Window
$f.Title="Pridefall fixture $PID"
$f.Width=420
$f.Height=430
$f.Left=[int]$args[0]
$f.Top=70
$f.Topmost=$true
$stack=New-Object Windows.Controls.StackPanel
$f.Content=$stack
$b=New-Object Windows.Controls.Button
$b.Content="New"
$b.Width=160
$b.Height=45
$b.Margin='5'
$b.Add_Click({$b.Content="Created"})
$null=$stack.Children.Add($b)
foreach($i in 0,1,2){
 if($i -eq 1){$e=New-Object Windows.Controls.PasswordBox}else{$e=New-Object Windows.Controls.TextBox}
 [Windows.Automation.AutomationProperties]::SetName($e,@('Notes','Protected','Existing')[$i])
 $e.Width=200
 $e.Height=32
 $e.Margin='5'
 if($i -eq 2){$e.Text='Keep this'}
 $null=$stack.Children.Add($e)
}
$check=New-Object Windows.Controls.CheckBox
$check.Content='Example'
$check.Margin='25,4,25,4'
$null=$stack.Children.Add($check)
$tabs=New-Object Windows.Controls.TabControl
foreach($label in 'Home','Preferences'){
 $tab=New-Object Windows.Controls.TabItem
 $tab.Header=$label
 if($label -eq 'Preferences'){
    $hidden=New-Object Windows.Controls.CheckBox
    $hidden.Content='Notifications'
    $hidden.Margin='20,10,20,10'
    $tab.Content=$hidden
 }
 $null=$tabs.Items.Add($tab)
}
$null=$stack.Children.Add($tabs)
$t=New-Object Windows.Threading.DispatcherTimer
$t.Interval=[TimeSpan]::FromSeconds(180)
$t.Add_Tick({$f.Close()})
$t.Start()
$null=$f.ShowDialog()

