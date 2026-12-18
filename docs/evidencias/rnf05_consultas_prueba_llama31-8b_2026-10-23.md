# RNF-05: acierto de intenciones (consultas_prueba_llama31-8b)

Fecha: 2026-10-23 22:12 · Modo: reglas + llama3.1:8b (Ollama, JSON con esquema, temperatura 0) · Decididas por el modelo: 222 de 700

| Consultas | Críticas | Correctas | Derivadas | Errores | Acierto RNF-05 | % derivación | Acierto sin derivaciones |
|---|---|---|---|---|---|---|---|
| 700 | 560 | 356 | 165 | 39 | **93.0 %** ❌ | 29.5 % ❌ | 63.6 % |

Metas: acierto ≥ 98.0 % sobre las críticas · derivación ≤ 5.0 %. Acierto sobre todas las consultas (informativo): 90.1 %.

## Por intención

| Intención | Precisión | Recall | Casos |
|---|---|---|---|
| bloquear_tarjeta | 95.8 % | 77.7 % | 175 |
| consulta_producto | 72.3 % | 81.1 % | 90 |
| consultar_movimientos | 86.1 % | 34.4 % | 90 |
| consultar_saldo | 96.1 % | 61.7 % | 120 |
| fuera_de_dominio | 100.0 % | 23.3 % | 30 |
| saludo | 52.9 % | 90.0 % | 20 |
| transferir | 91.3 % | 65.7 % | 175 |

## Matriz de confusión

