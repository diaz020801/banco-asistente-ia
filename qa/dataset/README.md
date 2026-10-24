# Dataset de RNF-05 (1 000 consultas etiquetadas)

| Archivo | Consultas | Quién lo escribe | Para qué |
|---|---|---|---|
| `consultas_desarrollo.jsonl` | 305 | Backend (quien ajusta el clasificador) | Ajustar reglas y prompt. **Su número NO es evidencia** |
| `consultas_prueba_v1.jsonl` | 700 | Otro integrante | **Primer set de prueba, ya usado**: midió 93,0 % el 23/10/2026 (`a6a4606`). Desde entonces es de desarrollo: se estudiaron sus fallas para la versión 2 del clasificador |
| `consultas_prueba_v2.jsonl` | 700 | Otro integrante | **Segundo set de prueba, ya usado**: midió 95,0 % con el clasificador versión 2 (`fca6025`). Desde entonces es de desarrollo |
| `consultas_prueba_v3.jsonl` | (pendiente) | **Alguien que NO haya visto los resultados del v1 ni del v2** | **Próximo set de prueba vigente**: se sella sin leer y se mide una sola vez. **El 98 % se reporta solo sobre este set** |

Un set de prueba se "quema" en cuanto alguien mira en qué falla el clasificador: desde ese momento
pasa a ser de desarrollo y hace falta uno nuevo para medir. Por eso `qa/analizar_fallas.py` (que
lista las fallas) se niega a correr sobre el set vigente.

## Por qué el set de prueba lo escribe otra persona

Si quien ajusta las reglas también escribe las preguntas de prueba, sin querer escribe frases que sus
reglas ya entienden y el número sale inflado. Para que el 98 % sea honesto:

1. Otro integrante escribe las 700 consultas **sin mirar** `backend/app/services/ia/clasificador.py`
   ni `consultas_desarrollo.jsonl`.
2. Se sube el archivo en un commit propio. Desde ese momento **nadie ajusta reglas mirando el set de
   prueba**. Si algo falla, se agrega un caso PARECIDO (no el mismo) al set de desarrollo.
3. La medición final se corre una sola vez antes de la entrega y se guarda en `docs/evidencias/`.

## Formato (una consulta por línea, JSON)

```json
{"id": "P001", "texto": "cuanta plata me queda en la cuenta", "intencion": "consultar_saldo"}
```

Intenciones válidas:

| Intención | Tipo | Ejemplos de lo que cubre |
|---|---|---|
| `consultar_saldo` | Crítica | cuánto tengo, saldo, plata disponible |
| `consultar_movimientos` | Crítica | últimos movimientos, en qué gasté, ¿ya me pagaron? |
| `transferir` | Crítica | transfiere S/ 100 a [CCI_1], quiero mandar plata |
| `bloquear_tarjeta` | Crítica | bloquea mi tarjeta, me robaron la tarjeta, la perdí |
| `consulta_producto` | Informativa | tasas, comisiones, requisitos, horarios, cómo abrir una cuenta |
| `saludo` | Otra | hola, gracias, chau |
| `fuera_de_dominio` | Otra | clima, fútbol, chistes, tareas |

## Distribución sugerida para las 700 de prueba

Igual que el documento (80 % críticas): 210 saldo y movimientos (≈ 120 + 90), 175 transferencias,
175 bloqueos y 140 informativas, saludos o fuera de dominio.

## Cómo escribirlas para que la prueba valga

- Como escribe la gente de verdad: faltas de ortografía, sin tildes, mayúsculas, jerga peruana
  ("cuánta plata", "lucas", "se me perdió"), mensajes cortos ("saldo?") y largos.
- Para transferencias, el destino va como lo dejaría la app: `[CCI_1]` o `[CUENTA_1]`. También
  algunas con el número escrito tal cual: el servidor lo enmascara.
- Incluir casos difíciles: "¿cuánto cobran por transferir?" (es informativa), "desbloquea mi
  tarjeta" (no es bloqueo), dos pedidos en un mensaje, preguntas ambiguas.
- Los datos personales que se usen deben ser **inventados**.

## Antes de entregarlo: validar el formato

Desde `backend/` con el entorno virtual activo:

```powershell
python ..\qa\validar_dataset.py ..\qa\dataset\consultas_prueba_v3.jsonl
```

Revisa JSON, campos, intenciones válidas, ids y consultas repetidas, copias del set de desarrollo,
marcadores mal escritos y la distribución (700, ~80 % críticas). **No** usa el clasificador ni
muestra aciertos, así el set sigue siendo independiente. Debe terminar en `LISTO para entregar`.

## Cómo medir (PowerShell, desde `backend/` con el entorno virtual activo)

```powershell
python ..\qa\evaluar_intenciones.py ..\qa\dataset\consultas_desarrollo.jsonl
python ..\qa\evaluar_intenciones.py ..\qa\dataset\consultas_prueba_v3.jsonl --llm ollama --guardar
```

Hasta la capa 6 el evaluador usa `LLMFalso`: lo que las reglas no deciden se deriva. Con Ollama
(capa 6) se medirá también el respaldo del modelo.
