# Guía: mejorar el clasificador hasta el 98 % (RNF-05, tercera ronda)

Para el integrante que va a mejorar el clasificador de intenciones en su laptop. Comandos para
**PowerShell en Windows**. Si algo no funciona, el error exacto ayuda a resolverlo rápido.

## 0. Antes de empezar: la regla que hace válido el 98 %

El clasificador es el "alumno" y cada set de prueba es un "examen":

| Set | Estado | Para qué te sirve |
|---|---|---|
| `consultas_desarrollo.jsonl` (305) | Desarrollo | Estudiar |
| `consultas_prueba_v1.jsonl` (700) | Ya usado: midió 93,0 % | Estudiar |
| `consultas_prueba_v2.jsonl` (700) | Ya usado: midió 95,0 % | Estudiar |
| `consultas_prueba_v3.jsonl` | **Pendiente** | Medir una sola vez al final |

- **Tú puedes mirar y usar los tres primeros todo lo que quieras.**
- **Tú NO puedes escribir el v3**, porque vas a conocer las reglas del clasificador. El v3 lo
  escribe **otra persona** que no haya visto ni los resultados del v1/v2 ni este repositorio
  (`docs/informe_evidencias.md`, `docs/evidencias/rnf05_*`). No le pases los errores ni le
  sugieras frases.
- Mejora por **tipo de error**, no frase por frase. Si agregas la frase exacta que falló, el set de
  estudio sube pero el v3 no: eso es sobreajuste, y fue lo que pasó entre el 99,8 % de estudio y el
  95 % real de la segunda ronda.

## 1. Requisitos de tu laptop

- Windows 10 u 11, **16 GB de RAM** recomendados (con 8 GB funciona, más lento).
- Unos **15 GB libres** en disco (Docker + modelos de Ollama).
- **Virtualización activada** en la BIOS (Docker la necesita; casi siempre ya lo está).
- GPU NVIDIA: opcional. Sin GPU, Ollama usa la CPU y la medición con el modelo tarda más.

Instala las herramientas (PowerShell **como administrador**; reinicia la PC al terminar):

```powershell
winget install Git.Git
winget install Python.Python.3.12
winget install Docker.DockerDesktop
winget install Ollama.Ollama
```

Después del reinicio, abre **Docker Desktop** y espera a que diga *Engine running*.
Comprueba (en una PowerShell normal):

```powershell
git --version          # git version 2.x
py -3.12 --version     # Python 3.12.x
docker --version       # Docker version 2x
ollama --version       # ollama version 0.x
```

## 2. Acceso al repositorio y clonarlo

1. Necesitas una cuenta de GitHub. Pasa tu **usuario** al dueño del repositorio para que te
   invite como colaborador.
2. Acepta la invitación (llega al correo o en <https://github.com/notifications>).
3. Clona y crea tu rama de trabajo:

```powershell
cd $HOME\Documents
git clone https://github.com/diaz020801/banco-asistente-ia.git
cd banco-asistente-ia
git config user.name "Tu Nombre"
git config user.email "tu-correo@ejemplo.com"
git checkout develop
git checkout -b feature/BAI-023-clasificador-v3
```

La primera vez que hagas `git push`, Windows abre una ventana para iniciar sesión en GitHub.

## 3. Preparar el backend

Todo desde la carpeta del repositorio:

```powershell
# Base de datos (PostgreSQL + pgvector) y Redis
docker compose -f infra/docker-compose.yml up -d db redis

# Entorno de Python
cd backend
py -3.12 -m venv .venv
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned   # solo la primera vez, responde S
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt                    # tarda unos minutos (spaCy, Presidio)
```

Variables de entorno: copia el ejemplo y genera **tus propias** claves (no pidas el `.env` de
nadie y **nunca lo subas**; ya está en `.gitignore`):

```powershell
Copy-Item .env.example .env
foreach ($n in "CLAVE_CIFRADO_B64","CLAVE_HMAC_B64","JWT_SECRETO_B64","ADMIN_CLAVE_B64","ASESOR_CLAVE_B64") {
    $clave = python -c "import os,base64;print(base64.b64encode(os.urandom(32)).decode())"
    (Get-Content .env) -replace "^$n=.*", "$n=$clave" | Set-Content .env -Encoding utf8
}
```

Base de datos y datos de prueba:

```powershell
alembic upgrade head
python -m scripts.semilla
python -m scripts.cargar_rag
```

**Comprueba que todo funciona** (tarda ~3 min; debe terminar en `365 passed` o más):

```powershell
pytest -q
```

Modelos para medir con el sistema real (una sola vez, ~6 GB):

```powershell
ollama pull llama3.1:8b
ollama pull bge-m3
```

Cada vez que prendas la PC: abre Docker Desktop, y en la carpeta del repositorio
`docker compose -f infra/docker-compose.yml up -d db redis`; luego `cd backend` y
`.\.venv\Scripts\Activate.ps1`.

## 4. Ciclo de trabajo

Todo desde `backend/` con el entorno activo.

**a) Ver en qué falla** (solo reglas, instantáneo; muestra cada consulta fallida):

