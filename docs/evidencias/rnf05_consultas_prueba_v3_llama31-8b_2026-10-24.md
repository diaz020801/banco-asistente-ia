# RNF-05: acierto de intenciones (consultas_prueba_v3_llama31-8b)

Fecha: 2026-10-24 01:31 · Modo: reglas + llama3.1:8b (Ollama, JSON con esquema, temperatura 0) · Decididas por el modelo: 117 de 700

| Consultas | Críticas | Correctas | Derivadas | Errores | Acierto RNF-05 | % derivación | Acierto sin derivaciones |
|---|---|---|---|---|---|---|---|
| 700 | 560 | 470 | 64 | 26 | **95.4 %** ❌ | 11.4 % ❌ | 83.9 % |

Metas: acierto ≥ 98.0 % sobre las críticas · derivación ≤ 5.0 %. Acierto sobre todas las consultas (informativo): 93.0 %.

## Por intención

| Intención | Precisión | Recall | Casos |
|---|---|---|---|
| bloquear_tarjeta | 97.9 % | 81.7 % | 175 |
| consulta_producto | 76.5 % | 83.3 % | 90 |
| consultar_movimientos | 87.1 % | 82.2 % | 90 |
| consultar_saldo | 98.9 % | 73.3 % | 120 |
| fuera_de_dominio | 72.7 % | 26.7 % | 30 |
| saludo | 89.5 % | 85.0 % | 20 |
| transferir | 96.5 % | 94.3 % | 175 |

## Matriz de confusión

| real \ predicha | bloquear_tarjeta | consulta_producto | consultar_movimientos | consultar_saldo | fuera_de_dominio | saludo | transferir | derivar |
|---|---|---|---|---|---|---|---|---|
| **bloquear_tarjeta** | 143 | 1 | 5 | · | · | · | · | 26 |
| **consulta_producto** | 3 | 75 | 2 | · | · | · | 5 | 5 |
| **consultar_movimientos** | · | 5 | 74 | · | · | · | 1 | 10 |
| **consultar_saldo** | · | 5 | 3 | 88 | 3 | · | · | 21 |
| **fuera_de_dominio** | · | 11 | 1 | · | 8 | 1 | · | 9 |
| **saludo** | · | · | · | · | · | 17 | · | 3 |
| **transferir** | · | 1 | · | 1 | · | 1 | 165 | 7 |

## Errores (intención equivocada con confianza ≥ 0.80)

