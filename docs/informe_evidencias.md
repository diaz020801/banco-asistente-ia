# Informe de evidencias: Banco Amazónico, asistente virtual con IA (backend)

Curso Calidad aplicada a los sistemas de información, UNAMAD. Mediciones del 23 de octubre de 2026
en la laptop de la demo (NVIDIA RTX 5060 Laptop de 8 GB, Windows 11), con el código de la rama
`develop`. Detalle por prueba: `docs/matriz_trazabilidad.md`. Para regenerar todo:
`.\qa\generar_evidencias.ps1 -ConOllama -ConDocker -ConK6`.

## Resumen

| RNF | Meta (diapositiva) | Resultado medido | ¿Cumple? | Evidencia |
|---|---|---|---|---|
| **RNF-01** Comportamiento temporal | Respuesta ≤ 1,5 s en el p95 | p95 del primer fragmento **279 ms** (1 usuario) y **669 ms** (5 usuarios a la vez) con la mezcla de la sección 5 | ✅ hasta 5 usuarios simultáneos | `rnf01_mezcla_carga_2026-10-23.md`, `rnf01_k6_2026-10-23.md` |
| **RNF-02** Confidencialidad | 0 % de datos personales al modelo en texto plano; TLS 1.3; AES-256 | **0 de 391** datos al modelo, a la base, a la respuesta y a los logs; **solo TLS 1.3** (1.2 rechazado); AES-256-GCM en reposo | ✅ | `rnf02_pii_2026-10-23.txt`, `rnf02_tls13_2026-10-23.txt` |
| **RNF-03** Autenticidad | 100 % de consultas con sesión verificada; expira a los 5 min | **17 de 17 rutas** de datos (100 %) responden 401 sin token, vencido, manipulado, inactivo 5 min o sin MFA | ✅ | `rnf03_pytest_2026-10-23.txt` |
| **RNF-04** Modificabilidad | Actualizar el modelo con 0 conversaciones interrumpidas | **0 interrumpidas**: 50 conversaciones en pytest y **0 de 110 mensajes** con Ollama real (Python y k6 por Caddy) | ✅ | `rnf04_pytest_2026-10-23.txt`, `rnf04_bluegreen_ollama_2026-10-23.md`, `rnf04_k6_2026-10-23.md` |
| **RNF-05** Corrección funcional | ≥ 98 % en intenciones críticas sobre el set de prueba | **95,0 %** con el sistema real sobre el set v2 (96,1 % solo con reglas); derivación 11,2 %. Primera medición (set v1, clasificador anterior): 93,0 % | ❌ **no cumple** (mejoró 2 puntos) | `rnf05_consultas_prueba_v2_llama31-8b_2026-10-23.md`, `rnf05_consultas_prueba_v2_2026-10-23.md`, `rnf05_consultas_prueba_llama31-8b_2026-10-23.md` |

## RNF-01: cómo se midió y qué significa

- **Definición acordada el 22/10/2026** (declararla en la exposición): el tiempo se mide hasta el
  **primer fragmento visible** (`ttft`); el total se reporta aparte. Las críticas responden completas
  por plantilla (60–320 ms); las informativas nuevas tardan más en terminar (p95 total ≈ 3 s).
- **Mezcla** (sección 5): 50 % críticas, 25 % informativas repetidas (caché), 25 % nuevas (modelo
  con RAG). Backend real (uvicorn) y Ollama en la GPU.

| Usuarios a la vez | p95 ttft | ¿≤ 1,5 s? |
|---|---|---|
| 1 | 279 ms | ✅ |
| 5 | 669 ms | ✅ |
| 10 | 1 869 ms | ❌ |

- **Límite declarado:** el banco emulado cumple RNF-01 **hasta 5 usuarios simultáneos** en esta
  laptop. Con 10, la GPU se satura (Ollama atiende 4 generaciones a la vez). Sin las mejoras
  (`NUM_PARALLEL=4`, caché semántica, RAG y plantillas), 50 mensajes simultáneos llegaban a ~61 s.
