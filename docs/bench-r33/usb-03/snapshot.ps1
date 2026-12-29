param([Parameter(Mandatory)][string]$Tag)
$ErrorActionPreference = 'Stop'
if ($Tag -notmatch '^[A-Za-z0-9_-]+$') { throw 'Use a short test label' }
$path = "$Tag.json"
if (Test-Path -LiteralPath $path) { throw 'File already exists' }
$usb = @(Get-PnpDevice -PresentOnly | Where-Object {
    $_.InstanceId -match '^USB\\VID_1A86' -or ($_.Class -eq 'USB' -and $_.Status -ne 'OK')
} | Select-Object Status, FriendlyName, @{Name='Problem';Expression={[int]$_.Problem}})
$data = [ordered]@{time=(Get-Date -Format o); tag=$Tag; ports=@([IO.Ports.SerialPort]::GetPortNames()); devices=$usb}
$data | ConvertTo-Json -Depth 4 | Out-File -Encoding utf8 -NoClobber -FilePath $path
Get-Content -LiteralPath $path -Encoding utf8
