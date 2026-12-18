# Encargo: Proyecto de Calidad de Software — CI/CD con GitHub Actions

Curso: Calidad aplicada a los Sistemas de Información (UNAMAD)
Docente: Jaramillo Peralta, Denys Alberto
Equipo: Díaz Ancco, Jorge Antonio · Villasante Aracayo, Mark Anthony · Pereira Rampas, Korven Joshua
Exposición: martes 22 de diciembre de 2026 · máximo 10 minutos

## 1. Lo que pidió el docente

- Elegir **3 factores** del modelo de calidad ISO/IEC 25010.
- El objetivo es **automatizar el CI/CD**: automatizar las tareas de calidad con **GitHub Actions** (el "pipeline").
- Entregable escrito: **PDF o Word** siguiendo el esquema de la sección 3.
- En la exposición hay que ir directo a los factores usados y mostrar el pipeline.

## 2. Factores elegidos

| Factor ISO/IEC 25010 | Subcaracterística | Qué automatiza el pipeline | Umbral (quality gate) |
|---|---|---|---|
| Seguridad | Confidencialidad, autenticidad | bandit, pip-audit, auditoría npm, pruebas RNF-02 y RNF-03, prueba de TLS, OWASP ZAP (baseline) | 0 hallazgos altos/críticos; 17/17 rutas protegidas; TLS 1.2 rechazado; 0 datos personales expuestos |
| Mantenibilidad | Analizabilidad, modificabilidad, capacidad de prueba | ruff, oxlint, tsc estricto, cobertura, complejidad ciclomática, SonarCloud | Cobertura del servidor ≥ 80 %; complejidad ≤ 10 por función; Quality Gate de SonarCloud aprobado |
| Adecuación funcional | Corrección, completitud | pytest, Vitest + MSW, Playwright (modo celular) + axe, evaluar_intenciones | 100 % de pruebas pasan; precisión en intenciones críticas ≥ 95,7 % (no retroceder; la meta del 98 % es trabajo futuro) |

Eficiencia de desempeño (RNF-01) queda fuera del pipeline: los runners de GitHub no tienen GPU, así que no pueden medir el p95 real con Ollama. Se sigue midiendo localmente con `medir_rnf01_mezcla.py` y k6.

## 3. Esquema que exige el documento (del archivo del docente)

1. Carátula
2. Índice
3. Datos de la organización: nombre o razón social; dirección o domicilio fiscal; visión; misión; objetivos estratégicos (POA o POI); FODA
4. Introducción y alcance: objetivo general; alcance (procesos, módulos y entregables evaluados); normas aplicables (ISO/IEC 25010)
5. Contexto y justificación: problemática; importancia de las prácticas de calidad; beneficios esperados
6. Planificación del proyecto: cronograma; recursos humanos (QA, analistas, desarrolladores) y tecnológicos (p. ej. SonarQube, JMeter, Selenium); métricas de éxito (defectos encontrados, tiempo promedio de corrección, cobertura de pruebas)
7. Modelo de calidad: factores ISO/IEC 25010 seleccionados según el contexto
8. Estrategia de aseguramiento de la calidad: revisión de requisitos; inspección de código; pruebas unitarias, de integración y de sistema; herramientas estáticas (p. ej. SonarQube) y dinámicas (p. ej. Selenium, JMeter, OWASP ZAP)
9. Ejecución: revisiones de código y pruebas; registro de defectos (Jira/Redmine; aquí: GitHub Issues); priorización por severidad; control de versiones (Git/GitHub)
10. Conclusiones

El Banco Amazónico es un banco emulado (datos de prueba, sin dinero real); en los datos de la organización se aclara que es una entidad ficticia.

## 4. Estado actual de la aplicación (de la exposición anterior, 3 nov 2026)

- **App Android:** React + TypeScript + Capacitor. Login con teclado aleatorio, huella, saldos, movimientos, transferencias, pago con QR y chat.
- **Servidor:** Python 3.12 + FastAPI + SQLAlchemy + Alembic + PostgreSQL (pgvector), Redis (caché semántica), Caddy (solo TLS 1.3), JWT + TOTP, Argon2, AES-256-GCM.
- **IA local:** Ollama con llama3.1:8b (4 bits) en la GPU de la laptop; RAG con bge-m3 + pgvector; Microsoft Presidio + spaCy con reconocedores peruanos.
- **Pruebas existentes:** 425 de servidor (pytest, 99,7 % de cobertura), más de 300 de la app (Vitest + MSW), Playwright + axe, k6, ruff, oxlint, bandit, pip-audit, tsc estricto.
- **CI existente:** GitHub Actions corre todo en cada pull request. **Aún no hay CD** (no se compila ni se publica nada).

Resultados de los RNF:

| RNF | Factor | Resultado | Estado |
|---|---|---|---|
| RNF-01 | Eficiencia | p95 de 669 ms con 5 usuarios (meta ≤ 1,5 s) | Cumple |
| RNF-02 | Seguridad · confidencialidad | 0 de 391 datos expuestos; TLS 1.2 rechazado | Cumple |
| RNF-03 | Seguridad · autenticidad | 17 de 17 rutas protegidas | Cumple |
| RNF-04 | Mantenibilidad · modificabilidad | 0 de 110 mensajes cortados (blue-green) | Cumple |
| RNF-05 | Adecuación funcional · corrección | 95,7 % (meta 98 %) | No cumple |

Scripts conocidos: `pytest tests/rnf -v`, `probar_tls.py`, `evaluar_intenciones`, `medir_rnf04_bluegreen.py`, `medir_rnf01_mezcla.py`.
