# Deja lista la demo del banco en la laptop: pila de Docker, Ollama, datos, RAG, CA de Caddy y celular.
#
# Uso (PowerShell, desde la raíz del repositorio, con Docker Desktop y Ollama abiertos):
#   .\infra\demo.ps1              # todo lo anterior
#   .\infra\demo.ps1 -Scrcpy      # además abre la pantalla del celular en la laptop
#   .\infra\demo.ps1 -SinBuild    # no reconstruye la imagen del backend (más rápido)
# Es idempotente: se puede correr otra vez si algo falló.
param([switch]$Scrcpy, [switch]$SinBuild)

$ErrorActionPreference = "Continue"
$raiz = Split-Path -Parent $PSScriptRoot
$backend = Join-Path $raiz "backend"
$python = Join-Path $backend ".venv\Scripts\python.exe"
$compose = Join-Path $raiz "infra\docker-compose.yml"
$certificado = Join-Path $raiz "infra\caddy_root.crt"
$problemas = [System.Collections.Generic.List[string]]::new()

function Paso([string]$texto) { Write-Host "`n== $texto" -ForegroundColor Cyan }
function Ok([string]$texto) { Write-Host "  [OK] $texto" -ForegroundColor Green }
function Falla([string]$texto) { Write-Host "  [FALTA] $texto" -ForegroundColor Yellow; $problemas.Add($texto) }
function Herramienta([string]$nombre) { (Get-Command $nombre -ErrorAction SilentlyContinue).Source }

# ---------------------------------------------------------------- 1. Ollama (GPU, fuera de Docker)
Paso "Ollama"
$paralelo = [Environment]::GetEnvironmentVariable("OLLAMA_NUM_PARALLEL", "User")
if ($paralelo -eq "4") { Ok "OLLAMA_NUM_PARALLEL=4" } else { Falla "setx OLLAMA_NUM_PARALLEL 4 y reiniciar Ollama (RNF-01)" }
try {
    $modelos = (Invoke-RestMethod http://localhost:11434/api/tags -TimeoutSec 5).models.name
    foreach ($m in "llama3.1:8b", "banco-verde:latest", "bge-m3:latest") {
        if ($modelos -contains $m) { Ok $m }
        elseif ($m -like "banco-verde*") { Falla "ollama create banco-verde -f infra\ollama\banco-verde.Modelfile" }
        else { Falla "ollama pull $($m -replace ':latest$', '')" }
    }
} catch { Falla "Ollama no responde en http://localhost:11434: abrir Ollama" }

# ---------------------------------------------------------------- 2. Docker: db, redis, backend, caddy
Paso "Docker (db, redis, backend, Caddy con TLS 1.3)"
$argumentos = @("compose", "-f", $compose, "up", "-d") + $(if ($SinBuild) { @() } else { @("--build") })
& docker @argumentos 2>&1 | ForEach-Object { "  $_" } | Select-Object -Last 4
for ($i = 0; $i -lt 90; $i++) {
    if ((docker inspect -f "{{.State.Health.Status}}" banco_backend 2>$null) -eq "healthy") { break }
    Start-Sleep 2
}
if ((docker inspect -f "{{.State.Health.Status}}" banco_backend 2>$null) -eq "healthy") { Ok "backend sano" }
else { Falla "el backend no quedó sano: docker logs banco_backend" }

# ---------------------------------------------------------------- 3. Datos de prueba y RAG
Paso "Datos de prueba y documentos del RAG"
Push-Location $backend
try {
    & $python -m scripts.semilla 2>&1 | ForEach-Object { "  $_" } | Select-Object -Last 1
    if ($LASTEXITCODE -eq 0) { Ok "semilla" } else { Falla "python -m scripts.semilla" }
    $env:LLM_PROVEEDOR = "ollama"  # los mismos embeddings (bge-m3) que usa el backend en Docker
    & $python -m scripts.cargar_rag 2>&1 | ForEach-Object { "  $_" } | Select-Object -Last 1
    if ($LASTEXITCODE -eq 0) { Ok "RAG cargado" } else { Falla "python -m scripts.cargar_rag (con Ollama abierto)" }
} finally {
    Remove-Item Env:\LLM_PROVEEDOR -ErrorAction SilentlyContinue
    Pop-Location
}

# ---------------------------------------------------------------- 4. CA de Caddy y prueba por HTTPS
Paso "Certificado raíz de Caddy (para el navegador y el APK)"
docker cp banco_caddy:/data/caddy/pki/authorities/local/root.crt $certificado 2>$null
if (Test-Path $certificado) {
    Ok "exportado a infra\caddy_root.crt (no se sube: está en .gitignore)"
    # curl.exe (Schannel) verifica el certificado con la CA exportada y fuerza TLS 1.3.
    # --ssl-no-revoke: una CA local no publica lista de revocación (el certificado sí se verifica).
    $salud = curl.exe -s --ssl-no-revoke --tlsv1.3 --tls-max 1.3 --cacert $certificado https://localhost:8443/health
    if ($salud -match "ok") { Ok "https://localhost:8443/health responde con TLS 1.3" }
    else { Falla "https://localhost:8443/health no responde: docker logs banco_caddy" }
} else { Falla "no se pudo copiar la CA desde banco_caddy" }

# ---------------------------------------------------------------- 5. Celular por USB
Paso "Celular (adb reverse: la app usa https://localhost:8443)"
if (-not (Herramienta "adb")) { Falla "instalar adb: winget install Google.PlatformTools" }
else {
    $dispositivos = adb devices | Select-Object -Skip 1 | Where-Object { $_ -match "\tdevice$" }
    if (-not $dispositivos) { Falla "conectar el celular por USB con la depuración USB activada y aceptar la huella RSA" }
    else {
        adb reverse tcp:8443 tcp:8443 | Out-Null
        if ((adb reverse --list) -match "tcp:8443") { Ok "adb reverse tcp:8443 tcp:8443" } else { Falla "adb reverse falló" }
        if ($Scrcpy) {
            if (Herramienta "scrcpy") { Start-Process scrcpy -ArgumentList "--stay-awake", "--window-title", "Banco Amazónico"; Ok "scrcpy abierto" }
            else { Falla "instalar scrcpy: winget install Genymobile.scrcpy" }
        }
    }
}

Write-Host ""
if ($problemas.Count -eq 0) { Write-Host "Demo lista." -ForegroundColor Green }
else { Write-Host "Falta resolver $($problemas.Count) cosa(s) (arriba, en amarillo)." -ForegroundColor Yellow }
