## Qué cambia

<!-- Una o dos líneas. Ticket: BAI-NNN -->

## RNF afectados

- [ ] RNF-01 Latencia · [ ] RNF-02 Confidencialidad · [ ] RNF-03 Autenticidad
- [ ] RNF-04 Modificabilidad · [ ] RNF-05 Corrección funcional · [ ] Ninguno

## Lista de control

- [ ] Entra con sus pruebas y el CI está en verde (ruff, complejidad, bandit, pip-audit, pytest ≥ 80 %)
- [ ] Ningún dato personal va al LLM, a los logs ni a `mensaje.contenido_enmascarado`
- [ ] Si cambia la base: hay migración de Alembic (nunca SQL a mano)
- [ ] Si cambia el contrato de la API (sección 9): avisado al frontend
- [ ] Sin `.env` ni claves en el diff
- [ ] Si se midió algo: evidencia en `docs/evidencias/` con la fecha

## Revisión

Necesita 1 aprobación de otro integrante. En auth, transferencias y chat revisa el otro backend.
