# RNF-01 con carga: usuarios simultáneos en Ollama

Fecha: 2026-10-23 01:22 · Laptop RTX 5060 (8 GB) · llama3.1:8b · preguntas informativas de hasta 150 tokens, todas a la vez · Ollama directo (sin backend ni caché).

| OLLAMA_NUM_PARALLEL | OLLAMA_CONTEXT_LENGTH | VRAM | Usuarios a la vez | ttft p95 (ms) | total p95 (ms) |
|---|---|---|---|---|---|
| 4 | 2048 | 5.4 GiB (+0.0 en CPU) | 1 | 41 ✅ | 344 |
| 4 | 2048 | 5.4 GiB (+0.0 en CPU) | 5 | 7177 ❌ | 9808 |
| 4 | 2048 | 5.4 GiB (+0.0 en CPU) | 10 | 2301 ❌ | 5501 |
| 4 | 2048 | 5.4 GiB (+0.0 en CPU) | 20 | 12223 ❌ | 14219 |
| 6 | 2048 | 5.8 GiB (+0.5 en CPU) | 1 | 65 ✅ | 1457 |
| 6 | 2048 | 5.8 GiB (+0.5 en CPU) | 5 | 539 ✅ | 7496 |
| 6 | 2048 | 5.8 GiB (+0.5 en CPU) | 10 | 6168 ❌ | 12159 |
| 6 | 2048 | 5.8 GiB (+0.5 en CPU) | 20 | 8402 ❌ | 14839 |
