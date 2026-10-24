# RNF-05: acierto de intenciones (consultas_prueba_v2_llama31-8b)

Fecha: 2026-10-23 23:45 · Modo: reglas + llama3.1:8b (Ollama, JSON con esquema, temperatura 0) · Decididas por el modelo: 113 de 700

| Consultas | Críticas | Correctas | Derivadas | Errores | Acierto RNF-05 | % derivación | Acierto sin derivaciones |
|---|---|---|---|---|---|---|---|
| 700 | 560 | 469 | 63 | 28 | **95.0 %** ❌ | 11.2 % ❌ | 83.8 % |

Metas: acierto ≥ 98.0 % sobre las críticas · derivación ≤ 5.0 %. Acierto sobre todas las consultas (informativo): 92.9 %.

## Por intención

| Intención | Precisión | Recall | Casos |
|---|---|---|---|
| bloquear_tarjeta | 97.2 % | 78.3 % | 175 |
| consulta_producto | 79.8 % | 87.8 % | 90 |
| consultar_movimientos | 85.7 % | 86.7 % | 90 |
| consultar_saldo | 97.8 % | 74.2 % | 120 |
| fuera_de_dominio | 91.7 % | 36.7 % | 30 |
| saludo | 84.2 % | 80.0 % | 20 |
| transferir | 95.9 % | 94.3 % | 175 |

## Matriz de confusión

| real \ predicha | bloquear_tarjeta | consulta_producto | consultar_movimientos | consultar_saldo | fuera_de_dominio | saludo | transferir | derivar |
|---|---|---|---|---|---|---|---|---|
| **bloquear_tarjeta** | 137 | · | 7 | · | · | · | · | 31 |
| **consulta_producto** | 2 | 79 | 1 | 2 | · | · | 2 | 4 |
| **consultar_movimientos** | 1 | 3 | 78 | · | · | 1 | 2 | 5 |
| **consultar_saldo** | · | 5 | 4 | 89 | · | · | 3 | 19 |
| **fuera_de_dominio** | 1 | 11 | · | · | 11 | 2 | · | 5 |
| **saludo** | · | 1 | · | · | · | 16 | · | 3 |
| **transferir** | · | · | 1 | · | 1 | · | 165 | 8 |

## Errores (intención equivocada con confianza ≥ 0.80)

