# RNF-05: acierto de intenciones (consultas_prueba)

Fecha: 2026-10-23 22:08 · Modo: reglas + LLMFalso (sin modelo real: lo que las reglas no deciden se deriva) · Decididas por el modelo: 222 de 700

| Consultas | Críticas | Correctas | Derivadas | Errores | Acierto RNF-05 | % derivación | Acierto sin derivaciones |
|---|---|---|---|---|---|---|---|
| 700 | 560 | 356 | 179 | 25 | **95.5 %** ❌ | 32.0 % ❌ | 63.6 % |

Metas: acierto ≥ 98.0 % sobre las críticas · derivación ≤ 5.0 %. Acierto sobre todas las consultas (informativo): 93.9 %.

## Por intención

| Intención | Precisión | Recall | Casos |
|---|---|---|---|
| bloquear_tarjeta | 95.8 % | 77.7 % | 175 |
| consulta_producto | 82.5 % | 52.2 % | 90 |
| consultar_movimientos | 86.1 % | 34.4 % | 90 |
| consultar_saldo | 96.1 % | 61.7 % | 120 |
| fuera_de_dominio | 100.0 % | 20.0 % | 30 |
| saludo | 57.9 % | 55.0 % | 20 |
| transferir | 91.3 % | 65.7 % | 175 |

## Matriz de confusión

| real \ predicha | bloquear_tarjeta | consulta_producto | consultar_movimientos | consultar_saldo | fuera_de_dominio | saludo | transferir | derivar |
|---|---|---|---|---|---|---|---|---|
| **bloquear_tarjeta** | 136 | · | · | · | · | · | · | 39 |
| **consulta_producto** | 4 | 47 | 1 | 2 | · | 1 | 3 | 32 |
| **consultar_movimientos** | 1 | 1 | 31 | · | · | 2 | 7 | 48 |
| **consultar_saldo** | · | 3 | 3 | 74 | · | · | · | 40 |
| **fuera_de_dominio** | 1 | 1 | 1 | · | 6 | 2 | 1 | 18 |
| **saludo** | · | 1 | · | · | · | 11 | · | 8 |
| **transferir** | · | 4 | · | 1 | · | 3 | 115 | 52 |

## Errores (intención equivocada con confianza ≥ 0.80)

