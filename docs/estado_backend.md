# Estado del backend y cómo retomarlo

Documento de traspaso al 24/10/2026. Resume lo que se hizo, las decisiones tomadas y cómo seguir,
para retomar el trabajo en una sesión nueva o con otra persona. El detalle está en los documentos
enlazados; este es el mapa.

## 1. Resumen

- **Backend terminado (~98 %).** Falta solo lo que aparezca al conectar el frontend real y el
  cierre de la entrega (sección 7).
- **Repositorio:** <https://github.com/diaz020801/banco-asistente-ia> (privado). Rama de trabajo
  `develop`; `main` sigue en el primer commit hasta el cierre (tag `v1.0.0`).
- **Calidad:** 379 pruebas, cobertura 99,70 %, complejidad ≤ 10, ruff, bandit y pip-audit sin
  hallazgos; CI de GitHub Actions en verde.

| RNF | Meta | Resultado | ¿Cumple? |
|---|---|---|---|
| RNF-01 Comportamiento temporal | p95 ≤ 1,5 s | 279 ms (1 usuario), 669 ms (5 a la vez); con 10 usuarios 1 869 ms | ✅ hasta 5 usuarios |
| RNF-02 Confidencialidad | 0 % de datos personales al modelo; TLS 1.3; AES-256 | 0 de 391 datos filtrados; solo TLS 1.3 (probado también en un celular real); AES-256-GCM | ✅ |
| RNF-03 Autenticidad | 100 % de rutas con sesión verificada | 17 de 17 rutas | ✅ |
| RNF-04 Modificabilidad | 0 conversaciones interrumpidas al cambiar de modelo | 0 de 110 mensajes (Python y k6) | ✅ |
| RNF-05 Corrección funcional | ≥ 98 % en intenciones críticas | **95,4 %** (93,0 → 95,0 → 95,4 en tres mediciones independientes) | ❌ |

## 2. Dónde está cada cosa

| Documento | Para qué |
|---|---|
| `CLAUDE.md` | Reglas del proyecto y decisiones (leer primero) |
| `docs/informe_evidencias.md` | **Lo que se entrega:** meta → resultado → ¿cumple? → evidencia de cada RNF |
| `docs/matriz_trazabilidad.md` | RNF → componente → caso de prueba → evidencia |
| `docs/evidencias/` | Archivos de cada medición, con fecha |
| `docs/guia_frontend.md` | Contrato de la API para la app (login, huella, chat SSE, errores, certificado del APK) |
| `docs/guia_mejora_rnf05.md` | Cómo preparar otra laptop y mejorar el clasificador |
| `backend/README.md` | Puesta en marcha del backend y detalle técnico por capa |
| `qa/dataset/README.md` | Reglas de los sets de consultas de RNF-05 |
| `infra/demo.ps1` | Deja lista la demo: Docker, Ollama, datos, RAG, certificado y celular |
| `qa/generar_evidencias.ps1` | Regenera todas las evidencias (`-ConOllama -ConDocker -ConK6`) |

## 3. Cómo levantar todo (PowerShell, desde la raíz del repositorio)

```powershell
# Desarrollo: base y Redis en Docker, backend con uvicorn
docker compose -f infra/docker-compose.yml up -d db redis
cd backend; .\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --no-access-log          # http://127.0.0.1:8000/docs

# Demo completa (Docker + Caddy con TLS 1.3 + Ollama + celular por USB)
.\infra\demo.ps1 -Scrcpy                                 # https://localhost:8443/api/v1
```

- Ollama con `llama3.1:8b`, `banco-verde` y `bge-m3`; `OLLAMA_NUM_PARALLEL=4` (variable de usuario).
- **No borrar el volumen `caddy_datos`** (`docker compose down -v`): ahí vive la CA de Caddy en la
  que confían el celular y el APK.
- El celular de prueba (Redmi Note 12S) tiene instalada la CA de Caddy como credencial de usuario;
  quitarla al terminar el proyecto (Ajustes → Cifrado y credenciales → Credenciales de confianza).

## 4. Decisiones importantes (también en `CLAUDE.md`)

- La IA no toca el dinero: consultas y operaciones las hace el backend; transferir y bloquear son
  acciones pendientes que el cliente confirma con huella o TOTP.
- El LLM no decide intenciones críticas (saldo, movimientos, transferencia, bloqueo): solo las
  reglas. Si las reglas no deciden y el mensaje habla del dinero propio, se deriva al asesor.
- RNF-01 se mide hasta el primer fragmento visible (ttft); el límite declarado es 5 usuarios.
- TLS 1.3 de punta a punta por `adb reverse tcp:8443 tcp:8443` y Caddy; Cloudflare Tunnel es el plan B.
- Asesor y administrador con clave compartida en cabecera (`X-Asesor-Key`, `X-Admin-Key`).

## 5. Historia de RNF-05 (lo más importante para retomarlo)

