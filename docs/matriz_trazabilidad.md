# Matriz de trazabilidad: RNF → componente → prueba → evidencia

Banco Amazónico IA (backend). Numeración oficial de RNF: `docs/especificacion_rnf.md`.
Casos de prueba `CP-MOD-NNN` (módulos AUT, TX, CHAT, IA). Todas las evidencias están en
`docs/evidencias/` y se regeneran con `.\qa\generar_evidencias.ps1 -ConOllama -ConDocker -ConK6`.

| RNF | Característica ISO 25010 | Componente | Caso de prueba | Prueba automática | Herramienta | Evidencia |
|---|---|---|---|---|---|---|
| RNF-01 | Eficiencia / comportamiento temporal | `services/ia/orquestador.py` (plantillas, streaming SSE), `cache.py`, `precalentamiento.py`, Ollama `NUM_PARALLEL=4` | CP-IA-001 p95 de ttft con la mezcla de la sección 5 y 1, 5 y 10 usuarios | `qa/medir_rnf01_mezcla.py` | Python + uvicorn real + Ollama | `rnf01_mezcla_carga_*.md` |
| RNF-01 | 〃 | Caddy (TLS 1.3) + backend en Docker + `middleware/trace.py` (el ttft cuenta desde que entra la petición) | CP-IA-012 la misma mezcla con k6 por HTTPS, 1, 5 y 10 usuarios | `qa/k6/rnf01_latencia.js` (`qa/k6/correr_k6.ps1`) | k6 | `rnf01_k6_*.md` |
| RNF-01 | 〃 | Ollama (`llama3.1:8b`, `llama3.2:3b`) | CP-IA-005 latencia directa del modelo y arranque en frío | `qa/medir_latencia_llm.py` | Python + Ollama | `rnf01_latencia_ollama_*.md` |
| RNF-01 | 〃 | Ollama `OLLAMA_NUM_PARALLEL` | CP-IA-006 usuarios simultáneos que aguanta la GPU | `qa/medir_concurrencia_ollama.py` | Python + Ollama | `rnf01_concurrencia_ollama_*.md` |
| RNF-02 | Seguridad / confidencialidad | `services/ia/enmascarado.py` + `presidio_peru.py` (regex + Presidio + reconocedores peruanos) | CP-IA-002 200 mensajes con 391 datos personales: 0 al modelo, a la base y a la respuesta | `tests/rnf/test_rnf02_pii.py` | pytest | `rnf02_pii_*.txt` |
| RNF-02 | 〃 | `app/logs.py`, `middleware/trace.py`, uvicorn `--no-access-log` | CP-IA-007 0 datos personales en los logs | `tests/rnf/test_rnf02_logs.py` | pytest | `rnf02_pii_*.txt` |
| RNF-02 | 〃 | `infra/Caddyfile` (`protocols tls1.3`) | CP-AUT-005 TLS 1.2 rechazado, TLS 1.3 aceptado | `qa/probar_tls.py` (+ `openssl s_client`) | Python, openssl, Chrome en el celular (adb reverse) | `rnf02_tls13_*.txt`, `rnf02_tls13_celular_*.png` |
| RNF-02 | 〃 | `seguridad/cifrado.py` (AES-256-GCM, HMAC) | CP-AUT-006 documento, TOTP y clave del dispositivo cifrados; tarjeta solo últimos 4 + HMAC | `tests/unit/test_seguridad.py`, `test_base_datos.py::test_semilla_no_guarda_datos_sensibles_en_claro` | pytest | `calidad_*.txt` (suite completa) |
| RNF-03 | Seguridad / autenticidad | `seguridad/dependencias.py` (`usuario_actual`), `tokens.py`, Redis (inactividad) | CP-AUT-001..004, 007: sin token, vencido, manipulado, 5 min inactivo, sin MFA → 401 en el 100 % de las rutas | `tests/rnf/test_rnf03_auth.py` | pytest | `rnf03_pytest_*.txt` |
| RNF-03 | 〃 | `services/auth.py`, `limitador.py` | CP-AUT-008 bloqueo tras 3 intentos (30 min) y 5 intentos/min por IP | `tests/integration/test_auth_login.py` | pytest | `calidad_*.txt` |
| RNF-03 | 〃 | `services/step_up.py`, `mfa.py`, `biometria.py` | CP-AUT-009 step-up con TOTP o huella ligada a la operación | `test_tarjetas_bloqueo.py`, `test_auth_biometria.py`, `test_transferencias.py` | pytest | `calidad_*.txt` |
| RNF-04 | Mantenibilidad / modificabilidad | `services/ia/modelos.py`, `orquestador.modelo_de_la_conversacion`, `routers/admin.py` | CP-IA-003 50 conversaciones durante el cambio azul → verde: 0 interrumpidas (CI) | `tests/rnf/test_rnf04_bluegreen.py` | pytest | `rnf04_pytest_*.txt` |
| RNF-04 | 〃 | Ollama + `infra/ollama/banco-verde.Modelfile` | CP-IA-008 el mismo escenario con Ollama real | `qa/medir_rnf04_bluegreen.py` | Python + Ollama | `rnf04_bluegreen_ollama_*.md` |
| RNF-04 | 〃 | Caddy + backend en Docker + `routers/admin.py` | CP-IA-013 Blue-Green con k6 por HTTPS: 0 interrumpidos, drenado y nuevas en verde | `qa/k6/rnf04_bluegreen.js` | k6 | `rnf04_k6_*.md` |
| RNF-04 | 〃 | Ollama (un proceso para azul y verde) | CP-IA-009 los dos modelos caben en 8 GB de VRAM sin recargarse | `qa/medir_vram_bluegreen.py` | Python + Ollama | `rnf04_vram_bluegreen_*.md` |
| RNF-05 | Adecuación funcional / corrección | `services/ia/clasificador.py` (reglas + LLM; el LLM no decide críticas), derivación < 0,80 | CP-IA-004 acierto ≥ 98 % sobre las críticas del set de prueba | `qa/evaluar_intenciones.py` | Python | `rnf05_consultas_prueba_v2_*.md` (95,0 %, final, no cumple) · `rnf05_consultas_prueba_*.md` (93,0 %, medición 1) · `rnf05_consultas_desarrollo_*.md` (no es evidencia) |
| RNF-05 | 〃 | `qa/dataset/` | CP-IA-014 el set de prueba es válido e independiente (formato, sin copias del set de desarrollo) | `qa/validar_dataset.py`, `tests/unit/test_validar_dataset.py` | Python, pytest | salida del validador |
| RNF-05 | 〃 | `services/ia/rag.py` + `docs_rag/` (pgvector) | CP-IA-010 el RAG separa preguntas con y sin respuesta en los documentos | `qa/calibrar_rag.py` | Python + Ollama (bge-m3) | `rnf05_rag_calibracion_*.md` |
| RNF-05 | 〃 | `orquestador._derivar`, `services/asesor.py` | CP-IA-011 confianza < 0,80 → asesor humano; el LLM no decide intenciones críticas | `test_chat_orquestador.py::test_confianza_baja_deriva_a_un_asesor`, `test_clasificador.py::test_el_llm_no_decide_intenciones_criticas`, `test_asesor.py` | pytest | `calidad_*.txt` |
| Todos | Calidad del código (sección 13.3) | Todo el backend | CP-CAL-001 ruff, complejidad ≤ 10, bandit, pip-audit, cobertura ≥ 80 % | `.github/workflows/ci.yml` | ruff, xenon, bandit, pip-audit, pytest-cov | `calidad_*.txt` |
