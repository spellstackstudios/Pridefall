param([switch]$Boxes)
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null=[Windows.Media.Ocr.OcrEngine,Windows.Foundation,ContentType=WindowsRuntime]
$null=[Windows.Graphics.Imaging.SoftwareBitmap,Windows.Foundation,ContentType=WindowsRuntime]
$null=[Windows.Storage.Streams.DataWriter,Windows.Storage.Streams,ContentType=WindowsRuntime]
$r=[Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
if(!$r){throw 'No local OCR language'}
$method=[System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {$_.Name -eq 'AsTask' -and $_.IsGenericMethod -and $_.GetParameters().Count -eq 1 -and $_.GetGenericArguments().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'} |Select-Object -First 1
$wait=$method.MakeGenericMethod([Windows.Media.Ocr.OcrResult])
[Console]::OutputEncoding=[Text.UTF8Encoding]::new()
while($line=[Console]::ReadLine()){
 $w,$h,$encoded=$line.Split(' ',3)
 $writer=[Windows.Storage.Streams.DataWriter]::new()
 $writer.WriteBytes([Convert]::FromBase64String($encoded))
 $bmp=[Windows.Graphics.Imaging.SoftwareBitmap]::new([Windows.Graphics.Imaging.BitmapPixelFormat]::Gray8,[int]$w,[int]$h,[Windows.Graphics.Imaging.BitmapAlphaMode]::Ignore)
 [Windows.Graphics.Imaging.SoftwareBitmap].GetMethod("CopyFromBuffer").Invoke($bmp,@($writer.DetachBuffer()))
 try{
  $task=$wait.Invoke($null,@($r.RecognizeAsync($bmp)))
  if ($Boxes) {
    $items=@(foreach ($row in $task.GetAwaiter().GetResult().Lines) {
      foreach ($word in $row.Words) {
        $box=$word.BoundingRect
        @{text=$word.Text;x=$box.X;y=$box.Y;w=$box.Width;h=$box.Height}
      }
    })
    [Console]::WriteLine((ConvertTo-Json -InputObject $items -Compress))
  } else {
    [Console]::WriteLine(($task.GetAwaiter().GetResult().Text -replace '[\r\n]+',' '))
  }
 }finally{$bmp.Dispose();$writer.Dispose()}
}



