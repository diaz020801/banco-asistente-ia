# RNF-05: acierto de intenciones (consultas_desarrollo)

Fecha: 2026-10-23 23:47 · Modo: reglas + LLMFalso (sin modelo real: lo que las reglas no deciden se deriva) · Decididas por el modelo: 0 de 305

> ⚠️ **Set de DESARROLLO: no es evidencia de RNF-05.** Las reglas se ajustaron mirando estas consultas. El 98 % se reporta solo sobre el set de prueba vigente (`consultas_prueba_v2.jsonl`), medido una sola vez.

| Consultas | Críticas | Correctas | Derivadas | Errores | Acierto RNF-05 | % derivación | Acierto sin derivaciones |
|---|---|---|---|---|---|---|---|
| 305 | 241 | 241 | 0 | 0 | **100.0 %** ✅ | 0.0 % ✅ | 100.0 % |

Metas: acierto ≥ 98.0 % sobre las críticas · derivación ≤ 5.0 %. Acierto sobre todas las consultas (informativo): 100.0 %.

## Por intención

| Intención | Precisión | Recall | Casos |
|---|---|---|---|
| bloquear_tarjeta | 100.0 % | 100.0 % | 60 |
| consulta_producto | 100.0 % | 100.0 % | 39 |
| consultar_movimientos | 100.0 % | 100.0 % | 50 |
| consultar_saldo | 100.0 % | 100.0 % | 70 |
| fuera_de_dominio | 100.0 % | 100.0 % | 15 |
| saludo | 100.0 % | 100.0 % | 10 |
| transferir | 100.0 % | 100.0 % | 61 |

## Matriz de confusión

| real \ predicha | bloquear_tarjeta | consulta_producto | consultar_movimientos | consultar_saldo | fuera_de_dominio | saludo | transferir | derivar |
|---|---|---|---|---|---|---|---|---|
| **bloquear_tarjeta** | 60 | · | · | · | · | · | · | · |
| **consulta_producto** | · | 39 | · | · | · | · | · | · |
| **consultar_movimientos** | · | · | 50 | · | · | · | · | · |
| **consultar_saldo** | · | · | · | 70 | · | · | · | · |
| **fuera_de_dominio** | · | · | · | · | 15 | · | · | · |
| **saludo** | · | · | · | · | · | 10 | · | · |
| **transferir** | · | · | · | · | · | · | 61 | · |

## Errores (intención equivocada con confianza ≥ 0.80)

Ninguno.
