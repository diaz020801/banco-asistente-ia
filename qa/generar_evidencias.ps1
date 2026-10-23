# Regenera TODAS las evidencias de los 5 RNF con el código actual (sección 13.5).
#
# Uso (PowerShell, desde la raíz del repositorio; Docker con db y redis arriba):
#   .\qa\generar_evidencias.ps1                         # pytest de RNF, RNF-05 y puerta de calidad
#   .\qa\generar_evidencias.ps1 -ConOllama              # + latencia, Blue-Green y RAG con Ollama real
#   .\qa\generar_evidencias.ps1 -ConOllama -ConDocker   # + TLS 1.3 (requiere la pila con Caddy)
#   .\qa\generar_evidencias.ps1 -ConOllama -ConDocker -ConK6   # + k6 de RNF-01 y RNF-04 por Caddy
#
# Los archivos van a docs/evidencias/ con la fecha del día (se sobrescriben si se corre dos veces).
param([switch]$ConOllama, [switch]$ConDocker, [switch]$ConK6)

# "Continue": los programas escriben avisos en stderr (Alembic); se revisa $LASTEXITCODE.
$ErrorActionPreference = "Continue"
$raiz = Split-Path -Parent $PSScriptRoot
$evidencias = Join-Path $raiz "docs\evidencias"
$fecha = Get-Date -Format "yyyy-MM-dd"
$backend = Join-Path $raiz "backend"
$python = Join-Path $backend ".venv\Scripts\python.exe"
$herramientas = Join-Path $backend ".venv\Scripts"
$resumen = [System.Collections.Generic.List[string]]::new()

function Guardar-Pytest([string]$archivo, [string]$cabecera, [string[]]$pruebas) {
    Push-Location $backend
    try {
        $salida = & "$herramientas\pytest.exe" @pruebas -v -s --no-cov -p no:cacheprovider 2>&1 | Out-String
        $estado = if ($LASTEXITCODE -eq 0) { "OK" } else { "FALLA" }
    } finally { Pop-Location }
    $texto = $cabecera + "`nFecha: $(Get-Date -Format 'yyyy-MM-dd HH:mm') · rama: $(git branch --show-current)`n" + ("-" * 100) + "`n" + $salida
    $texto | Out-File -Encoding utf8 (Join-Path $evidencias $archivo)
    $resumen.Add("[$estado] $archivo")
}

function Correr([string]$nombre, [scriptblock]$bloque) {
    Write-Host "== $nombre" -ForegroundColor Cyan
    Push-Location $backend
    try { & $bloque; $resumen.Add("[OK] $nombre") }
    catch { $resumen.Add("[FALLA] ${nombre}: $_") }
    finally { Pop-Location }
}

# ---------------------------------------------------------------- pruebas automáticas (sin GPU)
Write-Host "== Pruebas de RNF con pytest" -ForegroundColor Cyan
Guardar-Pytest "rnf02_pii_$fecha.txt" @"
EVIDENCIA RNF-02 - Confidencialidad: 0 % de datos personales al modelo, a la base, a la respuesta y a los logs
Metodo: 200 mensajes con 391 datos personales (DNI, CCI, tarjeta con Luhn, cuenta, correo, telefono) en
varios formatos, enviados por la API SIN enmascarar en la app (solo la capa del servidor: regex + Presidio).
Los 200 llegan al modelo (se verifica). Un solo dato original filtrado = la prueba falla. Control: sin
enmascarar, el detector encuentra los 391. Logs: CCI en la query, datos en el chat y login fallido.
Comparacion medida el 23/10/2026: solo con regex se filtraba el 16,4 % (64 de 391); con Presidio, 0 %.
"@ @("tests/rnf/test_rnf02_pii.py", "tests/rnf/test_rnf02_logs.py")

Guardar-Pytest "rnf03_pytest_$fecha.txt" @"
EVIDENCIA RNF-03 - Autenticidad: 100 % de las rutas de datos con sesion verificada (MFA); 5 min de inactividad
Las rutas se descubren solas (app.routes). Casos por ruta: sin token, token vencido, token manipulado
(payload alterado, otra clave, alg=none, firma borrada, basura), 5 min de inactividad, sin MFA completado.
Todas deben responder 401 + WWW-Authenticate: Bearer. Control: con sesion valida ninguna responde 401.
"@ @("tests/rnf/test_rnf03_auth.py")

