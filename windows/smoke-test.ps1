param(
  [Parameter(Mandatory=$true)][string]$ExecutablePath,
  [Parameter(Mandatory=$true)][string]$StatePath
)
$ErrorActionPreference = 'Stop'
$ExecutablePath = (Resolve-Path $ExecutablePath).Path
$StatePath = [IO.Path]::GetFullPath($StatePath)
New-Item -ItemType Directory -Force -Path $StatePath | Out-Null
$port = Get-Random -Minimum 49152 -Maximum 64000
$base = "http://127.0.0.1:$port"
$env:STUDIO_BRIDGE_PORT = [string]$port
$env:STUDIO_BRIDGE_NO_BROWSER = '1'
$env:STUDIO_BRIDGE_STATE = $StatePath
$process = $null
try {
  $process = Start-Process -FilePath $ExecutablePath -PassThru -WindowStyle Hidden
  $page = $null
  for ($i = 0; $i -lt 60; $i++) {
    if ($process.HasExited) { throw "Studio Link exited during startup (exit=$($process.ExitCode))." }
    try {
      $page = Invoke-WebRequest -Uri "$base/" -UseBasicParsing -TimeoutSec 2
      break
    } catch { Start-Sleep -Milliseconds 500 }
  }
  if ($null -eq $page -or $page.StatusCode -ne 200) { throw 'Local UI did not start on loopback.' }
  if ($page.Content -notmatch "const KEY='([^']+)';") { throw 'Session key was not injected into the UI.' }
  $sessionKey = $Matches[1]
  $headers = @{ Origin = $base; 'X-Bridge-Key' = $sessionKey }
  foreach ($fontName in @('Vazirmatn-Regular.ttf','Vazirmatn-Bold.ttf')) {
    $font = Invoke-WebRequest -Uri "$base/fonts/$fontName" -UseBasicParsing -TimeoutSec 5
    if ($font.StatusCode -ne 200 -or $font.RawContentLength -lt 50000) { throw "Bundled font did not load: $fontName" }
  }
  $system = Invoke-RestMethod -Uri "$base/api/system" -Method Post -Headers $headers -ContentType 'application/json' -Body '{}' -TimeoutSec 5
  if ($system.app -ne '0.4.0') { throw "Unexpected app version: $($system.app)" }
  $state = Invoke-RestMethod -Uri "$base/api/state" -Method Post -Headers $headers -ContentType 'application/json' -Body '{}' -TimeoutSec 5
  if ($state.version -ne '0.4.0') { throw 'Local engine version did not match.' }
  $github = Invoke-RestMethod -Uri "$base/api/github/status" -Method Post -Headers $headers -ContentType 'application/json' -Body '{}' -TimeoutSec 5
  if (-not $github.dpapi_available) { throw 'Windows DPAPI was not reported available.' }
  if (-not (Test-Path (Join-Path $StatePath 'state.sqlite'))) { throw 'Local state database was not created.' }
  $null = Invoke-RestMethod -Uri "$base/api/exit" -Method Post -Headers $headers -ContentType 'application/json' -Body '{}' -TimeoutSec 5
  if (-not $process.WaitForExit(15000)) { throw 'The local server did not stop after the Settings exit request.' }
  Write-Output "Windows smoke passed: UI, local session protection, bundled font, state DB, GitHub status route, clean exit. Executable=$ExecutablePath"
} finally {
  if ($null -ne $process -and -not $process.HasExited) {
    Stop-Process -Id $process.Id -Force -ErrorAction SilentlyContinue
  }
}
