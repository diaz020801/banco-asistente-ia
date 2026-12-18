# Guía del backend para el frontend (React + Capacitor)

Todo lo que la app necesita del backend, sacado del código (`backend/app`). El detalle de cada
campo está en `https://localhost:8443/docs` (Swagger) con la pila levantada. Contrato: sección 9 de
`CONTENIDO_BACKEND_BANCO.md`.

## 1. Cómo llegar al backend

| Entorno | URL base | Cómo |
|---|---|---|
| Navegador (Vite, `npm run dev`) | `https://localhost:8443/api/v1` | `docker compose -f infra/docker-compose.yml up -d --build` |
| Celular por USB (demo) | `https://localhost:8443/api/v1` | `adb reverse tcp:8443 tcp:8443` (lo hace `infra\demo.ps1`) |

- Solo **HTTPS con TLS 1.3** (Caddy). No hay HTTP: el backend no publica puerto.
- CORS permitido: `http://localhost:5173`, `https://localhost` (origen de Capacitor en Android) y
  `https://localhost:8443`.
- El certificado lo firma la **CA local de Caddy**. El navegador y el APK deben confiar en ella (ver
  sección 7).

## 2. Login (RNF-03): teclado aleatorio + MFA

```
GET  /auth/teclado                     → { id_teclado, digitos: [7,2,9,0,...] }   (orden aleatorio)
POST /auth/login                       → { token_mfa, metodos_mfa, requiere_enrolar_totp, expira_en_s }
     { tipo_documento: "DNI"|"CE"|"RUC", documento: "45678912", numero_tarjeta: "4557...",
       id_teclado, posiciones: [3,0,5,1] }
```

- **`posiciones` son los índices que tocó el cliente en el teclado, no los dígitos.** Si el teclado
  mostró `[7,2,9,0,...]` y la clave empieza por 0, se envía la posición 3. La clave nunca viaja.
- Cada teclado sirve **una sola vez** y vence pronto (si no → **400**): pedir uno nuevo en cada
  intento.
- Clave errada → **401**. A la 3.ª, la cuenta se bloquea 30 min → **403** con la hora de
  desbloqueo en `detail`. Más de 5 intentos por minuto desde la misma IP → **429**.
- `token_mfa` solo sirve para el segundo factor. Va como `Authorization: Bearer <token_mfa>`.

Segundo factor (uno de los dos):

```
POST /auth/mfa/totp            Bearer token_mfa   { codigo: "123456" }            → TokenSalida
POST /auth/mfa/totp/enrolar    Bearer token_mfa                                     → { otpauth_uri, qr_png_base64 }
POST /auth/biometria/desafio   Bearer token_mfa   { id_dispositivo }               → { id_desafio, valor, expira_en }
POST /auth/biometria/verificar Bearer token_mfa   { id_desafio, firma }            → TokenSalida
```

`TokenSalida = { access_token, token_type: "bearer", expira_en_s, inactividad_max_s }`

- Si `requiere_enrolar_totp` es `true`: mostrar el QR (`qr_png_base64`) y luego pedir el código.
- **Sesión:** el `access_token` dura 15 min y **muere tras 5 min sin actividad** (Redis). Cualquier
  401 → volver al login. F-07: avisar al cliente antes de los 5 min y cerrar sesión con
  `POST /auth/logout` (204).

## 3. Huella del dispositivo

Registro (una vez, ya con sesión):

```
POST /auth/dispositivos   Bearer access_token   { nombre: "Moto G", codigo_totp: "123456" }
                          → 201 { id_dispositivo, clave_dispositivo_b64 }
```

- Guardar `clave_dispositivo_b64` en el **almacenamiento seguro de Android protegido por la
  huella** (Keystore / plugin de biometría de Capacitor). El servidor no la vuelve a mostrar.
- **Firmar un desafío** (después de que la huella libere la clave):
  `firma = hex(HMAC-SHA256(clave = base64decode(clave_dispositivo_b64), mensaje = valor en UTF-8))`
  (64 caracteres hexadecimales en minúscula).

