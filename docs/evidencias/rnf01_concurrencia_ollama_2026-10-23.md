# RNF-01 con carga: usuarios simultáneos en Ollama

Fecha: 2026-10-23 01:16 · Laptop RTX 5060 (8 GB) · llama3.1:8b · preguntas informativas de hasta 150 tokens, todas a la vez · Ollama directo (sin backend ni caché).

| OLLAMA_NUM_PARALLEL | VRAM | Usuarios a la vez | ttft p95 (ms) | total p95 (ms) |
|---|---|---|---|---|
| 1 | 4.9 GiB | 1 | 41 ✅ | 507 |
| 1 | 4.9 GiB | 5 | 7119 ❌ | 8309 |
| 1 | 4.9 GiB | 10 | 14631 ❌ | 16452 |
| 1 | 4.9 GiB | 20 | 26985 ❌ | 27673 |
| 2 | 5.4 GiB | 1 | 43 ✅ | 2343 |
| 2 | 5.4 GiB | 5 | 3479 ❌ | 4649 |
| 2 | 5.4 GiB | 10 | 8020 ❌ | 10868 |
| 2 | 5.4 GiB | 20 | 17791 ❌ | 19606 |
| 4 | 5.9 GiB | 1 | 105 ✅ | 4573 |
| 4 | 5.9 GiB | 5 | 1176 ✅ | 5764 |
| 4 | 5.9 GiB | 10 | 8596 ❌ | 15855 |
| 4 | 5.9 GiB | 20 | 19485 ❌ | 24487 |
