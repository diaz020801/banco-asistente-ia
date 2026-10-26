# Plan B de la demo (CLAUDE.md, 23/10/2026): el celular entra al backend por internet, sin cable USB.
#
# Cloudflare Tunnel "rápido" (sin cuenta): cloudflared abre una conexión de salida desde la laptop y
# Cloudflare entrega una dirección https://<palabras>.trycloudflare.com que reenvía a Caddy
# (https://localhost:8443, TLS 1.3). La laptop sigue siendo el servidor: debe quedar encendida con
# la pila de infra\demo.ps1 corriendo.
#
# Uso (PowerShell, desde la raíz del repositorio, con la demo ya levantada):
#   .\infra\tunel.ps1          # abre el túnel y muestra la dirección
#   .\infra\tunel.ps1 -Apk     # además compila frontend\...\app-tunel.apk con esa dirección
#   .\infra\tunel.ps1 -Cerrar  # cierra el túnel (hacerlo al terminar: la dirección es pública)
# La dirección cambia cada vez que se abre el túnel, y el APK lleva la dirección adentro: después de
# abrirlo de nuevo hay que volver a compilar con -Apk.
param([switch]$Apk, [switch]$Cerrar)

$ErrorActionPreference = "Stop"
$raiz = Split-Path -Parent $PSScriptRoot
$carpeta = Join-Path $HOME ".banco-amazonico"
$cloudflared = Join-Path $carpeta "bin\cloudflared.exe"
$registro = Join-Path $carpeta "tunel.log"
$certificado = Join-Path $raiz "infra\caddy_root.crt"

$abierto = Get-Process cloudflared -ErrorAction SilentlyContinue
if ($Cerrar) {
    if ($abierto) { $abierto | Stop-Process -Force; Write-Host "[OK] Túnel cerrado" -ForegroundColor Green }
    else { Write-Host "No había un túnel abierto" }
    exit 0
}
if ($abierto) {
    Write-Host "[FALTA] Ya hay un túnel abierto: .\infra\tunel.ps1 -Cerrar y volver a correr" -ForegroundColor Yellow
    exit 1
}
if (-not (Test-Path $certificado)) {
    Write-Host "[FALTA] infra\caddy_root.crt: correr antes .\infra\demo.ps1" -ForegroundColor Yellow
    exit 1
}
if (-not (Test-Path $cloudflared)) {
    Write-Host "Descargando cloudflared (ejecutable oficial de Cloudflare, sin instalar)..."
    New-Item -ItemType Directory -Force (Split-Path $cloudflared) | Out-Null
    Invoke-WebRequest "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe" -OutFile $cloudflared
}

# Caddy solo atiende al nombre localhost: cloudflared le reenvía con ese Host y verifica su
# certificado con la CA local de Caddy (no se desactiva la verificación TLS).
$argumentos = @(
    "tunnel", "--no-autoupdate", "--url", "https://localhost:8443",
    "--http-host-header", "localhost", "--origin-server-name", "localhost",
    "--origin-ca-pool", "`"$certificado`"", "--logfile", "`"$registro`""
)
if (Test-Path $registro) { Remove-Item $registro }
Start-Process $cloudflared -ArgumentList $argumentos -WindowStyle Hidden | Out-Null

$url = $null
for ($i = 0; $i -lt 60 -and -not $url; $i++) {
    Start-Sleep -Seconds 1
    if (Test-Path $registro) {
        $url = (Select-String -Path $registro -Pattern "https://[a-z0-9-]+\.trycloudflare\.com" |
            Select-Object -First 1).Matches.Value
    }
}
if (-not $url) {
    Write-Host "[FALTA] cloudflared no entregó la dirección; revisar $registro" -ForegroundColor Yellow
    exit 1
}
for ($i = 0; $i -lt 30; $i++) {
    try { if ((Invoke-WebRequest "$url/health" -UseBasicParsing -TimeoutSec 5).StatusCode -eq 200) { break } }
    catch { Start-Sleep -Seconds 2 }
}
Write-Host "[OK] Túnel abierto: $url" -ForegroundColor Green

if ($Apk) {
    # Vite y Gradle escriben avisos en stderr: en PowerShell 5.1 no deben cortar el script.
    $ErrorActionPreference = "Continue"
    Push-Location (Join-Path $raiz "frontend")
    try { npm run apk -- "--api=$url" } finally { Pop-Location }
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[FALTA] No se pudo compilar el APK (ver arriba)" -ForegroundColor Yellow
        exit 1
    }
    Write-Host "`nPasar frontend\android\app\build\outputs\apk\release\app-tunel.apk al celular (WhatsApp, Drive o USB)."
}
Write-Host "Al terminar: .\infra\tunel.ps1 -Cerrar"