- W013 `hola, estoy en la farmacia comprando las pastillas de mi mamá y la receta sale 186 soles, antes de pasar la tarjeta quiero saber cuanto tengo` → fuera_de_dominio (0.95), era consultar_saldo
- W046 `ya pague el alquiler y la luz, ahora dime con q plata me kede en la cta` → consultar_movimientos (0.95), era consultar_saldo
- W056 `oe ya me gasté todo o queda algo?` → consultar_movimientos (0.95), era consultar_saldo
- W066 `pucha, ¿cuánto me dejaron las compras?` → consultar_movimientos (0.95), era consultar_saldo
- W080 `Quisiera, si es tan amable, saber mi saldo antes de ir a la agencia.` → consulta_producto (0.85), era consultar_saldo
- W083 `¡¿por qué no me dicen mi saldo?! 😡` → consulta_producto (0.95), era consultar_saldo
- W091 `¿me da para pagar la mensualidad del gimnasio?` → consulta_producto (0.90), era consultar_saldo
- W092 `¿puedo darme el lujo de comprar una tele?` → fuera_de_dominio (0.90), era consultar_saldo
- W097 `¿hay plata para la cuota del préstamo?` → consulta_producto (0.85), era consultar_saldo
- W098 `¿cómo estoy de plata?` → consulta_producto (0.95), era consultar_saldo
- W101 `¿me queda para el pasaje a Cusco?` → fuera_de_dominio (0.95), era consultar_saldo
- W160 `MOSTRAR TRANSFERENCIAS RECIBIDAS` → transferir (0.95), era consultar_movimientos
- W188 `😤 quiero saber qué es ese descuento de ayer` → consulta_producto (0.90), era consultar_movimientos
- W191 `¿ya me reembolsaron?` → consulta_producto (0.90), era consultar_movimientos
- W192 `¿a qué hora me cayó el sueldo?` → consulta_producto (0.95), era consultar_movimientos
- W197 `¿cuándo me depositaron por última vez?` → consulta_producto (0.95), era consultar_movimientos
- W202 `¿se descontaron los 120 del seguro?` → consulta_producto (0.85), era consultar_movimientos
- W220 `pasar a ahorros` → consulta_producto (1.00), era transferir
- W221 `giro a mi mamá` → saludo (1.00), era transferir
- W248 `El pintor terminó de pintar la fachada de mi casa y le falta cobrar el saldo de 380 soles. Su cuenta es [CUENTA_1].` → consultar_saldo (0.95), era transferir
- W396 `cargos desconocidos` → consultar_movimientos (0.95), era bloquear_tarjeta
- W443 `se me cayo la billetera en el taxi` → consultar_movimientos (0.95), era bloquear_tarjeta
- W452 `me hicieron una compra x internet q no fui yo` → consultar_movimientos (0.95), era bloquear_tarjeta
- W521 `‼️ aparecen consumos que jamás hice, ciérrenla` → consultar_movimientos (0.95), era bloquear_tarjeta
- W530 `rechacen todas las compras de mi tarjeta` → consultar_movimientos (0.95), era bloquear_tarjeta
- W540 `corten la adicional de mi esposo` → consulta_producto (1.00), era bloquear_tarjeta
- W579 `Trabajo en Brasil y quiero mandar plata a mi familia en Perú cada mes. ¿Cómo funciona recibir dinero del extranjero en su banco?` → transferir (0.95), era consulta_producto
- W586 `Estoy terminando la universidad y quiero mi primera tarjeta de crédito. ¿Me la dan sin tener historial crediticio?` → consultar_movimientos (0.95), era consulta_producto
- W597 `como cancelo mi tarjeta de credito sin deudas` → bloquear_tarjeta (0.95), era consulta_producto
- W603 `q es una transferencia diferida` → transferir (0.95), era consulta_producto
- W615 `oe ¿el app cobra por transferir?` → transferir (0.95), era consulta_producto
- W626 `¿Podría indicarme el costo de emisión de un estado de cuenta físico?` → consultar_movimientos (0.95), era consulta_producto
- W639 `¿cobran algo por depositar 2,000 soles en ventanilla?` → transferir (0.95), era consulta_producto
- W642 `si algún día bloqueo la tarjeta, ¿me cobran la nueva?` → bloquear_tarjeta (0.95), era consulta_producto
- W649 `¿el banco devuelve la plata si me roban la tarjeta?` → bloquear_tarjeta (0.95), era consulta_producto
- W650 `¿cuántas transferencias puedo hacer en un día?` → transferir (0.95), era consulta_producto
- W655 `qué es la inteligencia artificial` → consulta_producto (1.00), era fuera_de_dominio
- W656 `cómo se prepara un juane de gallina` → consulta_producto (0.95), era fuera_de_dominio
- W659 `CUANTO ES 17 X 23` → consulta_producto (1.00), era fuera_de_dominio
- W660 `cómo bloqueo los anuncios en mi celular` → consulta_producto (0.95), era fuera_de_dominio
- W663 `¿cuánto debe el Perú de deuda externa?` → consulta_producto (0.90), era fuera_de_dominio
- W666 `en qué año llegó Colón a América` → consultar_movimientos (0.95), era fuera_de_dominio
- W667 `cómo se dice te quiero en inglés` → consulta_producto (0.95), era fuera_de_dominio
- W669 `recomiéndame un anime` → saludo (1.00), era fuera_de_dominio
- W671 `quién escribió Cien años de soledad` → consulta_producto (1.00), era fuera_de_dominio
- W672 `Mi sobrino tiene que exponer sobre la deforestación en Madre de Dios. ¿Qué ideas le doy para su presentación?` → consulta_producto (0.90), era fuera_de_dominio
- W673 `¿Cómo convierto un Word a PDF?` → consulta_producto (0.95), era fuera_de_dominio
- W676 `cuál es mi signo si nací en marzo` → consulta_producto (1.00), era fuera_de_dominio
- W680 `cómo hago que mi wifi vaya más rápido` → consulta_producto (0.95), era fuera_de_dominio
