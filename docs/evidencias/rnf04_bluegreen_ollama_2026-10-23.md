# RNF-04: cambio Blue-Green con Ollama real

Fecha: 2026-10-23 11:46 · Laptop RTX 5060 · azul = llama3.1:8b, verde = banco-verde (mismo modelo base, otro Modelfile) · backend uvicorn real.

**Mensajes interrumpidos: 0 de 110 → ✅ 0 conversaciones interrumpidas**

Activación del verde (con prueba de humo), lanzada 5 s después de que 50 conversaciones enviaran su mensaje: HTTP 200 en 28366 ms.

| Fase | Mensajes | Completos (`done`) | Respondió azul | Respondió verde | ttft p95 (ms) | total p95 (ms) |
|---|---|---|---|---|---|---|
| 1. en curso durante el cambio | 50 | 50 | 50 | 0 | 30954 | 32936 |
| 2. en curso, después del cambio | 50 | 50 | 50 | 0 | 34040 | 37514 |
| 3. nuevas, después del cambio | 10 | 10 | 0 | 10 | 36184 | 37877 |

Esperado: las fases 1 y 2 las responde el azul (las conversaciones terminan con el modelo con que empezaron) y la fase 3 el verde.

Nota: cada mensaje lleva una pregunta distinta (no sale de la caché: lo redacta el modelo). Ollama atiende 4 a la vez (`OLLAMA_NUM_PARALLEL=4`), así que con 50 mensajes simultáneos los tiempos incluyen la cola, y la prueba de humo del verde también espera en ella. Esta prueba mide continuidad (RNF-04), no latencia (RNF-01).
