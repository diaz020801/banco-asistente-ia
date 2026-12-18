# Guion: cómo demostrar los 5 RNF en la exposición

Cada RNF se demuestra en tres niveles, de lo más visible a lo más riguroso:

1. **Verlo en la app:** en el celular (con scrcpy en el proyector) o en el navegador.
2. **Correr en vivo la prueba automática que produce el número.** Tiempos medidos el 31/10/2026 en
   la laptop de la demo.
3. **Mostrar la evidencia guardada con fecha** en `docs/evidencias/`.

Mapa completo de cada RNF, del código a la prueba y a la evidencia: `docs/matriz_trazabilidad.md`.
Resumen con meta, resultado y si cumple: `docs/informe_evidencias.md`.

## Antes de empezar (10 minutos antes)

```powershell
# Docker Desktop y Ollama abiertos
.\infra\demo.ps1 -SinBuild -Scrcpy        # todo arriba + celular en la pantalla
cd backend; .\.venv\Scripts\Activate.ps1   # terminal lista para las pruebas en vivo
```

- **En la app**, entrar con una cuenta del equipo que ya tenga el TOTP enrolado, por ejemplo la de
  Jorge.
- **En el editor**, abrir `docs/informe_evidencias.md` y `docs/matriz_trazabilidad.md`.
- **Atajo:** la prueba más corta y completa es `pytest tests/rnf -v` (30 s). Muestra por nombre
  los 17 escenarios de RNF-02, RNF-03 y RNF-04 en verde.

## Resumen para la diapositiva

| RNF | Meta | Resultado | ¿Cumple? | Prueba en vivo | Tiempo |
|---|---|---|---|---|---|
| RNF-01 Comportamiento temporal | p95 ≤ 1,5 s | 279 ms (1 usuario), 669 ms (5 usuarios) | ✅ hasta 5 usuarios | `python ..\qa\medir_rnf01_mezcla.py` | 1 min 40 s |
| RNF-02 Confidencialidad | 0 % de datos personales al modelo; TLS 1.3; AES-256 | 0 de 391 datos; solo TLS 1.3; AES-256-GCM | ✅ | `pytest tests/rnf/test_rnf02_pii.py tests/rnf/test_rnf02_logs.py -v` y `python ..\qa\probar_tls.py` | 30 s + 5 s |
| RNF-03 Autenticidad | 100 % con sesión verificada; cierre a los 5 min | 17 de 17 rutas | ✅ | `pytest tests/rnf/test_rnf03_auth.py -v` | 20 s |
| RNF-04 Modificabilidad | 0 conversaciones interrumpidas al cambiar el modelo | 0 de 110 mensajes | ✅ | `python ..\qa\medir_rnf04_bluegreen.py` | 1 min 30 s |
| RNF-05 Corrección funcional | ≥ 98 % en intenciones críticas | 95,7 % (26/10; antes 93,0 → 95,0 → 95,4) | ❌ | `python ..\qa\evaluar_intenciones.py ..\qa\dataset\consultas_prueba_v3.jsonl` | 9 s (solo reglas) |

## RNF-01: comportamiento temporal (respuesta ≤ 1,5 s en el p95)

**Qué decir primero:** el equipo definió el 22/10 que el tiempo se mide **hasta el primer fragmento
visible** (`ttft`), porque las respuestas largas se escriben mientras se generan. El tiempo total se
reporta aparte. Está en `docs/especificacion_rnf.md`.

**En la app (chat):** cada respuesta muestra un chip con el tiempo **real** que midió el backend.

1. "¿Cuánto tengo?" → chip `plantilla · primer fragmento ~70 ms`. Las operaciones críticas no pasan
   por la IA: salen de una plantilla con datos de PostgreSQL.
2. Una pregunta informativa nueva, por ejemplo "¿Qué tasa paga el plazo fijo a 180 días?" → chip
   `llm`: la redacta el modelo y el texto aparece mientras se escribe (streaming).
3. **La misma pregunta otra vez** → chip `cache` con unos 150–200 ms: la caché semántica (Redis)
   la reconoce y ya no pasa por el modelo. Si sale `cache` desde la primera vez, es porque esa
   pregunta ya estaba precalentada: probar con otro número de días.

**Prueba en vivo:** `python ..\qa\medir_rnf01_mezcla.py` (1 min 40 s, sin `--guardar`). Simula la
mezcla de la sección 5 (50 % críticas, 25 % repetidas, 25 % nuevas) con 1, 5 y 10 usuarios a la
vez. Al final imprime el p95 de ttft por nivel.

**Evidencia:** `rnf01_mezcla_carga_2026-10-23.md` y `rnf01_k6_2026-10-23.md` (con k6, por HTTPS).

