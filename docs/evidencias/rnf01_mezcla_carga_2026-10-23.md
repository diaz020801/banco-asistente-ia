# RNF-01: mezcla de la sección 5 con usuarios simultáneos

Fecha: 2026-10-23 01:37 · Laptop RTX 5060 · llama3.1:8b con OLLAMA_NUM_PARALLEL=4 · bge-m3 en CPU · backend uvicorn real · caché semántica precalentada.

Caché precalentada al iniciar: 20 respuestas.

Mezcla: 50 % críticas, 25 % informativas repetidas, 25 % informativas nuevas · 40 peticiones por nivel · meta: p95 de ttft ≤ 1500 ms.

| Usuarios a la vez | Tipo | n | Origen (done) | ttft p95 (ms) | total p95 (ms) |
|---|---|---|---|---|---|
| 1 | crítica | 20 | {'plantilla': 20} | 77 | 89 |
| 1 | repetida | 10 | {'cache': 10} | 150 | 168 |
| 1 | nueva | 10 | {'llm': 10} | 325 | 4094 |
| **1** | **todas** | 40 | caché: 10 | **315 ✅** | 3719 |
| 5 | crítica | 20 | {'plantilla': 20} | 138 | 165 |
| 5 | repetida | 10 | {'cache': 10} | 567 | 591 |
| 5 | nueva | 10 | {'llm': 10} | 3256 | 7058 |
| **5** | **todas** | 40 | caché: 10 | **1099 ✅** | 6668 |
| 10 | crítica | 20 | {'plantilla': 20} | 414 | 517 |
| 10 | repetida | 10 | {'cache': 10} | 591 | 634 |
| 10 | nueva | 10 | {'llm': 10} | 5771 | 9546 |
| **10** | **todas** | 40 | caché: 10 | **4763 ❌** | 7592 |
