# Túnel FIJO de Cloudflare: la app usa siempre https://banco.bpskdigital.com, sin volver a compilarla.
#
# El dominio y el túnel están en la cuenta de Cloudflare de un integrante. Ahí se configuró la ruta
# banco.bpskdigital.com → https://localhost:8443 (Caddy), con Host y SNI "localhost" y la CA de Caddy
# (infra\caddy_root.crt) para verificar el certificado. Cloudflare exige TLS 1.3 mínimo en el dominio.
#
# La clave del túnel NO va en el repositorio: se guarda una vez en ~\.banco-amazonico\tunel.token.
# Uso (PowerShell, desde la raíz del repositorio, con la demo levantada por infra\demo.ps1):
#   .\infra\tunel-fijo.ps1           # abre el túnel en segundo plano y comprueba la dirección
#   .\infra\tunel-fijo.ps1 -Cerrar   # lo cierra
param([switch]$Cerrar)

$ErrorActionPreference = "Stop"
$carpeta = Join-Path $HOME ".banco-amazonico"
$cloudflared = Join-Path $carpeta "bin\cloudflared.exe"
$clave = Join-Path $carpeta "tunel.token"
$registro = Join-Path $carpeta "tunel-fijo.log"
$url = "https://banco.bpskdigital.com"

$abierto = Get-Process cloudflared -ErrorAction SilentlyContinue
if ($Cerrar) {
    if ($abierto) { $abierto | Stop-Process -Force; Write-Host "[OK] Túnel cerrado" -ForegroundColor Green }
    else { Write-Host "No había un túnel abierto" }
    exit 0
}
if ($abierto) { Write-Host "[OK] El túnel ya está abierto: $url" -ForegroundColor Green; exit 0 }
if (-not (Test-Path $clave)) {
    Write-Host "[FALTA] Guardar la clave del túnel en $clave (la da el panel de Cloudflare)" -ForegroundColor Yellow
    exit 1
}
if (-not (Test-Path $cloudflared)) {
    Write-Host "Descargando cloudflared (ejecutable oficial de Cloudflare, sin instalar)..."
    New-Item -ItemType Directory -Force (Split-Path $cloudflared) | Out-Null
    Invoke-WebRequest "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe" -OutFile $cloudflared
}

# La clave va por variable de entorno, no en la línea de comandos (no queda a la vista).
$env:TUNNEL_TOKEN = (Get-Content $clave -Raw).Trim()
Start-Process $cloudflared -ArgumentList "tunnel", "--no-autoupdate", "--logfile", "`"$registro`"", "run" -WindowStyle Hidden | Out-Null
Remove-Item Env:\TUNNEL_TOKEN

for ($i = 0; $i -lt 30; $i++) {
    Start-Sleep -Seconds 2
    try {
        if ((Invoke-WebRequest "$url/health" -UseBasicParsing -TimeoutSec 5).StatusCode -eq 200) {
            Write-Host "[OK] Túnel abierto: $url" -ForegroundColor Green
            Write-Host "La laptop es el servidor: no apagarla ni suspenderla mientras se use la app."
            exit 0
        }
    } catch { }
}
Write-Host "[FALTA] $url no responde: ¿está la demo levantada? Revisar $registro" -ForegroundColor Yellow
exit 1