**Si preguntan por el límite:** el valor declarado es 5 usuarios simultáneos en esta laptop. Con
10, la GPU se satura: el 23/10 midió 1 869 ms. En la corrida del 31/10 dio 810 ms con 10 usuarios,
pero es una sola medición, así que el límite declarado sigue siendo 5.

**Código:** `backend/app/services/ia/orquestador.py` (plantillas y streaming), `cache.py`,
`precalentamiento.py`.

## RNF-02: confidencialidad (0 % de datos personales al modelo, TLS 1.3, AES-256)

**Qué decir:** son tres frentes. Los datos no llegan a la IA, viajan cifrados y se guardan cifrados.

**En la app:**

1. En el chat, escribir un CCI o una cuenta. El mensaje se ve como `[CCI_1]` y aparece el chip
   `Capa 1: CCI enmascarado en el celular`: el celular lo enmascara antes de enviarlo. En el
   servidor, Presidio con reconocedores peruanos es la capa 2.
2. Escribir un DNI o un correo: también se enmascaran. En el panel del asesor (`/asesor`) el
   historial aparece enmascarado.

**Pruebas en vivo:**

- `pytest tests/rnf/test_rnf02_pii.py tests/rnf/test_rnf02_logs.py -v`: 200 mensajes con **391
  datos personales**, y **0** llegan al modelo, a la base, a la respuesta o a los logs.
- `python ..\qa\probar_tls.py` (5 s): **TLS 1.2 rechazado**, TLS 1.3 aceptado, certificado
  válido, chat por streaming a través de Caddy y cabeceras de seguridad.
- En la base (AES-256-GCM): el DNI está cifrado y de la tarjeta solo se guardan los últimos 4
  dígitos y un hash:

  ```powershell
  docker exec banco_db psql -U banco -d banco -c "select c.nombres, left(encode(c.documento_cifrado,'hex'),24) as dni_cifrado, t.ultimos4, left(t.pan_hash,16) as tarjeta_hash from cliente c join cuenta cu using(id_cliente) join tarjeta t using(id_cuenta) limit 3;"
  ```

**Evidencia:** `rnf02_pii_2026-10-24.txt`, `rnf02_tls13_2026-10-23.txt`, las capturas
`rnf02_tls13_celular_con_ca/sin_ca_2026-10-23.png` y `rnf02_capa1_app_2026-10-24.md` (capa del
celular: 0 de 391).

**Código:** `backend/app/services/ia/enmascarado.py`, `presidio_peru.py`, `infra/Caddyfile`
(`protocols tls1.3`), `backend/app/seguridad/cifrado.py`, `frontend/src/lib/enmascarado.ts`.

## RNF-03: autenticidad (100 % con sesión verificada; cierre a los 5 min)

**En la app:**

1. **Login:** teclado aleatorio (cambia de orden cada vez y el celular envía posiciones, no
   dígitos) y segundo factor con TOTP o huella.
2. **Sesión:** el chip `SESIÓN 4:52` arriba a la derecha cuenta los 5 minutos de inactividad. A
   los 4 minutos aparece el aviso y a los 5 se cierra sola. Conviene entrar al inicio de la
   exposición y dejar que se cierre mientras se habla de otra cosa.
3. **Operaciones:** toda transferencia o bloqueo pide otra vez la huella o el código (step-up),
   aunque ya se haya iniciado sesión.
4. **En el navegador:** recargar la página vuelve al login, porque el token vive solo en memoria.

**Prueba en vivo:** `pytest tests/rnf/test_rnf03_auth.py -v`. Recorre **las 17 rutas de datos**
y comprueba que todas responden 401 en 5 escenarios: sin token, token vencido, token manipulado,
5 minutos de inactividad y sin MFA. También comprueba que con sesión válida ninguna responde 401.

**Evidencia:** `rnf03_pytest_2026-10-24.txt`.

**Código:** `backend/app/seguridad/dependencias.py` (`usuario_actual`), `tokens.py`,
`services/step_up.py`.

## RNF-04: modificabilidad (actualizar el modelo con 0 conversaciones interrumpidas)

**Qué decir:** despliegue Blue-Green. Hay dos versiones del modelo, **azul** y **verde**. Al
activar la nueva, el sistema primero la prueba (prueba de humo). Las conversaciones en curso
terminan con el modelo con que empezaron (drenado) y solo las nuevas usan el nuevo.

**En la app:** el chat muestra arriba qué modelo atiende la conversación, por ejemplo
`llama3.1:8b 1.0 · azul`.

**Pruebas en vivo:**

- `python ..\qa\medir_rnf04_bluegreen.py` (1 min 30 s, Ollama real):
  1. Abre 50 conversaciones con el azul y las deja enviando mensajes.
  2. En pleno tráfico activa el verde.
  3. Las 50 envían otro mensaje (deben seguir con el azul) y se abren 10 nuevas (deben usar el
     verde).
  4. Resultado: **0 de 110 mensajes interrumpidos**. Al final vuelve al azul.
