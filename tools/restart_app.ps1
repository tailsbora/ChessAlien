$root = Split-Path -Parent $PSScriptRoot
Get-CimInstance Win32_Process -Filter "Name='pythonw.exe'" | Where-Object {$_.CommandLine -like '*alienbot*'} | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
Start-Sleep 1
$env:ALIENBOT_TRACE = Join-Path $env:TEMP "alienbot_trace.tsv"
Remove-Item $env:ALIENBOT_TRACE -ErrorAction SilentlyContinue
Start-Process -FilePath (Join-Path $root ".venv\Scripts\pythonw.exe") -ArgumentList '-m','alienbot' -WorkingDirectory $root
