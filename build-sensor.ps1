$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
New-Item -ItemType Directory -Force build | Out-Null
$url = 'https://github.com/LibreHardwareMonitor/LibreHardwareMonitor/releases/download/v0.9.6/LibreHardwareMonitor.zip'
Invoke-WebRequest $url -UseBasicParsing -OutFile build/lhm.zip
if ((Get-FileHash build/lhm.zip).Hash -ne '086D9F1B5A99E643EDC2CFAAAC16051685B551E4C5AC0B32A57C58C0E529C001') {
    throw 'Archive integrity check failed'
}
Expand-Archive build/lhm.zip build/lhm -Force
Get-ChildItem build/lhm/*.dll | Where-Object Name -NotMatch '^(Aga|OxyPlot|Microsoft.Win32.TaskScheduler)' | Copy-Item -Destination cpu -Force
& ./cpu/build.cmd
if ($LASTEXITCODE) {throw 'Sensor helper compilation failed'}