- **k6 (F-11)** por Caddy con TLS 1.3 y la misma mezcla: 100 % de respuestas completas y en TLS 1.3;
  p95 de ttft 344 ms (1 usuario) y 523 ms (5). Ese ttft lo mide el servidor desde que la petición
  entra a la aplicación (no cuenta la red ni la espera previa), por eso con 10 usuarios da 868 ms y
  no contradice el límite: **el límite se declara con la medición del cliente (Python): 5 usuarios**.

## RNF-02: los tres frentes

1. **Modelo:** 200 mensajes con 391 datos personales (DNI, CCI, tarjeta con Luhn, cuenta, correo y
   teléfono, con espacios, puntos, guiones y +51), enviados **sin** enmascarar en la app: **0
   filtrados**. Solo con expresiones regulares se filtraba el 16,4 %: Presidio con reconocedores
   peruanos es la diferencia. Control: sin enmascarar, el detector encuentra los 391.
2. **TLS 1.3:** Caddy solo acepta TLS 1.3 (`TLS_AES_128_GCM_SHA256`); TLS 1.2 se rechaza con la
   alerta *protocol version*, comprobado con Python y con `openssl s_client`. En la demo el celular
   llega por `adb reverse` a `https://localhost:8443`, así el TLS 1.3 es de punta a punta.
   **Probado en el celular real** (Redmi Note 12S, Android 14, 23/10/2026): sin la CA de Caddy,
   Chrome rechaza el certificado (`ERR_CERT_AUTHORITY_INVALID`); con la CA instalada responde
   `{"ok":true}` (`rnf02_tls13_celular_sin_ca_*.png` y `rnf02_tls13_celular_con_ca_*.png`).
3. **AES-256:** documento, secreto TOTP y clave del dispositivo cifrados con AES-256-GCM; de la
   tarjeta solo se guardan los últimos 4 dígitos y un HMAC. Los logs no contienen datos personales.

Alcance: los nombres de personas no se consideran dato personal en RNF-02 (decisión del 23/10/2026).

## RNF-03

Las rutas se descubren solas de la aplicación: una ruta nueva queda cubierta sin tocar la prueba.
Login con teclado aleatorio (posiciones, no dígitos), Argon2, bloqueo tras 3 intentos (30 min),
5 intentos por minuto por IP, MFA obligatorio (TOTP o huella con desafío firmado), JWT de 15 min e
inactividad de 5 min en Redis. Las operaciones que mueven dinero piden otra vez la huella o el TOTP.

## RNF-04

Azul = `llama3.1:8b`, verde = el mismo modelo con otro Modelfile (prompt y temperatura): comparten un
proceso de Ollama y caben en 5 GB de VRAM (dos modelos distintos no caben en 8 GB: medido). Las
conversaciones en curso terminan con el modelo con que empezaron; el cambio corre antes una prueba de
humo y se revierte con la misma llamada.

Cada mensaje de la prueba lleva una pregunta distinta, así que lo redacta el modelo (no la caché) y
de verdad está en curso durante el cambio. La activación del verde tarda **28 s (Python) a 58 s
(k6)** con 50 mensajes en cola, porque su prueba de humo espera en la misma cola de Ollama; las
conversaciones no se cortan mientras tanto. (La primera medición, 3,9 s, usaba una pregunta que
salía de la caché: era una prueba más fácil y se reemplazó.)

## RNF-05: no cumple (95,0 %), con dos mediciones independientes

Regla acordada: acierto = (correctas + derivadas) / críticas reales del set (560). Cada set de
prueba lo escribió un integrante que no ajusta el clasificador, se subió en un commit propio antes
de medir y se midió **una sola vez**.

| Medición | Set de prueba | Clasificador | Acierto (sistema real) | Solo reglas | Errores críticos | Derivación |
|---|---|---|---|---|---|---|
| 1 · 23/10/2026 | v1 (`a6a4606`) | versión 1 | 93,0 % ❌ | 95,5 % | 39 | 29,5 % |
| **2 · 23/10/2026 (final)** | **v2** (`77360fe` + `9a5b0f1`) | **versión 2** | **95,0 %** ❌ | 96,1 % | **28** | **11,2 %** |

### Qué pasó entre las dos mediciones