| Medición | Set (escrito por otro integrante) | Clasificador | Sistema real | Solo reglas | Derivación |
|---|---|---|---|---|---|
| 1 · 23/10 | v1 (`a6a4606`) | versión 1 | 93,0 % | 95,5 % | 29,5 % |
| 2 · 23/10 | v2 (`77360fe`, `9a5b0f1`) | versión 2 (`05cd75d`) | 95,0 % | 96,1 % | 11,2 % |
| 3 · 24/10 | v3 (`45b6b25`) | versión 3 (`cfe7f09`) | **95,4 %** | 96,6 % | 11,4 % |

Lecciones:

1. **Sobreajuste:** sobre el material de estudio el clasificador da 99–100 %; sobre frases nuevas,
   95 %. Por eso cada medición necesita un set que nadie del backend haya visto.
2. **Las reglas llegaron a su techo** (~95–97 %): cada ronda gana poco en frases nuevas.
3. **El modelo resta ~1 punto** en las tres mediciones (etiqueta como informativa una crítica).
4. Una variante "muy prudente" llegaba a ~97,9 % en un control pero derivaba al asesor el 24 % de
   las consultas: se descartó.
5. Los sets v2 y v3 se redactaron con apoyo parcial de otra IA (declarado en el informe).

Errores que quedan (detalle en el informe): saldo preguntado como "¿me da / me queda para…?",
historial con "¿cuándo / a qué hora…?" (la regla de preguntas informativas lo confunde), fraude
sin las palabras previstas, transferencias muy cortas o con jerga.

## 6. Cómo retomar RNF-05 para llegar al 98 %

**Las reglas del juego (no saltarlas, o el número no vale):**

1. Los sets v1, v2 y v3 **ya están usados**: sirven para estudiar, no para medir.
2. Hace falta un **set v4** escrito por alguien que **no haya visto** resultados, errores, el
   clasificador ni este repositorio. Guía para escribirlo: <https://claude.ai/artifact/CZ4pGfwDqjeazwGDPCtm8k>
   (ids `X001`–`X700`, archivo `RNF05_consultas_prueba_v4.csv`).
3. El clasificador nuevo se **integra antes** de recibir el v4. El v4 se valida sin leerlo
   (`qa/validar_dataset.py`), se **sella** en un commit propio y se mide **una sola vez**:
   `python ..\qa\evaluar_intenciones.py ..\qa\dataset\consultas_prueba_v4.jsonl --llm ollama --guardar`.
4. Para estimar sin engañarse, guardar una parte de los sets de estudio como **control** y no mirar
   sus fallas (en la ronda 3 se usó la mitad par del v2).
5. Antes de medir, actualizar `PROHIBIDO` en `qa/analizar_fallas.py` y `SETS_USADOS` en
   `qa/validar_dataset.py` para que el set vigente quede protegido.

**Enfoques con más chances (las reglas ya no alcanzan):**

- **Pedir aclaración:** cuando el clasificador duda, el asistente pregunta "¿quieres ver tu saldo o
  tus movimientos?" en vez de adivinar o derivar. Necesita un evento nuevo en el chat y su pantalla
  en el frontend.
- **Clasificador entrenado** con las ~2 300 consultas etiquetadas (desarrollo + v1 + v2 + v3), por
  ejemplo con embeddings `bge-m3` y un modelo lineal; las reglas siguen decidiendo lo inequívoco.
- Revisar la regla de preguntas informativas: "¿cuándo / a qué hora / por qué…?" sobre el dinero
  propio es historial o saldo, no una pregunta general.

**Fechas:** para la nota solo cuenta lo medido antes del 3/11/2026, y no conviene cambiar el
clasificador en los dos días previos a la demo.

## 7. Pendientes

| Pendiente | Responsable |
|---|---|
| Frontend (React + Vite + TS + Tailwind + Capacitor) en `frontend/`, según `docs/guia_frontend.md` | Frontend (o una sesión nueva de Claude) |
| APK con la CA de Caddy (`infra\caddy_root.crt`, sección 7 de la guía del frontend) y prueba en el celular con `infra\demo.ps1` | Frontend |
| Ajustes del backend que aparezcan al integrar | Backend |
| RNF-05 hasta 98 % (opcional, sección 6) | Backend + quien escriba el v4 |
| Cierre: `qa\generar_evidencias.ps1 -ConOllama -ConDocker -ConK6`, `develop` → `main`, tag `v1.0.0` | Backend, 1–2 días antes del 3/11 |

## 8. Para una sesión nueva con Claude

Empezar con: *"Lee CLAUDE.md y docs/estado_backend.md"*, y luego lo que toque. Para el frontend,
agregar *docs/guia_frontend.md* y las pantallas de `docs/stitch_asistente_virtual_bancario_ia/`;
para RNF-05, *docs/guia_mejora_rnf05.md* y la sección 6 de este documento. La conversación
original del backend se puede reabrir con `claude --resume`.