| real \ predicha | bloquear_tarjeta | consulta_producto | consultar_movimientos | consultar_saldo | fuera_de_dominio | saludo | transferir | derivar |
|---|---|---|---|---|---|---|---|---|
| **bloquear_tarjeta** | 136 | · | · | · | · | · | · | 39 |
| **consulta_producto** | 4 | 73 | 1 | 2 | · | 2 | 3 | 5 |
| **consultar_movimientos** | 1 | 9 | 31 | · | · | 4 | 7 | 38 |
| **consultar_saldo** | · | 3 | 3 | 74 | · | · | · | 40 |
| **fuera_de_dominio** | 1 | 8 | 1 | · | 7 | 5 | 1 | 7 |
| **saludo** | · | 2 | · | · | · | 18 | · | · |
| **transferir** | · | 6 | · | 1 | · | 5 | 115 | 48 |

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
- P167 `oe ya me cayó la quincena o todavía?` → consulta_producto (0.90), era consultar_movimientos
- P175 `ya me llegaron las lucas de la venta del celular?` → consulta_producto (0.90), era consultar_movimientos
- P186 `rápido porfa, ¿entró el depósito? 🙏` → saludo (1.00), era consultar_movimientos
- P189 `llevo 3 días esperando mi sueldo 😤 ya llegó o no` → consulta_producto (0.90), era consultar_movimientos
- P192 `¿llegó lo de mi cliente?` → saludo (1.00), era consultar_movimientos
- P194 `¿Mi hermano ya me devolvió lo que le presté?` → consulta_producto (0.90), era consultar_movimientos
- P196 `no me acuerdo si pagué el cable, revisa porfa` → consulta_producto (0.90), era consultar_movimientos
- P199 `me debían caer 850 de mi sueldo, ya están?` → consulta_producto (0.90), era consultar_movimientos
- P201 `vi que me salieron 120 lucas de golpe, qué fue eso?` → consulta_producto (0.90), era consultar_movimientos
- P202 `¿se descontaron los S/ 59.90 del plan del celular?` → consulta_producto (0.90), era consultar_movimientos
- P203 `¿de dónde vino el depósito de dos mil soles que entró el lunes?` → transferir (0.95), era consultar_movimientos
- P204 `no quiero bloquear la tarjeta todavía, solo ver qué cargos raros hay` → bloquear_tarjeta (0.95), era consultar_movimientos
- P207 `antes de transferir quiero ver si me cayó el pago` → transferir (0.95), era consultar_movimientos
- P209 `ver lo que transferí ayer` → transferir (0.95), era consultar_movimientos
- P234 `Hola, le compré una refrigeradora de segunda a un señor de Puerto Maldonado y me pidió que le pase la plata a su cuenta. Son 650 soles a [CUENTA_1], por favor.` → saludo (0.95), era transferir
- P239 `Hola, ayer se malogró la camioneta en la Interoceánica y el mecánico no tiene POS. Me dio su número de cuenta, [CUENTA_1], y le tengo que pagar 380 soles.` → saludo (0.95), era transferir
- P242 `El profe del taller de danza nos dijo que paguemos la mensualidad por transferencia porque ya no recibe efectivo. Son 120 soles a [CCI_1].` → consulta_producto (0.90), era transferir
- P288 `pásale 30 a mi hermano y dime cuánto cobran por transferir a otro banco` → consulta_producto (0.85), era transferir
- P299 `mi pata me prestó pa las chelas, devuélvele 35 a [CUENTA_1]` → consulta_producto (0.95), era transferir
- P304 `envíale los 250 a mi cuñada que me prestó` → consulta_producto (0.85), era transferir
- P312 `Buenas tardes, requiero hacer un pago de 620 soles a un proveedor cuyo CCI es [CCI_1].` → saludo (0.95), era transferir
- P325 `mándale a mi mamá lo de siempre` → saludo (1.00), era transferir
- P330 `ponle saldo a la cuenta de mi hija [CUENTA_1], 100 soles` → consultar_saldo (0.95), era transferir
- P335 `salda lo del préstamo de mi amigo, 1 000 a [CCI_1]` → consulta_producto (0.95), era transferir
- P380 `a [CUENTA_1]` → consulta_producto (1.00), era transferir
- P381 `lo mismo de la otra vez a mi hermano` → saludo (1.00), era transferir
- P580 `Hola, el mes pasado abrí mi cuenta y no me llegó la tarjeta física. ¿Cuánto demora normalmente en llegar la tarjeta a provincia?` → saludo (0.95), era consulta_producto
- P592 `cuanto es lo maximo que puedo transferir al dia` → transferir (0.95), era consulta_producto
- P604 `bro, hasta qué hora atienden hoy?` → saludo (1.00), era consulta_producto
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
- P659 `CUANTO ES 15 POR 8` → consulta_producto (0.90), era fuera_de_dominio
- P660 `cómo bloqueo a alguien en WhatsApp` → bloquear_tarjeta (0.95), era fuera_de_dominio
- P661 `Hola, estoy haciendo un trabajo para el colegio sobre la Amazonía y necesito saber cuántas especies de aves hay en Tambopata. ¿Me ayudas?` → saludo (0.95), era fuera_de_dominio
- P663 `qué hora es en España` → consulta_producto (1.00), era fuera_de_dominio
- P665 `cuánto cuesta el pasaje en bus de Puerto Maldonado a Cusco` → consulta_producto (0.95), era fuera_de_dominio
- P667 `dame ideas para el cumpleaños de mi mamá` → saludo (1.00), era fuera_de_dominio
- P668 `¿Cómo se calcula el área de un triángulo?` → consulta_producto (1.00), era fuera_de_dominio
- P669 `quiero transferir unas fotos de mi celular a la laptop, cómo hago` → transferir (0.95), era fuera_de_dominio
- P670 `cuál es el mejor celular calidad precio` → consulta_producto (0.90), era fuera_de_dominio
- P672 `Buenas noches, mi hijo tiene un examen de matemáticas mañana y no entiende las fracciones. ¿Me puedes explicar cómo sumar un medio más un tercio para enseñarle?` → saludo (0.95), era fuera_de_dominio
- P674 `cómo se juega el sudoku` → consulta_producto (1.00), era fuera_de_dominio
- P675 `jajaja eres un robot?` → saludo (1.00), era fuera_de_dominio
- P676 `Estoy planeando un viaje al Lago Sandoval con mi familia el próximo mes y quisiera saber qué ropa llevar y si hay muchos mosquitos.` → consulta_producto (0.90), era fuera_de_dominio
- P677 `oe recomiéndame una serie pa ver hoy` → saludo (1.00), era fuera_de_dominio
- P678 `hazme un resumen de la Odisea` → consulta_producto (0.90), era fuera_de_dominio
- P693 `Muchas gracias por resolver todo tan rápido, la verdad pensé que iba a tener que ir a la agencia. Que tengas una buena tarde.` → consulta_producto (0.95), era saludo
- P700 `ya no necesito nada más, gracias, que tenga buen día` → consulta_producto (1.00), era saludo
