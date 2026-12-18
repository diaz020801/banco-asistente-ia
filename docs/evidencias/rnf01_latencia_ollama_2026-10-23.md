# RNF-01: puerta de latencia con Ollama (medición preliminar)

Fecha: 2026-10-23 00:15 · Equipo: laptop con NVIDIA RTX 5060 (8 GB) · Ollama local, modelo residente (keep_alive), respuestas de hasta 150 tokens.

Definición acordada: **ttft = tiempo hasta el primer fragmento visible**; meta p95 ≤ 1 500 ms. Las consultas críticas se responden con plantilla (sin modelo). Peticiones de una en una (sin concurrencia): la carga con varios usuarios la mide k6 (F-11). Aún sin caché semántica (capa 6).

## llama3.1:8b

**RNF-01 (punta a punta): p95 de ttft = 62 ms → ✅ cumple** (meta ≤ 1500 ms)

| Medición | n | p50 (ms) | p95 (ms) | máx (ms) |
|---|---|---|---|---|
| A. Arranque en frío: ttft | 1 | 6929 | — | — |
| A. Informativa (modelo caliente): ttft | 50 | 45 | 57 | 60 |
| A. Informativa: tiempo total | 50 | 1438 | 2036 | 2365 |
| A. Clasificación JSON (respaldo de las reglas) | 20 | 606 | 616 | 623 |
| B. API, crítica (plantilla): ttft | 25 | 15 | 20 | 291 |
| B. API, crítica (plantilla): total | 25 | 18 | 25 | 299 |
| B. API, informativa (modelo): ttft | 25 | 55 | 62 | 471 |
| B. API, informativa (modelo): total | 25 | 1255 | 2257 | 2390 |
| **B. API, todas: ttft** | 50 | 48 | 62 | 471 |

VRAM usada por el modelo: 4.9 GiB.

## llama3.2:3b

**RNF-01 (punta a punta): p95 de ttft = 73 ms → ✅ cumple** (meta ≤ 1500 ms)

| Medición | n | p50 (ms) | p95 (ms) | máx (ms) |
|---|---|---|---|---|
| A. Arranque en frío: ttft | 1 | 4852 | — | — |
| A. Informativa (modelo caliente): ttft | 50 | 35 | 43 | 46 |
| A. Informativa: tiempo total | 50 | 848 | 1183 | 1300 |
| A. Clasificación JSON (respaldo de las reglas) | 20 | 306 | 356 | 359 |
| B. API, crítica (plantilla): ttft | 25 | 14 | 19 | 292 |
| B. API, crítica (plantilla): total | 25 | 17 | 24 | 298 |
| B. API, informativa (modelo): ttft | 25 | 41 | 73 | 332 |
| B. API, informativa (modelo): total | 25 | 715 | 1125 | 1181 |
| **B. API, todas: ttft** | 50 | 32 | 73 | 332 |

VRAM usada por el modelo: 2.4 GiB.
