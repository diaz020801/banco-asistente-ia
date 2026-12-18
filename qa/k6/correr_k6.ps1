# Corre los scripts de k6 (F-11) contra la pila de Docker (Caddy, solo TLS 1.3) y guarda la evidencia.
#
# Requisitos: docker compose -f infra/docker-compose.yml up -d --build; Ollama con llama3.1:8b,
# banco-verde y bge-m3 (OLLAMA_NUM_PARALLEL=4); k6 instalado (winget install GrafanaLabs.k6).
# Uso (PowerShell, desde la raíz del repositorio):
#   .\qa\k6\correr_k6.ps1               # RNF-01 (1, 5 y 10 usuarios) y RNF-04
#   .\qa\k6\correr_k6.ps1 -SoloRnf01
#   .\qa\k6\correr_k6.ps1 -SoloRnf04
param([string]$Base = "https://localhost:8443", [switch]$SoloRnf01, [switch]$SoloRnf04)

$ErrorActionPreference = "Continue"
$raiz = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$backend = Join-Path $raiz "backend"
$python = Join-Path $backend ".venv\Scripts\python.exe"
$k6 = (Get-Command k6 -ErrorAction SilentlyContinue).Source
if (-not $k6) { $k6 = "C:\Program Files\k6\k6.exe" }
# El JSON con el token va a la carpeta temporal del usuario, nunca al repositorio (misma ruta que
# SALIDA en preparar_k6.py).
$temporal = Join-Path $env:TEMP "banco_k6"
New-Item -ItemType Directory -Force $temporal | Out-Null
$datos = Join-Path $temporal "datos.json"
$fecha = Get-Date -Format "yyyy-MM-dd"
$evidencias = Join-Path $raiz "docs\evidencias"
$version = & $k6 version

function Preparar([string[]]$opciones = @()) {
    Push-Location $backend
    try { & $python ..\qa\k6\preparar_k6.py @opciones 2>&1 | ForEach-Object { "$_" } } finally { Pop-Location }
}

function Correr-K6([string]$script, [string]$nombre, [string[]]$extra) {
    $resumen = Join-Path $temporal "$nombre.json"
    & $k6 run --quiet -e "DATOS=$datos" -e "BASE=$Base" @extra --summary-export $resumen (Join-Path $PSScriptRoot $script) | Out-Host
    $codigo = $LASTEXITCODE
    return @{ codigo = $codigo; m = (Get-Content $resumen -Raw -Encoding utf8 | ConvertFrom-Json).metrics }
}

function Ms($metrica) { if ($metrica) { "{0:N0}" -f $metrica.'p(95)' } else { "-" } }
function Marca($condicion) { if ($condicion) { "✅" } else { "❌" } }

