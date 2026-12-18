# RNF-01: mezcla de la sección 5 con usuarios simultáneos

Fecha: 2026-10-23 11:13 · Laptop RTX 5060 · llama3.1:8b con OLLAMA_NUM_PARALLEL=4 · bge-m3 en CPU · backend uvicorn real · caché semántica precalentada.

Caché precalentada al iniciar: 19 respuestas.

Mezcla: 50 % críticas, 25 % informativas repetidas, 25 % informativas nuevas · 40 peticiones por nivel · meta: p95 de ttft ≤ 1500 ms.

| Usuarios a la vez | Tipo | n | Origen (done) | ttft p95 (ms) | total p95 (ms) |
|---|---|---|---|---|---|
| 1 | crítica | 20 | {'plantilla': 20} | 57 | 67 |
| 1 | repetida | 10 | {'cache': 9, 'plantilla': 1} | 123 | 134 |
| 1 | nueva | 10 | {'llm': 6, 'plantilla': 4} | 1053 | 2637 |
| **1** | **todas** | 40 | caché: 9 | **279 ✅** | 1737 |
| 5 | crítica | 20 | {'plantilla': 20} | 143 | 157 |
| 5 | repetida | 10 | {'cache': 9, 'plantilla': 1} | 524 | 564 |
| 5 | nueva | 10 | {'llm': 5, 'plantilla': 5} | 843 | 3491 |
| **5** | **todas** | 40 | caché: 9 | **669 ✅** | 2973 |
| 10 | crítica | 20 | {'plantilla': 20} | 385 | 459 |
| 10 | repetida | 10 | {'cache': 9, 'plantilla': 1} | 498 | 548 |
| 10 | nueva | 10 | {'llm': 7, 'plantilla': 3} | 1903 | 4680 |
| **10** | **todas** | 40 | caché: 9 | **1869 ❌** | 3973 |