```ts
async function firmar(claveB64: string, valor: string): Promise<string> {
  const clave = Uint8Array.from(atob(claveB64), (c) => c.charCodeAt(0));
  const k = await crypto.subtle.importKey('raw', clave, { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
  const sig = await crypto.subtle.sign('HMAC', k, new TextEncoder().encode(valor));
  return [...new Uint8Array(sig)].map((b) => b.toString(16).padStart(2, '0')).join('');
}
```

## 4. Cuentas, tarjetas y transferencias (todas con `Bearer access_token`)

```
GET  /cuentas                                → { nombres, cuentas: [{ id_cuenta, tipo, nombre, moneda, numero, cci, saldo }] }
GET  /cuentas/{id_cuenta}/movimientos        → [{ id_movimiento, tipo: cargo|abono, monto, descripcion, canal, saldo_resultante, fecha }]
GET  /tarjetas                               → [{ id_tarjeta, id_cuenta, ultimos4, estado }]
POST /tarjetas/{id_tarjeta}/bloqueo          { tipo: "bloqueo_temporal"|"bloqueada", step_up } → TarjetaSalida
GET  /transferencias/titular?cci=...         → { cci, titular }        (para mostrar a quién se transfiere)
POST /transferencias   X-Idempotency-Key: <uuid>
     { id_cuenta_origen, cci_destino | cuenta_destino, monto, moneda, step_up }    → 201 TransferenciaSalida
```

- **Dinero como texto** (`"4850.75"`), nunca como `number` de JS para operar.
- `X-Idempotency-Key`: un UUID nuevo por **transferencia que el cliente quiere hacer**; si se
  reintenta por un corte de red, se reenvía **el mismo**. Si esa clave ya se procesó → **409** con
  el `id_transferencia` original: la app la muestra como hecha y **no** la cobra dos veces.
- **`step_up`** (las operaciones que mueven dinero o bloquean piden otra vez el segundo factor):
  - TOTP: `{ metodo: "totp", codigo_totp: "123456" }`
  - Huella: pedir un desafío **ligado a la operación** y firmarlo:
    `POST /auth/biometria/desafio` con `Bearer access_token` y
    `{ id_dispositivo, operacion: {...} }` → `{ metodo: "biometria", id_desafio, firma }`.
    `operacion` es exactamente lo que se va a confirmar:
    - transferencia: `{ tipo: "transferencia", id_cuenta_origen, cci_destino | cuenta_destino, monto, moneda }`
    - bloqueo: `{ tipo: "bloqueo", id_tarjeta, estado }`
    - acción del chat: `{ tipo: "accion", id_accion }`

    Una firma para "S/ 10 a Ana" no sirve para otra operación (403).

## 5. Chat con SSE (RNF-01, RNF-02, RNF-05)

```
POST /chat/conversaciones                         → 201 { id_conversacion, estado, modelo: { nombre, version, color } }
POST /chat/conversaciones/{id}/mensajes           { contenido, entidades? }  → text/event-stream
GET  /chat/conversaciones/{id}                    → historial (texto ENMASCARADO)
POST /chat/acciones/{id_accion}/confirmar         { metodo, codigo_totp | id_desafio + firma } → AccionSalida
```

**Enmascarado capa 1 (F-06), antes de enviar:** la app reemplaza CCI, número de cuenta y tarjeta
por marcadores y manda los valores reales aparte, en `entidades`:

```json
{ "contenido": "transfiere 50 soles al [CCI_1]",
  "entidades": { "[CCI_1]": "00219311223344012012" } }
```

- Marcadores válidos: `[CCI_n]` (20 dígitos), `[CUENTA_n]` (`123-12345678-1-12`), `[TARJETA_n]`
  (13–19 dígitos, Luhn). Máximo 5. Cada marcador debe aparecer en `contenido`; si no → **422**.
- DNI, correo y teléfono no se necesitan para operar: reemplazarlos por `[DNI_1]`, `[CORREO_1]`,
  `[TELEFONO_1]` (los mismos nombres que usa el servidor) **sin** enviar el valor en `entidades`.
  El servidor enmascara otra vez (capa 2, Presidio) por si la app no lo hizo.

**Eventos del stream** (en este orden). Se lee con `fetch` + `ReadableStream`, porque `EventSource` no
permite POST ni la cabecera `Authorization`:

| Evento | Datos | Qué hace la app |
|---|---|---|
| `meta` | `{ intencion, confianza, trace_id, modelo: { color, version } }` | Opcional: mostrar "escribiendo…" |
| `token` | `{ texto }` | Agregar el fragmento a la burbuja (puede haber varios) |
| `accion` | `{ id_accion, tipo: "transferir"\|"bloquear_tarjeta", resumen }` | Abrir la hoja de confirmación (F-05) con huella o TOTP → `/chat/acciones/{id_accion}/confirmar` |
| `derivar` | `{ asesor }` | Mostrar "te atiende un asesor" (la conversación pasa a `derivada`) |
| `done` | `{ latencia_ms, ttft_ms, origen, fuentes: [...] }` | Cerrar la burbuja; `fuentes` = documentos citados (mostrar como chips) |

```ts
const r = await fetch(`${API}/chat/conversaciones/${id}/mensajes`, {
  method: 'POST',
  headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
  body: JSON.stringify({ contenido, entidades }),
});
const lector = r.body!.pipeThrough(new TextDecoderStream()).getReader();
let resto = '', evento = '';
for (;;) {
  const { value, done } = await lector.read();
  if (done) break;
  resto += value;
  const lineas = resto.split(/\r?\n/);
  resto = lineas.pop()!;
  for (const l of lineas) {
    if (l.startsWith('event: ')) evento = l.slice(7);
    else if (l.startsWith('data: ')) manejar(evento, JSON.parse(l.slice(6)));
  }
}
```

- La IA **no ejecuta nada**: transferir o bloquear solo se hace al confirmar la acción con el
  segundo factor. Las acciones pendientes vencen si no se confirman (409 "La acción venció:
  pídela de nuevo al asistente").
- Si `done` no llega (corte de red), mostrar "no se pudo completar" y permitir reintentar.

## 6. Errores

| Código | Cuándo | Qué hacer |
|---|---|---|
| 400 | Regla de negocio (saldo insuficiente, monedas distintas, misma cuenta, teclado vencido) | Mostrar `detail` |
| 401 | Sin sesión, vencida, manipulada o 5 min inactiva (cabecera `WWW-Authenticate: Bearer`); clave errada | Volver al login |
| 403 | Step-up inválido (código o firma de otra operación); cuenta bloqueada por intentos | Pedirlo otra vez / mostrar `detail` |
| 404 | El recurso no es del cliente o no existe | Mensaje genérico |
| 409 | Idempotencia ya procesada; tarjeta ya en ese estado; acción ya confirmada o vencida | No reintentar; refrescar |
| 422 | Validación (formato de campos, marcadores) | Revisar el formulario |
| 429 | Demasiados intentos | Esperar un minuto |
| 503 | No hay modelo de IA activo | "El asistente no está disponible" |

Formato: `{ "detail": "mensaje" }` (en 422, `detail` es la lista de errores de Pydantic). Toda
respuesta trae `X-Trace-Id`: mostrarlo en los errores ayuda a buscar el caso en los logs.

## 7. Confiar en la CA de Caddy (TLS 1.3 de punta a punta)

`infra\demo.ps1` exporta el certificado raíz a `infra\caddy_root.crt` (no se sube al repositorio).

- **Windows (navegador en desarrollo):** `Import-Certificate -FilePath infra\caddy_root.crt -CertStoreLocation Cert:\CurrentUser\Root`
- **APK (Capacitor):** copiar el `.crt` a `android/app/src/main/res/raw/caddy_root.crt` y crear
  `android/app/src/main/res/xml/network_security_config.xml`:

```xml
<?xml version="1.0" encoding="utf-8"?>
<network-security-config>
  <domain-config cleartextTrafficPermitted="false">
    <domain includeSubdomains="false">localhost</domain>
    <trust-anchors>
      <certificates src="@raw/caddy_root" />
    </trust-anchors>
  </domain-config>
</network-security-config>
```

  y en `AndroidManifest.xml`, dentro de `<application>`:
  `android:networkSecurityConfig="@xml/network_security_config"`.
- La CA vive en el volumen `caddy_datos`. Si se borra el volumen, cambia la CA y hay que repetir
  este paso (y recompilar el APK).

## 8. Datos de prueba

Los clientes de la semilla (`backend/scripts/semilla.py`, `python -m scripts.semilla`) tienen
documento, tarjeta y clave **de prueba**. Ningún dato es real.