1. **La medición 1 encontró sobreajuste:** el clasificador daba 100 % con el set con que se ajustó
   y 93 % con frases escritas por otra persona.
2. El v1 pasó a ser de **estudio**: se analizaron todas sus fallas (no solo los errores, también
   las 179 críticas que se derivaban) y se mejoró el clasificador **por tipo de error**: partir el
   mensaje en frases y atender primero lo que se pide; ignorar negaciones y saludos iniciales;
   distinguir dinero recibido de enviar; separar preguntas informativas de pedidos; jerga y verbos
   con "le"; y que el modelo no pueda rebajar un mensaje sobre el dinero propio.
3. El **v2** se selló **sin leerlo** antes de cambiar una línea del clasificador (hash en el commit
   `77360fe`); solo se corrigió la fila V013, que repetía una frase del set de desarrollo (`9a5b0f1`,
   cambia una línea).
4. En el material de estudio la versión 2 daba 99,8 %; en el v2, **95,0 %**. La diferencia muestra
   otra vez que el número honesto es el del set que nadie del backend vio.

### En qué falla todavía (28 errores críticos del sistema real)

| Causa | Casos | Ejemplo (id) |
|---|---|---|
| Saldo preguntado como "¿me alcanza?" con otras palabras ("¿tengo pa la cuota?", "¿llego a fin de mes con lo que tengo?") o sobre la CTS propia | 12 | V054, V091, V076 |
| **Introducido por la versión 2:** "se me **cayó** / se **salió** la tarjeta" se lee como dinero recibido | 2 | V440, V461 |
| Fraude descrito sin las palabras previstas ("cargos de una app que no uso", "mi plástico") | 5 | V448, V466, V479 |
| Historial preguntado de forma indirecta ("¿mi jefe ya cumplió con pagarme?", "busca un abono") | 7 | V189, V201 |
| **Introducido por la versión 2:** palabras de un tema ajeno ("fútbol", "pasaje") o narración antes del pedido en transferencias con destino | 2 | V244, V248 |

- **El modelo vuelve a restar** (96,1 % solo con reglas contra 95,0 %): en 113 consultas que las
  reglas no decidieron, a veces etiqueta como informativa una crítica con confianza alta.
- **La derivación bajó de 29,5 % a 11,2 %**, todavía sobre la meta de 5 %.
- **Qué protege al cliente aunque se equivoque:** ninguna intención mal clasificada mueve dinero.
  Las transferencias y los bloqueos son acciones pendientes que el cliente ve y confirma con huella
  o TOTP; las consultas solo muestran sus propios datos.
- **Controles de honestidad:** el v2 ya está usado; no se ajustó el clasificador después de ver sus
  errores. Una medición 3 válida necesitaría un set nuevo, escrito por alguien que no vio estos
  resultados.
- El modelo solo, sin reglas, acertaba 96,7 % en desarrollo con errores de confianza 0,9–1,0; por
  eso el LLM no decide intenciones críticas.
- RAG: las informativas se responden solo con los documentos oficiales y citan la fuente; si nada
  es relevante, el asistente dice que no tiene esa información (umbral calibrado: 18 de 18 casos).

## Calidad del código (sección 13.3)

ruff sin errores · complejidad ciclomática promedio 2,06 y ninguna función > 10 (xenon) · bandit
sin hallazgos medios ni altos · pip-audit sin vulnerabilidades · **365 pruebas, cobertura 99,76 %**
(`calidad_2026-10-23.txt`). El mismo control corre en GitHub Actions (`.github/workflows/ci.yml`).

## Pendientes para la entrega

| Pendiente | Responsable |
|---|---|
| ~~Sets de prueba de RNF-05 y sus mediciones~~ hechas: 93,0 % (v1) y 95,0 % (v2, final); no cumple | - |
| ~~k6 (F-11)~~ hecho: `qa/k6/correr_k6.ps1` | - |
| APK que confíe en la CA de Caddy (`docs/guia_frontend.md`, sección 7) y prueba con `infra\demo.ps1` | Frontend |
| ~~Primera ejecución del CI en GitHub~~ hecho: verde el 23/10/2026 (repositorio privado `diaz020801/banco-asistente-ia`) | - |
