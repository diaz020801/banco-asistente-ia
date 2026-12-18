# Banco Amazónico: asistente virtual bancario con IA

[![CD](https://github.com/diaz020801/banco-asistente-ia/actions/workflows/cd.yml/badge.svg?branch=main)](https://github.com/diaz020801/banco-asistente-ia/actions/workflows/cd.yml)
[![Calidad](https://github.com/diaz020801/banco-asistente-ia/actions/workflows/calidad.yml/badge.svg?branch=develop)](https://github.com/diaz020801/banco-asistente-ia/actions/workflows/calidad.yml)

Banco **emulado** (datos de prueba, sin dinero real) con una app Android y un asistente con IA que
corre en local. Proyecto del curso *Calidad aplicada a los Sistemas de Información* (UNAMAD).

- **App:** React, TypeScript y Capacitor, en `frontend/`.
- **Servidor:** FastAPI, PostgreSQL, Redis y Caddy (solo TLS 1.3), en `backend/` e `infra/`.
- **IA:** Ollama con `llama3.1:8b` en la GPU de la laptop.

## Calidad

Cada cambio pasa por una puerta de calidad con tres factores de ISO/IEC 25010: **Seguridad**,
**Mantenibilidad** y **Adecuación funcional**. Ver [docs/calidad/PIPELINE.md](docs/calidad/PIPELINE.md).

## Empezar

- [Levantar el servidor en local](docs/guia_backend_local.md)
- [Guía completa de instalación](AGENTS.md)
- [Versiones publicadas con el APK](https://github.com/diaz020801/banco-asistente-ia/releases)
