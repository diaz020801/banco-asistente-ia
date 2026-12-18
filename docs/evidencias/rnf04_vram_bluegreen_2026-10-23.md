# RNF-04: puerta de VRAM del Blue-Green

Fecha: 2026-10-23 00:40 · GPU: NVIDIA RTX 5060 Laptop (8 GB) · Ollama con valores por defecto.

Criterio: durante el cambio los dos modelos atienden a la vez; si alguno tiene que recargarse (ttft > 1 500 ms tras la carga inicial), el Blue-Green rompería RNF-01.

| Escenario | VRAM usada | Modelos en GPU (/api/ps) | ttft alternando (10 peticiones) | Resultado |
|---|---|---|---|---|
| 1. Solo azul | 5.0 GiB | llama3.1:8b (4.9 GiB) | llama3.1:8b: máx 301 ms | ✅ conviven sin recargarse |
| 2. Azul + verde (mismo modelo base, otro Modelfile) | 5.0 GiB | llama3.1:8b (4.9 GiB) | llama3.1:8b: máx 313 ms; banco-verde: máx 306 ms | ✅ conviven sin recargarse |
| 3. Azul 8b + verde 3b | 2.5 GiB | llama3.2:3b (2.4 GiB) | llama3.1:8b: máx 7058 ms; llama3.2:3b: máx 4757 ms | ❌ se recargan (no conviven) |
| 4. Azul 3b + verde 3b (otro Modelfile) | 2.5 GiB | llama3.2:3b (2.4 GiB) | llama3.2:3b: máx 301 ms; banco-verde-3b: máx 302 ms | ✅ conviven sin recargarse |

## Notas

- Ollama identifica cada proceso por el **archivo de pesos**. Dos nombres con el mismo modelo base comparten un proceso solo si el Modelfile cambia parámetros que se aplican por petición (prompt de sistema, temperatura). Si cambia algo del proceso (`num_ctx`, adaptadores), Ollama recarga el mismo archivo con la otra configuración (~4-5 s por cambio): lo comprobamos el 23/10 con `num_ctx 2048` en el verde.
- Dos modelos distintos (8b + 3b, 7,3 GiB) no caben en la VRAM libre (6,4 GiB) y se expulsan entre sí, aun con `OLLAMA_MAX_LOADED_MODELS=2`.
- Modelfile del verde usado en el escenario 2:

```
FROM llama3.1:8b
PARAMETER temperature 0.2
SYSTEM Eres el asistente del Banco Amazónico, versión verde. Responde breve y en español.
```
