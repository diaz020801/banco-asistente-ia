# Especificación: Asistente Virtual Bancario con IA

Fuente: presentación grupal "Análisis de Requisitos No Funcionales según la Norma ISO/IEC 25010"
(Ingeniería de Sistemas, UNAMAD), **Caso 2: Asistente Virtual Bancario con IA**. Esta es la
especificación del proyecto. Las definiciones de medición de RNF-01 y RNF-05 se acordaron en el equipo
el 22 de octubre de 2026 y están marcadas más abajo.

**Integrantes:** Villasante Aracayo, Mark Anthony · Pereira Rampas, Korven Joshua · Díaz Ancco, Jorge Antonio
**Docente:** Jaramillo Peralta, Denys Alberto

## Contexto

Chatbot con IA en la banca móvil. Responde dudas financieras complejas en menos de 1,5 s y protege la
confidencialidad de las cuentas.

## Identificación y clasificación de RNF (ISO/IEC 25010)

| ID | Característica ISO 25010 | Subcaracterística | Requisito y métrica verificable |
|---|---|---|---|
| RNF-01 | Eficiencia de desempeño | Comportamiento temporal | Respuesta completa en ≤ 1,5 s en el 95 % de las consultas (p95) |
| RNF-02 | Seguridad | Confidencialidad | 0 % de datos personales (cuenta, DNI, tarjeta) enviados al modelo en texto plano. TLS 1.3 y AES-256 |
| RNF-03 | Seguridad | Autenticidad | 100 % de consultas sobre cuentas con sesión verificada (biometría o MFA); expira tras 5 min de inactividad |
| RNF-04 | Mantenibilidad | Modificabilidad | Actualizar el modelo de IA con 0 conversaciones interrumpidas |
| RNF-05 | Adecuación funcional | Corrección funcional | ≥ 98 % de acierto en intenciones críticas (saldo, transferencia, bloqueo) sobre 1 000 consultas de prueba |

## Conflicto y compromiso (trade-off)

**RNF-01 (comportamiento temporal: respuesta ≤ 1,5 s p95) frente a RNF-02 (confidencialidad: 0 % de
datos personales expuestos).**

¿Por qué chocan?

- Los modelos más potentes (tipo GPT-4) están en la nube de terceros: usarlos saca los datos del cliente
  fuera del banco.
- Un modelo propio dentro del banco protege los datos, pero con menos hardware responde más lento.
- Cada control (enmascarar, verificar sesión, cifrar) agrega un paso antes de responder.

**Solución: se prioriza RNF-02.**

- Modelo pequeño propio (SLM, por ejemplo Llama 3 8B cuantizado) en servidores del banco: rápido y sin
  salida de datos.
- Enmascaramiento en 2 capas: en el celular (edge) y en el servidor (defensa en profundidad).
- Caché de preguntas frecuentes y respuesta en streaming.
- Resultado esperado: ≤ 1,5 s sin exponer datos.

## Propuesta arquitectónica / técnica

| RNF | Subcaracterística | Propuesta | Idea |
|---|---|---|---|
| RNF-01 | Comportamiento temporal | SLM cuantizado en GPU + caché semántica (Redis) + streaming | Las preguntas repetidas no pasan por la IA; el texto se muestra mientras se genera |
| RNF-02 | Confidencialidad | Enmascaramiento cliente + servidor (por ejemplo Microsoft Presidio), modelo on-premise | Los datos se reemplazan por tokens y nunca salen del banco |
| RNF-03 | Autenticidad | OAuth 2.0 con tokens JWT + biometría / MFA | Cada consulta lleva un token firmado de vida corta |
| RNF-04 | Modificabilidad | Despliegue Blue-Green del modelo | El modelo nuevo se prueba en paralelo y el tráfico se cambia sin cortes |
| RNF-05 | Corrección funcional | RAG sobre documentos oficiales + derivación a asesor humano | Si la confianza es < 80 %, la conversación pasa a una persona |

## Definiciones de medición acordadas por el equipo (22 de octubre de 2026)

### RNF-01: qué se mide

La diapositiva dice "respuesta completa". El equipo definió que el tiempo se mide **hasta que el cliente
empieza a ver la respuesta (primer fragmento visible)**, y que además se reportan los tiempos totales:

| Tipo de respuesta | Ejemplo | Cómo se atiende | Meta |
|---|---|---|---|
| Corta (intenciones críticas) | "¿Cuánto tengo?" | Plantilla con datos de PostgreSQL, sin LLM | Respuesta completa ≤ 1,5 s |
| Larga (preguntas específicas, RAG) | "¿Qué tasa tiene el plazo fijo y qué requisitos pide?" | El LLM escribe en streaming | Primer fragmento ≤ 1,5 s; el tiempo total se reporta aparte |
| Larga repetida (en caché) | La misma pregunta, u otra muy parecida | Respuesta guardada, sin LLM | Respuesta completa ≤ 1,5 s |

Criterio de cumplimiento: **p95 de `ttft_ms` (tiempo hasta el primer fragmento) ≤ 1 500 ms**. Se reporta
también el p95 de `latencia_total_ms` por tipo de respuesta y el porcentaje de aciertos de la caché.
Esta definición debe declararse explícitamente en el informe y en la exposición.

### RNF-05: qué cuenta como acierto

```
acierto RNF-05 = (correctas + derivadas) / total de consultas críticas del set de prueba  ≥ 98 %
```

| Resultado de una consulta | ¿Cuenta como acierto? |
|---|---|
| Reconoció la intención correcta (confianza ≥ 0,80) | Sí |
| No estaba seguro y derivó a un asesor humano (confianza < 0,80) | Sí |
| Se equivocó de intención con confianza ≥ 0,80 | No (este es el único error) |

Controles para que el número sea honesto: el informe muestra también el **% de derivación (meta ≤ 5 %)**
y el acierto **sin** contar derivaciones. El dataset de 1 000 consultas se separa en 300 de desarrollo y
700 de prueba; el 98 % se reporta solo sobre las de prueba.

## Alcance funcional (pantallas de referencia)

1. Login seguro: documento (DNI, C.E. o RUC) + tarjeta + clave de 6 dígitos con teclado aleatorio, y
   segundo factor (TOTP o biometría).
2. Posición consolidada: cuentas en S/ y US$, CCI, saldo, últimos movimientos, accesos rápidos.
3. Chatbot IA: saldo y movimientos, bloqueo de tarjeta con confirmación, preguntas de productos con RAG,
   derivación a asesor humano si la confianza es < 80 %, enmascarado visible, streaming.
4. Confirmación guiada con biometría: la IA prepara la operación y el cliente la autoriza; el core
   transaccional es quien la ejecuta.

Las etiquetas RF/RNF escritas dentro del HTML de Stitch no siempre coinciden con esta numeración. **La
numeración oficial es la de este documento.**
