# RNF-01: mezcla de la sección 5 con usuarios simultáneos

Fecha: 2026-10-23 10:41 · Laptop RTX 5060 · llama3.1:8b con OLLAMA_NUM_PARALLEL=4 · bge-m3 en CPU · backend uvicorn real · caché semántica precalentada.

Caché precalentada al iniciar: 19 respuestas.

Mezcla: 50 % críticas, 25 % informativas repetidas, 25 % informativas nuevas · 40 peticiones por nivel · meta: p95 de ttft ≤ 1500 ms.

| Usuarios a la vez | Tipo | n | Origen (done) | ttft p95 (ms) | total p95 (ms) |
|---|---|---|---|---|---|
| 1 | crítica | 20 | {'plantilla': 20} | 60 | 69 |
| 1 | repetida | 10 | {'cache': 9, 'plantilla': 1} | 122 | 134 |
| 1 | nueva | 10 | {'llm': 6, 'plantilla': 4} | 1116 | 2389 |
| **1** | **todas** | 40 | caché: 9 | **293 ✅** | 1649 |
| 5 | crítica | 20 | {'plantilla': 20} | 113 | 148 |
| 5 | repetida | 10 | {'cache': 9, 'plantilla': 1} | 464 | 500 |
| 5 | nueva | 10 | {'llm': 5, 'plantilla': 5} | 1060 | 3487 |
| **5** | **todas** | 40 | caché: 9 | **657 ✅** | 3093 |
| 10 | crítica | 20 | {'plantilla': 20} | 321 | 410 |
| 10 | repetida | 10 | {'cache': 9, 'plantilla': 1} | 508 | 568 |
| 10 | nueva | 10 | {'llm': 7, 'plantilla': 3} | 1999 | 3922 |
| **10** | **todas** | 40 | caché: 9 | **1750 ❌** | 3607 |