- V019 `Mi hijo quiere que le compre una bicicleta para ir al colegio y vi una de 520 soles. ¿Tengo eso en mi cuenta de ahorros o todavía no?` → consultar_movimientos (0.95), era consultar_saldo
- V030 `Señor, estoy en la cola de la municipalidad para pagar un trámite y quiero saber si en mi cuenta tengo lo suficiente para retirar 150.` → transferir (0.95), era consultar_saldo
- V044 `cuanto ai en mi cuenta de la cts` → consulta_producto (0.85), era consultar_saldo
- V054 `habla, tengo pa la cuota o no?` → consulta_producto (0.90), era consultar_saldo
- V063 `oe tengo pa pagar el cuarto?` → consulta_producto (0.90), era consultar_saldo
- V076 `Buenos días, quisiera verificar el saldo de mi cuenta CTS.` → consulta_producto (0.85), era consultar_saldo
- V091 `¿llego a fin de mes con lo que tengo?` → consultar_movimientos (0.95), era consultar_saldo
- V092 `¿puedo pagar 90 soles de internet con lo que hay en mi cuenta?` → transferir (0.95), era consultar_saldo
- V100 `¿ya junté los 2 mil que necesito?` → consulta_producto (0.90), era consultar_saldo
- V101 `¿qué tanto dinero me quedó?` → consultar_movimientos (0.95), era consultar_saldo
- V111 `olvídate de los movimientos, dame el total` → consultar_movimientos (0.95), era consultar_saldo
- V119 `no quiero transferir aún, primero dime qué tengo` → transferir (0.95), era consultar_saldo
- V141 `buenas noches, el banco me descontó algo que dice COM MANT y no entiendo, me puede mostrar los últimos descuentos de mi cuenta?` → consulta_producto (0.95), era consultar_movimientos
- V155 `ver transferencias q me hicieron` → transferir (0.95), era consultar_movimientos
- V170 `ya me pasaron lo de la junta?` → saludo (1.00), era consultar_movimientos
- V189 `¿mi jefe ya cumplió con pagarme?` → consulta_producto (0.90), era consultar_movimientos
- V191 `¿se pagó el recibo del cable este mes?` → consulta_producto (0.90), era consultar_movimientos
- V201 `busca un abono de 75 lucas de ayer` → transferir (0.95), era consultar_movimientos
- V204 `muéstrame qué compraron con mi tarjeta y después la bloqueas` → bloquear_tarjeta (0.95), era consultar_movimientos
- V244 `Mi enamorada está de cumpleaños y está en Arequipa estudiando. Quiero mandarle 150 soles para que se compre algo bonito, su cuenta es [CUENTA_1].` → consultar_movimientos (0.95), era transferir
- V248 `Mi hijo juega en un equipo de fútbol y tienen campeonato en Cusco. El entrenador pide 120 soles para el pasaje, cuenta [CUENTA_1].` → fuera_de_dominio (0.95), era transferir
- V411 `Estaba pescando en la cocha y se me cayó la billetera al agua. Ya no la voy a recuperar, así que bloqueen mi tarjeta.` → consultar_movimientos (0.85), era bloquear_tarjeta
- V440 `la tarjeta se salio d mi bolsillo en la moto` → consultar_movimientos (0.95), era bloquear_tarjeta
- V448 `salen cobros en dolares de paginas q no conosco` → consultar_movimientos (0.95), era bloquear_tarjeta
- V461 `la tarjeta se me cayo en el mototaxi` → consultar_movimientos (0.95), era bloquear_tarjeta
- V466 `me aparecen cargos de una app q no uso` → consultar_movimientos (0.95), era bloquear_tarjeta
- V479 `bro, alguien hace compras con mi plástico, ciérralo` → consultar_movimientos (0.95), era bloquear_tarjeta
- V525 `no quiero que nadie compre con mi tarjeta` → consultar_movimientos (0.95), era bloquear_tarjeta
- V584 `Mi hijo empieza la universidad y quiero abrirle una cuenta para mandarle su mensualidad. ¿Desde qué edad se puede tener cuenta propia?` → transferir (0.95), era consulta_producto
- V635 `¿sirve mi tarjeta para pagar suscripciones en dólares?` → transferir (0.95), era consulta_producto
- V636 `¿cuántos días tengo para reclamar un cargo?` → consultar_saldo (0.95), era consulta_producto
- V642 `¿qué hago si algún día me roban la tarjeta?` → bloquear_tarjeta (0.95), era consulta_producto
- V643 `se me bloqueó la tarjeta por la clave, ¿qué hago para que vuelva a funcionar?` → bloquear_tarjeta (0.95), era consulta_producto
- V649 `¿el estado de cuenta llega al correo o hay que pedirlo?` → consultar_movimientos (0.95), era consulta_producto
- V650 `¿qué requisitos tiene la cuenta en dólares? y de paso dime mi saldo` → consultar_saldo (0.95), era consulta_producto
- V653 `cuéntame algo chistoso de loros` → saludo (1.00), era fuera_de_dominio
- V655 `qué significa la palabra ubérrimo` → consulta_producto (0.90), era fuera_de_dominio
- V659 `CUANTO ES 250 ENTRE 5` → consulta_producto (0.90), era fuera_de_dominio
- V660 `cómo bloqueo una página web en la compu de mis hijos` → consulta_producto (0.95), era fuera_de_dominio
- V661 `hay bloqueo en la carretera Interoceánica hoy?` → bloquear_tarjeta (0.95), era fuera_de_dominio
- V663 `cuánto saldo tiene mi chip, cómo lo veo` → consulta_producto (0.95), era fuera_de_dominio
- V666 `diferencia horaria entre Perú y Japón` → consulta_producto (0.85), era fuera_de_dominio
- V667 `cómo se dice gracias en quechua` → consulta_producto (0.95), era fuera_de_dominio
- V668 `cuánto cuesta un kilo de pollo en el mercado` → consulta_producto (0.95), era fuera_de_dominio
- V669 `qué series nuevas hay` → consulta_producto (1.00), era fuera_de_dominio
- V671 `quién fue Túpac Amaru` → consulta_producto (1.00), era fuera_de_dominio
- V673 `¿Cómo hago una tabla en Excel?` → consulta_producto (0.95), era fuera_de_dominio
- V674 `oye, ¿tú tienes sentimientos?` → saludo (1.00), era fuera_de_dominio
- V680 `cómo hago para que mi celular no se caliente` → consulta_producto (0.95), era fuera_de_dominio
- V686 `buenas tardes, ¿cómo le va?` → consulta_producto (0.95), era saludo