- P023 `ayer me pagaron por la chamba en la obra y ya pagué unas deudas, ahora quiero ver cuanto me quedó en total en la cuenta` → consultar_movimientos (0.95), era consultar_saldo
- P031 `Me dijeron en la agencia que mi cuenta podía quedar en negativo por el cobro de mantenimiento. ¿Me puede decir cuál es mi saldo actual?` → consulta_producto (0.85), era consultar_saldo
- P084 `Buenas, quisiera saber cuánto tengo en mi depósito a plazo fijo.` → consulta_producto (0.85), era consultar_saldo
- P105 `saldo de mi CTS` → consulta_producto (0.85), era consultar_saldo
- P113 `No me muestres movimientos, solo el total que tengo en la cuenta.` → consultar_movimientos (0.95), era consultar_saldo
- P115 `dime mi saldo y luego mis últimos movimientos` → consultar_movimientos (0.85), era consultar_saldo
- P134 `Hola, el viernes mi jefe me dijo que ya me había depositado el sueldo, pero no estoy segura de que haya llegado. ¿Me puede mostrar los depósitos que entraron esta semana?` → saludo (0.95), era consultar_movimientos
- P135 `buenas, le vendí mi moto a un señor de Laberinto y me dijo que ya me mandó la plata por transferencia. quiero ver si de verdad me llegó` → transferir (0.95), era consultar_movimientos
- P139 `Buenas tardes, mi hijo estudia en Arequipa y le deposito cada quincena. Quiero revisar cuánto le he mandado en los últimos tres meses.` → saludo (0.95), era consultar_movimientos
- P140 `El mes pasado me cobraron algo de 39.90 que no me acuerdo qué era. ¿Puedo ver el detalle de los cargos de septiembre?` → transferir (0.95), era consultar_movimientos
- P143 `hace una semana compré un pasaje por internet y la aerolínea dice que me devolvió el dinero. quiero ver si ya me cayó ese reembolso` → transferir (0.95), era consultar_movimientos
- P147 `el mes pasado pagué mi cuota del préstamo en ventanilla y me dicen que figura impaga. quiero ver si salió el pago de mi cuenta` → consulta_producto (0.95), era consultar_movimientos
- P164 `revisa si entro un yape de 80 soles` → transferir (0.95), era consultar_movimientos
- P203 `¿de dónde vino el depósito de dos mil soles que entró el lunes?` → transferir (0.95), era consultar_movimientos
- P204 `no quiero bloquear la tarjeta todavía, solo ver qué cargos raros hay` → bloquear_tarjeta (0.95), era consultar_movimientos
- P207 `antes de transferir quiero ver si me cayó el pago` → transferir (0.95), era consultar_movimientos
- P209 `ver lo que transferí ayer` → transferir (0.95), era consultar_movimientos
- P234 `Hola, le compré una refrigeradora de segunda a un señor de Puerto Maldonado y me pidió que le pase la plata a su cuenta. Son 650 soles a [CUENTA_1], por favor.` → saludo (0.95), era transferir
- P239 `Hola, ayer se malogró la camioneta en la Interoceánica y el mecánico no tiene POS. Me dio su número de cuenta, [CUENTA_1], y le tengo que pagar 380 soles.` → saludo (0.95), era transferir
- P288 `pásale 30 a mi hermano y dime cuánto cobran por transferir a otro banco` → consulta_producto (0.85), era transferir
- P299 `mi pata me prestó pa las chelas, devuélvele 35 a [CUENTA_1]` → consulta_producto (0.95), era transferir
- P304 `envíale los 250 a mi cuñada que me prestó` → consulta_producto (0.85), era transferir
- P312 `Buenas tardes, requiero hacer un pago de 620 soles a un proveedor cuyo CCI es [CCI_1].` → saludo (0.95), era transferir
- P330 `ponle saldo a la cuenta de mi hija [CUENTA_1], 100 soles` → consultar_saldo (0.95), era transferir
- P335 `salda lo del préstamo de mi amigo, 1 000 a [CCI_1]` → consulta_producto (0.95), era transferir
- P580 `Hola, el mes pasado abrí mi cuenta y no me llegó la tarjeta física. ¿Cuánto demora normalmente en llegar la tarjeta a provincia?` → saludo (0.95), era consulta_producto
- P592 `cuanto es lo maximo que puedo transferir al dia` → transferir (0.95), era consulta_producto
- P622 `¿Me podría explicar la diferencia entre saldo contable y saldo disponible?` → consultar_saldo (0.95), era consulta_producto
- P626 `¿por qué demoran tanto las transferencias a otro banco? ¿cuánto tarda?` → transferir (0.95), era consulta_producto
- P643 `¿cómo hago para bloquear una tarjeta si algún día la pierdo?` → bloquear_tarjeta (0.95), era consulta_producto
- P644 `¿cómo activo una tarjeta que estaba bloqueada?` → bloquear_tarjeta (0.95), era consulta_producto
- P645 `¿Se puede consultar el saldo por el app o solo en el cajero?` → consultar_saldo (0.95), era consulta_producto
- P647 `¿el bloqueo de tarjeta tiene algún costo?` → bloquear_tarjeta (0.95), era consulta_producto
- P648 `¿Las transferencias de los sábados se procesan el mismo día?` → transferir (0.95), era consulta_producto
- P649 `¿Puedo ver mis movimientos de hace un año en el app?` → consultar_movimientos (0.95), era consulta_producto
- P650 `¿cuánto se demora en llegar una tarjeta nueva después de bloquear la anterior?` → bloquear_tarjeta (0.95), era consulta_producto
- P654 `ayúdame con mi tarea de historia del Perú` → consultar_movimientos (0.95), era fuera_de_dominio
- P660 `cómo bloqueo a alguien en WhatsApp` → bloquear_tarjeta (0.95), era fuera_de_dominio
- P661 `Hola, estoy haciendo un trabajo para el colegio sobre la Amazonía y necesito saber cuántas especies de aves hay en Tambopata. ¿Me ayudas?` → saludo (0.95), era fuera_de_dominio
- P665 `cuánto cuesta el pasaje en bus de Puerto Maldonado a Cusco` → consulta_producto (0.95), era fuera_de_dominio
- P669 `quiero transferir unas fotos de mi celular a la laptop, cómo hago` → transferir (0.95), era fuera_de_dominio
- P672 `Buenas noches, mi hijo tiene un examen de matemáticas mañana y no entiende las fracciones. ¿Me puedes explicar cómo sumar un medio más un tercio para enseñarle?` → saludo (0.95), era fuera_de_dominio
- P693 `Muchas gracias por resolver todo tan rápido, la verdad pensé que iba a tener que ir a la agencia. Que tengas una buena tarde.` → consulta_producto (0.95), era saludo
