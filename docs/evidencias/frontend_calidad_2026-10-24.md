# Evidencia de calidad del frontend (2026-10-24)

- **Generado:** 24/10/2026, 9:45:31 p. m. (hora de Lima) con `npm run evidencias` en `frontend/`.
- **Resultado global:** ✅ todo en verde

| Paso | Comando | Resultado |
|---|---|---|
| Lint (oxlint + Prettier) | `npm run lint` | ✅ |
| Tipos (tsc) | `npm run typecheck` | ✅ |
| Vitest + cobertura | `npx vitest run` | ✅ |
| Playwright + axe | `npx playwright test` | ✅ |

## Pruebas unitarias y de integración (Vitest + MSW)

- Pruebas: **303 de 303** pasan.
- Cobertura: líneas 99.52 %, ramas 95.33 %, funciones 98.41 %, sentencias 98.68 % (meta del proyecto: 80 %).

## RNF-02: capa 1 de enmascarado en la app

Set de RNF-02 del backend (200 mensajes, 391 datos personales), solo con la capa 1:

- ✅ control: sin enmascarar, el detector encuentra los 391 datos
- ✅ con la capa 1: 0 de 391 datos personales en el texto que sale del celular

## Flujos e2e (Playwright, Chrome en modo celular Pixel 7, API simulada con MSW)

- ✅ login y segundo factor
- ✅ inicio, movimientos, operaciones y seguridad
- ✅ transferencia
- ✅ chat con el asistente
- ✅ panel del asesor
- ✅ login con teclado aleatorio y segundo factor, y ocultar saldos
- ✅ RNF-03: el token vive solo en memoria (recargar = volver al login)
- ✅ detalle de cuenta con movimientos
- ✅ transferencia por CCI con titular, resumen y confirmación TOTP
- ✅ bloqueo temporal de tarjeta con segundo factor
- ✅ chat: respuesta en streaming, enmascarado y acción autorizada
- ✅ chat: derivación a un asesor
- ✅ panel del asesor: clave, bandeja enmascarada, responder y cerrar

## Accesibilidad (axe-core, reglas WCAG 2.1 A y AA)

| Pantalla o estado | Reglas evaluadas | Violaciones |
|---|---|---|
| Chat (bienvenida) | 22 | 0 ✅ |
| Chat con respuesta, enmascarado y acción | 21 | 0 ✅ |
| Chat derivado a un asesor | 21 | 0 ✅ |
| Detalle de cuenta | 20 | 0 ✅ |
| Hoja de confirmación (bloqueo) | 16 | 0 ✅ |
| Hoja de confirmación (transferencia) | 18 | 0 ✅ |
| Inicio (posición consolidada) | 20 | 0 ✅ |
| Login (teclado aleatorio) | 18 | 0 ✅ |
| Login con errores de validación | 18 | 0 ✅ |
| Operaciones (tarjetas) | 20 | 0 ✅ |
| Panel del asesor (bandeja) | 20 | 0 ✅ |
| Panel del asesor (clave) | 20 | 0 ✅ |
| Panel del asesor (conversación) | 21 | 0 ✅ |
| Segundo factor (TOTP) | 17 | 0 ✅ |
| Seguridad (activar huella) | 21 | 0 ✅ |
| Transferencia realizada | 17 | 0 ✅ |
| Transferir (formulario) | 23 | 0 ✅ |

Total: **0 violaciones** en 17 pantallas y estados.