function Medir-Rnf01 {
    Write-Host "== RNF-01 con k6 (esperando la caché precalentada)" -ForegroundColor Cyan
    $lineas = @(
        "# RNF-01 con k6: mezcla de la sección 5 por Caddy (TLS 1.3)", "",
        "Fecha: $(Get-Date -Format 'yyyy-MM-dd HH:mm') · $version · backend en Docker · llama3.1:8b con OLLAMA_NUM_PARALLEL=4.", "",
        "Mezcla: 50 % críticas, 25 % informativas repetidas (caché), 25 % nuevas (modelo) · 40 mensajes por nivel.",
        "**ttft** = ``done.ttft_ms`` (servidor, hasta el primer fragmento: definición acordada). **total** = ``http_req_duration`` de k6 (cliente, con TLS 1.3). Meta: p95 de ttft ≤ 1500 ms.", "",
        "| Usuarios a la vez | Completas | TLS 1.3 | ttft p95 crítica | ttft p95 repetida | ttft p95 nueva | total p95 crítica / repetida / nueva | **ttft p95 todas** |",
        "|---|---|---|---|---|---|---|---|"
    )
    Preparar @("--esperar-cache") | Out-Host
    foreach ($usuarios in 1, 5, 10) {
        Preparar  # token nuevo por nivel (la sesión vence a los 5 min sin actividad)
        $r = Correr-K6 "rnf01_latencia.js" "rnf01_$usuarios" @("-e", "USUARIOS=$usuarios")
        $m = $r.m
        $p95 = $m.ttft_ms.'p(95)'
        $lineas += "| $usuarios | $("{0:P0}" -f $m.completas.value) | $("{0:P0}" -f $m.tls13.value) " +
            "| $(Ms $m.'ttft_ms{tipo:critica}') | $(Ms $m.'ttft_ms{tipo:repetida}') | $(Ms $m.'ttft_ms{tipo:nueva}') " +
            "| $(Ms $m.'http_req_duration{tipo:critica}') / $(Ms $m.'http_req_duration{tipo:repetida}') / $(Ms $m.'http_req_duration{tipo:nueva}') " +
            "| **$("{0:N0}" -f $p95) $(Marca ($p95 -le 1500))** |"
    }
    $lineas += @("", "**Cómo leerlo:** el ttft de esta tabla lo mide el servidor desde que la petición entra a la aplicación; no incluye la red, Caddy ni la espera antes de entrar. Por eso es menor que el del cliente. El límite de usuarios se declara con ``rnf01_mezcla_carga_*.md`` (Python, que lee el SSE por partes y mide el ttft del lado del cliente). Esta corrida confirma, por otro camino y con TLS 1.3, que con 1 y 5 usuarios se cumple.")
    $lineas | Out-File -Encoding utf8 (Join-Path $evidencias "rnf01_k6_$fecha.md")
    Write-Host "Guardado docs/evidencias/rnf01_k6_$fecha.md"
}

function Medir-Rnf04 {
    Write-Host "== RNF-04 con k6" -ForegroundColor Cyan
    $linea = Select-String -Path (Join-Path $backend ".env") -Pattern "^ADMIN_CLAVE_B64=(.+)$"
    if (-not $linea) { Write-Host "[PENDIENTE] RNF-04: ADMIN_CLAVE_B64 no está en backend/.env"; return }
    Preparar
    $r = Correr-K6 "rnf04_bluegreen.js" "rnf04" @("-e", "ADMIN_KEY=$($linea.Matches[0].Groups[1].Value)")
    $m = $r.m
    $interrumpidos = [int]$m.mensajes_interrumpidos.count
    $lineas = @(
        "# RNF-04 con k6: cambio Blue-Green por Caddy (TLS 1.3)", "",
        "Fecha: $(Get-Date -Format 'yyyy-MM-dd HH:mm') · $version · backend en Docker · azul = llama3.1:8b, verde = banco-verde.", "",
        "50 conversaciones envían su 1.er mensaje; a los 5 s, con los mensajes en curso, se activa el verde; luego envían el 2.º y se abren 10 conversaciones nuevas. Al final se vuelve al azul.", "",
        "| Criterio | Resultado | ¿Cumple? |",
        "|---|---|---|",
        "| Mensajes interrumpidos (sin ``done``) | **$interrumpidos** de 110 mensajes (50 × 2 + 10) | $(Marca ($interrumpidos -eq 0)) |",
        "| 2.º mensaje con el mismo color que el 1.º (drenado) | $("{0:P0}" -f $m.mismo_color_que_al_empezar.value) | $(Marca ($m.mismo_color_que_al_empezar.value -eq 1)) |",
        "| Conversaciones nuevas en el verde | $("{0:P0}" -f $m.nuevas_en_verde.value) | $(Marca ($m.nuevas_en_verde.value -eq 1)) |",
        "| Activación del verde (con prueba de humo) | $("{0:N0}" -f $m.activacion_verde_ms.max) ms | - |",
        "| Umbrales de k6 | exit $($r.codigo) | $(Marca ($r.codigo -eq 0)) |"
    )
    $lineas | Out-File -Encoding utf8 (Join-Path $evidencias "rnf04_k6_$fecha.md")
    Write-Host "Guardado docs/evidencias/rnf04_k6_$fecha.md"
}

try {
    if (-not $SoloRnf04) { Medir-Rnf01 }
    if (-not $SoloRnf01) { Medir-Rnf04 }
} finally {
    Remove-Item $datos -ErrorAction SilentlyContinue  # el token no queda en disco
}