- `pytest tests/rnf/test_rnf04_bluegreen.py -v`: lo mismo sin GPU (corre en GitHub en cada cambio),
  más la reversión inmediata al azul.

**Evidencia:** `rnf04_bluegreen_ollama_2026-10-23.md`, `rnf04_k6_2026-10-23.md` y
`rnf04_vram_bluegreen_2026-10-23.md` (los dos modelos caben en 8 GB de VRAM).

**Código:** `backend/app/services/ia/modelos.py`, `orquestador.modelo_de_la_conversacion`,
`routers/admin.py`, `infra/ollama/banco-verde.Modelfile`.

## RNF-05: corrección funcional (≥ 98 % en intenciones críticas): no cumple

**Qué decir (con honestidad, es un curso de calidad):** se midió **cuatro veces**, siempre sobre
consultas escritas por un integrante que no ajusta el clasificador. El resultado subió de 93,0 % a
95,0 %, 95,4 % y **95,7 %**, pero no llegó al 98 %. Se reporta como no cumplido, junto con lo que
se aprendió:

- **Seguridad antes que acierto:** el modelo solo no decide operaciones con dinero. Medido sin
  reglas, llama3.1 se equivocaba con confianza de 0,9 a 1,0. Si solo el modelo cree que es una
  operación, la conversación se deriva a un asesor humano.
- **Control de honestidad:** la derivación cuenta como acierto, pero también se reportan el % de
  derivación (11,4 %, meta ≤ 5 %) y el acierto sin derivaciones.

**En la app:**

1. "¿Cuánto tengo?" → chip `consultar_saldo · 95 %`.
2. **Derivación:** cuando la confianza es menor a 0,80, la conversación pasa a un asesor humano.
   En vivo es más seguro escribir "asesor", que deriva siempre; una frase ambigua depende de lo
   que conteste el modelo. Desde `/asesor`, el asesor responde y su respuesta aparece en el chat
   del cliente.
3. "¿Qué tasa paga el plazo fijo?" → responde con la fuente oficial (RAG).
4. "¿Quién ganó el partido?" → no inventa: está fuera de dominio.

**Prueba en vivo:** `python ..\qa\evaluar_intenciones.py ..\qa\dataset\consultas_prueba_v3.jsonl`
(9 s). Es **solo con reglas**: da 97,0 %. La medición oficial, con el modelo real, tarda varios
minutos; se muestra la guardada.

**Evidencia:** `rnf05_consultas_prueba_v3_llama31-8b_2026-10-26.md` (95,7 %) y las de v1, v2 y
v3 del 23 y 24/10. Las reglas del set de prueba están en `qa/dataset/README.md`.

**Código:** `backend/app/services/ia/clasificador.py`, `rag.py`, `docs_rag/`.

## El trade-off (RNF-01 frente a RNF-02)

Un modelo grande en la nube respondería mejor, pero sacaría los datos del banco. **Se priorizó
RNF-02:**

- modelo pequeño local (llama3.1:8b cuantizado) en la GPU de la laptop;
- enmascarado en dos capas, celular y servidor;
- para no perder RNF-01: plantillas para lo crítico, caché semántica y streaming.

Resultado: los dos RNF se cumplen, con el límite declarado de 5 usuarios simultáneos.

## Orden sugerido (unos 12 minutos)

| Min | Qué | Dónde |
|---|---|---|
| 0–2 | Login con teclado aleatorio y TOTP; chip de sesión (RNF-03) | Celular |
| 2–4 | Chat: saldo (plantilla), pregunta nueva (llm) y repetida (caché) con sus tiempos (RNF-01) | Celular |
| 4–5 | CCI enmascarado y transferencia con step-up (RNF-02, RNF-03) | Celular |
| 5–6 | `pytest tests/rnf -v`: 17 escenarios en verde (RNF-02, 03, 04) | Terminal |
| 6–7 | `python ..\qa\probar_tls.py` y la consulta a la base (RNF-02) | Terminal |
| 7–9 | `python ..\qa\medir_rnf04_bluegreen.py` (0 de 110) mientras se explica Blue-Green (RNF-04) | Terminal |
| 9–11 | RNF-05: derivación al asesor, la medición y por qué no cumple | Celular y evidencia |
| 11–12 | Trade-off y tabla resumen | Diapositiva |

Si sobra tiempo, `medir_rnf01_mezcla.py` (1 min 40 s). Si falta, todo se puede mostrar desde las
evidencias guardadas.

## Pendientes antes del 3/11

- **Regenerar todas las evidencias** con la versión final (1 o 2 días antes):
  `.\qa\generar_evidencias.ps1 -ConOllama -ConDocker -ConK6`.
- **Actualizar `docs/informe_evidencias.md`** y la matriz con el RNF-05 de 95,7 %; hoy dicen 95,4 %.