Guardar-Pytest "rnf04_pytest_$fecha.txt" @"
EVIDENCIA RNF-04 - Modificabilidad: cambiar el modelo con 0 conversaciones interrumpidas (CI, LLMFalso)
50 conversaciones con el azul; el verde se activa MIENTRAS envian su segundo mensaje. Criterio: todas
terminan con 'done', siguen con el azul (drenado) y las nuevas usan el verde. Version con Ollama real:
rnf04_bluegreen_ollama_*.md.
"@ @("tests/rnf/test_rnf04_bluegreen.py")

Correr "RNF-05: set de desarrollo" {
    & $python ..\qa\evaluar_intenciones.py ..\qa\dataset\consultas_desarrollo.jsonl --guardar | Out-Null
    $prueba = Join-Path $raiz "qa\dataset\consultas_prueba.jsonl"
    if (Test-Path $prueba) {
        & $python ..\qa\evaluar_intenciones.py $prueba --guardar | Out-Null
        if ($ConOllama) { & $python ..\qa\evaluar_intenciones.py $prueba --llm ollama --guardar | Out-Null }
    } else {
        $resumen.Add("[PENDIENTE] RNF-05: falta qa/dataset/consultas_prueba.jsonl (700 consultas del equipo)")
    }
}

Correr "Puerta de calidad (sección 13.3)" {
    $lineas = @("PUERTA DE CALIDAD - $(Get-Date -Format 'yyyy-MM-dd HH:mm')", ("-" * 80))
    & "$herramientas\ruff.exe" check . ..\qa | Out-Null; $lineas += "ruff check: exit $LASTEXITCODE"
    & "$herramientas\ruff.exe" format --check . ..\qa | Out-Null; $lineas += "ruff format: exit $LASTEXITCODE"
    & "$herramientas\xenon.exe" --max-absolute B --max-modules A --max-average A app scripts; $lineas += "xenon (complejidad <= 10): exit $LASTEXITCODE"
    $lineas += (& "$herramientas\radon.exe" cc app scripts -a -s | Select-Object -Last 1)
    & "$herramientas\bandit.exe" -r app scripts --severity-level medium -q | Out-Null; $lineas += "bandit (medio/alto): exit $LASTEXITCODE"
    $lineas += (& "$herramientas\pip-audit.exe" -r requirements.txt --progress-spinner off 2>&1 | ForEach-Object { "pip-audit: $_" } | Select-Object -First 1)
    $cobertura = & "$herramientas\pytest.exe" -q -p no:cacheprovider 2>&1 | Select-String -Pattern "TOTAL|passed|failed|Required"
    $lineas += $cobertura | ForEach-Object { $_.Line }
    $lineas | Out-File -Encoding utf8 (Join-Path $evidencias "calidad_$fecha.txt")
}

# ---------------------------------------------------------------- con Ollama real (laptop con GPU)
if ($ConOllama) {
    Correr "RAG: calibración del umbral" { & $python ..\qa\calibrar_rag.py --guardar | Out-Null }
    Correr "RNF-01: mezcla con usuarios simultáneos" { & $python ..\qa\medir_rnf01_mezcla.py --guardar | Out-Null }
    Correr "RNF-04: Blue-Green con Ollama real" { & $python ..\qa\medir_rnf04_bluegreen.py --guardar | Out-Null }
}

# ---------------------------------------------------------------- con la pila de Docker (Caddy)
if ($ConDocker) {
    Correr "RNF-02: TLS 1.3" { & $python ..\qa\probar_tls.py --guardar | Out-Null }
}

# ---------------------------------------------------------------- k6 por Caddy (pila + Ollama)
if ($ConK6) {
    Correr "k6: RNF-01 y RNF-04" { & (Join-Path $raiz "qa\k6\correr_k6.ps1") | Out-Null }
}

Write-Host "`n== Resumen" -ForegroundColor Cyan
$resumen | ForEach-Object { Write-Host $_ }