```powershell
python ..\qa\analizar_fallas.py ..\qa\dataset\consultas_desarrollo.jsonl ..\qa\dataset\consultas_prueba_v1.jsonl ..\qa\dataset\consultas_prueba_v2.jsonl > fallas.txt
notepad fallas.txt
```

Las últimas líneas resumen: críticas decididas bien, errores y "sin decidir" (se derivan).
`fallas.txt` es tuyo: no lo subas.

**b) Mejorar** `app/services/ia/clasificador.py`. Cómo está armado (versión 2):

- `normalizar`: minúsculas, sin tildes, faltas y abreviaturas (`ABREVIATURAS`, `VOCABULARIO`).
- `_clausulas`: parte el mensaje en frases, quita las negadas (`NEGADA`) y ordena primero las que
  piden algo (`PEDIDO`).
- `_resolver_clausula`: temas ajenos → pregunta informativa (`PREGUNTA_INFORMATIVA`) → dinero
  recibido o historial (`RECIBIDO_O_HISTORIAL`) → palabras de producto → reglas por intención
  (`REGLAS`) → desempates (`_desempatar`).
- `clasificar`: si las reglas no deciden, pregunta al modelo; el modelo **nunca** decide una
  intención crítica (regla de seguridad del proyecto: no la cambies).

Tipos de error que quedaron pendientes en la segunda ronda (detalle en
`docs/informe_evidencias.md`, sección RNF-05):

1. Saldo preguntado como suficiencia con otras palabras ("¿tengo pa la cuota?", "¿llego a fin
   de mes con lo que tengo?") o sobre la CTS propia ("el saldo de mi cuenta CTS").
2. "Se me **cayó** / se **salió** la tarjeta" se confunde con dinero recibido ("me cayó el sueldo").
3. Fraude descrito con otras palabras ("cargos de una app que no uso", "mi plástico").
4. Historial preguntado de forma indirecta ("¿mi jefe ya cumplió con pagarme?", "busca un abono").
5. Palabras de temas ajenos ("fútbol", "pasaje") que desvían una transferencia con destino.

**c) Agregar pruebas** en `tests/unit/test_clasificador.py` (ver `test_version_2_por_tipo_de_error`):
un caso **parecido** al tipo de error, no la frase exacta del set.

**d) Medir en el material de estudio** (no es evidencia; sirve para saber si vas bien):

```powershell
python ..\qa\analizar_fallas.py ..\qa\dataset\consultas_desarrollo.jsonl ..\qa\dataset\consultas_prueba_v1.jsonl ..\qa\dataset\consultas_prueba_v2.jsonl --solo-resumen
# Con el sistema real (Ollama abierto; tarda unos minutos):
python ..\qa\evaluar_intenciones.py ..\qa\dataset\consultas_prueba_v2.jsonl --llm ollama
```

No uses `--guardar` aquí: las evidencias oficiales las genera la medición final.

**e) Puerta de calidad** (lo mismo que revisa el CI en GitHub; todo debe salir sin errores):

```powershell
ruff check . ..\qa
ruff format . ..\qa
xenon --max-absolute B --max-modules A --max-average A app scripts   # complejidad ≤ 10
pytest -q                                                             # cobertura ≥ 80 %
```

Si `xenon` marca una función, pártela en funciones más pequeñas.

## 5. Entregar

```powershell
git add app/services/ia/clasificador.py tests/unit/test_clasificador.py
git commit -m "feat(ia): clasificador versión 3 por tipo de error [BAI-023]"
git push -u origin feature/BAI-023-clasificador-v3
```

Luego, en GitHub, abre un **Pull Request** de tu rama hacia `develop`. El CI debe quedar en verde.
Avisa al dueño del repositorio.

**Fecha límite sugerida: miércoles 28 de octubre**, para medir el jueves 29 y tener tiempo para el
informe antes del 3 de noviembre.

## 6. La medición final (no la haces tú)

1. La otra persona entrega el set v3 (700 consultas, mismas instrucciones que el v2).
2. Se valida el formato y se sube **sellado** en un commit propio, antes de integrar tu rama.
3. Con tu versión integrada, se mide el v3 **una sola vez** y se reporta el número que salga, junto
   con el 93,0 % y el 95,0 % anteriores.
