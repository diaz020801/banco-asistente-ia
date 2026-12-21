# Pipeline de CI/CD y calidad

Banco Amazónico es un banco **emulado** (datos de prueba, sin dinero real). Este documento explica
cómo GitHub Actions verifica tres factores de **ISO/IEC 25010** en cada cambio y publica la app solo
si los tres se cumplen.

## 1. Vista general

```mermaid
flowchart LR
    PR["Pull request"] --> CAL
    DEV["Push a develop"] --> CAL
    MAIN["Push a main o tag v*"] --> CAL

    subgraph CAL["Calidad (calidad.yml)"]
        direction TB
        SEG["Seguridad"]
        ZAP["Seguridad: TLS y OWASP ZAP"]
        MAN["Mantenibilidad"]
        FUN["Adecuación funcional"]
        PUE{"Puerta de calidad"}
        SEG --> PUE
        ZAP --> PUE
        MAN --> PUE
        FUN --> PUE
    end

    PUE -- "No cumple, en un PR" --> BLO["Merge bloqueado"]
    PUE -- "No cumple, en main" --> ISS["Issue con la etiqueta del factor"]
    PUE -- "Cumple, en un PR" --> OK["Se puede fusionar"]
    PUE -- "Cumple, en main o tag" --> CD

    subgraph CD["Entrega continua (cd.yml)"]
        direction TB
        APK["APK firmado de Android"]
        IMG["Imagen Docker en ghcr.io"]
        REL["GitHub Release con el APK"]
        APK --> REL
        IMG --> REL
    end

    REL --> AVISO["La app avisa: «Hay una versión nueva»"]
```

## 2. Factores, herramientas y umbrales

| Factor ISO/IEC 25010 | Herramienta | Umbral que bloquea |
|---|---|---|
| **Seguridad** | bandit | 0 hallazgos medios o altos |
| | pip-audit | 0 vulnerabilidades conocidas en el servidor |
| | npm audit | 0 vulnerabilidades altas o críticas en la app |
| | pytest RNF-02 | 0 de 391 datos personales expuestos |
| | pytest RNF-03 | 100 % de rutas de datos protegidas, mínimo 17 |
| | `probar_tls.py` | TLS 1.2 rechazado, TLS 1.3 aceptado |
| | OWASP ZAP (baseline) | 0 alertas altas (ZAP no tiene nivel "crítico") |
| **Mantenibilidad** | ruff | 0 errores de estilo |
| | xenon | Complejidad ciclomática ≤ 10 por función (servidor) |
| | oxlint + Prettier | 0 avisos; complejidad ≤ 10 por función (app) |
| | tsc estricto | 0 errores de tipos |
| | pytest-cov | Cobertura del servidor ≥ 80 % |
| | Vitest | Cobertura de la app ≥ 80 % |
| | SonarCloud | Quality Gate aprobado |
| **Adecuación funcional** | pytest | 100 % de pruebas pasan |
| | Vitest + MSW | 100 % de pruebas pasan |
| | Playwright + axe | 100 % de flujos pasan; 0 violaciones WCAG 2.1 A y AA |
| | `evaluar_intenciones.py` | Acierto ≥ 95,7 % **y** ≥ 472 intenciones críticas correctas |

La tabla con los resultados medidos aparece en el resumen de cada ejecución (pestaña **Actions** →
la ejecución → *Summary*) y en el artefacto `tabla-de-calidad`.

## 3. Qué hace cada job

| Job | Qué hace | Artefactos |
|---|---|---|
| **Seguridad** | Análisis estático, dependencias y pruebas de RNF-02 y RNF-03 con PostgreSQL y Redis reales | `reporte-seguridad` |
| **Seguridad (TLS y OWASP ZAP)** | Levanta PostgreSQL, Redis, servidor y Caddy con Docker Compose; prueba TLS y pasa ZAP por la documentación y por todas las rutas del contrato OpenAPI | `reporte-zap-tls` |
| **Mantenibilidad** | Estilo, complejidad, tipos, cobertura y SonarCloud | `reporte-cobertura` |
| **Adecuación funcional** | Pruebas del servidor, de la app y de flujos en modo celular, y acierto de intenciones | `reporte-pruebas` |
| **Puerta de calidad** | Arma la tabla y falla si algún job no fue exitoso | `tabla-de-calidad` |
| **APK de Android** | Compila el APK release con JDK 21, firmado siempre con la misma clave y con `versionCode` = número de ejecución | `apk` |
| **Imagen Docker en ghcr.io** | Publica `ghcr.io/diaz020801/banco-asistente-ia/backend` | (paquete) |
| **GitHub Release** | En cada cambio a `main` (`v1.0.<ejecución>`) o con un tag `v*`: adjunta el APK, genera las notas y agrega `versionCode: N` | (release) |
| **Registro de defectos** | Si algo falla en `main`, abre un issue por factor, o comenta el que ya está abierto | (issue) |

Dentro de un job, cada control corre aunque falle el anterior, para ver todos los problemas de una
vez. Si uno falla, el job termina en rojo.

`qa/ci/control.py` ejecuta cada herramienta, anota su resultado y **conserva su código de salida**.
`backend/tests/unit/test_gates_ci.py` prueba que un incumplimiento siempre haga fallar el job.

## 4. Cómo se ejecuta

- **Automático:** al abrir o actualizar un PR, y con cada push a `develop` o `main`.
- **A mano:** Actions → *Calidad* → *Run workflow*, o `gh workflow run calidad.yml --ref develop`.
- **Publicar una versión** (desde `main`):

  ```powershell
  git switch main; git pull
  git tag v1.0.1
  git push origin v1.0.1
  ```

**Configuración del repositorio** (Settings → Secrets and variables → Actions):

| Nombre | Tipo | Para qué |
|---|---|---|
| `SONAR_TOKEN` | Secret | SonarCloud. Si falta, ese control se omite con un aviso |
| `CADDY_ROOT_CRT` | Variable | Certificado raíz **público** de Caddy en el que confía el APK. Sin él, el APK no se compila |
| `APK_API_URL` | Variable | Dirección del servidor que lleva el APK: `https://banco.bpskdigital.com/api/v1` |
| `ANDROID_KEYSTORE_B64`, `ANDROID_KEYSTORE_PASSWORD`, `ANDROID_KEY_ALIAS`, `ANDROID_KEY_PASSWORD` | Secrets | Clave de firma del APK. Si cambia, los celulares no pueden actualizar encima |

El bloqueo del merge lo da el *ruleset* `Puerta de calidad` (Settings → Rules), que exige los jobs de
calidad en `develop` y `main`.

El certificado de Caddy es de la laptop de la demo. Si se vuelve a crear el volumen de Docker, hay
que actualizarlo: `Get-Content infra\caddy_root.crt -Raw | gh variable set CADDY_ROOT_CRT`.

## 5. Decisiones

- **Eficiencia de desempeño (RNF-01) queda fuera del CI.** Los runners de GitHub no tienen GPU: el
  p95 medido ahí no representaría a Ollama en la laptop. Se sigue midiendo en local con
  `qa/medir_rnf01_mezcla.py` y k6.
- **No hay despliegue a un servidor.** El modelo corre en la GPU de la laptop y el celular llega a
  ella por USB. La CD termina en artefactos listos para instalar: APK, imagen y Release.
- **Las pruebas usan `LLMFalso`, nunca el modelo real.** Las intenciones críticas las deciden reglas,
  así que se pueden medir sin Ollama.
- **El acierto de intenciones en CI no es la medición oficial de RNF-05.** Sin el modelo da 97,0 %
  porque las consultas que las reglas no resuelven se derivan, y una derivación cuenta como acierto.
  Con `llama3.1:8b` da **95,7 %** y la meta del 98 % **no se cumple** todavía.
- **El gate de intenciones tiene dos condiciones.** Con solo el porcentaje, un clasificador que
  derivara todo al asesor sacaría 100 %. Por eso también exige no bajar de 472 correctas de 560.
- **ZAP corre en modo pasivo.** No ataca el servidor. Las alertas medias y bajas se publican en el
  reporte, pero no bloquean. En la primera ejecución hubo 2 medias, ambas en la página `/docs`: falta
  la cabecera CSP y la verificación de integridad de Swagger UI.
- **El CI agrega `default_sni localhost` a Caddy.** ZAP no envía el nombre del servidor cuando es
  `localhost`. Solo indica qué certificado usar; la política TLS es la misma.
- **Vitest y Playwright usan un solo worker y ningún reintento.** En paralelo fallaban por falta de
  CPU; los reintentos ocultarían pruebas inestables.
- **SonarCloud analiza los PR y `main`, no los push a `develop`.** Es lo que permite el plan gratuito,
  y ese código ya se analizó en su PR. La lista de observaciones queda en el artefacto
  `reporte-cobertura` (`sonarcloud.md`).
- **pytest y Vitest corren en dos jobs.** Mantenibilidad mide cobertura y Adecuación funcional mide
  resultados. Cuesta unos minutos, pero cada factor se aprueba o falla por su cuenta.
- **La app avisa sola de las versiones nuevas.** Al abrirse consulta el último Release en GitHub y,
  si su `versionCode` es mayor, muestra «Hay una versión nueva» con el enlace al APK. Android pide
  confirmar y la instala encima, sin perder datos. No es una actualización silenciosa: bajar código
  de internet sin que el usuario lo autorice sería un mal ejemplo en un banco. El aviso aparece al
  abrir la app; para avisar con la app cerrada harían falta notificaciones push (Firebase).
- **Dirección fija.** El APK apunta a `https://banco.bpskdigital.com`, un túnel fijo de Cloudflare
  hacia la laptop (`infra/tunel-fijo.ps1`). Cada versión nueva sigue llegando al mismo servidor.
  Cloudflare exige TLS 1.3 mínimo en ese dominio y verifica el certificado de Caddy con su CA.

## 6. Defectos encontrados al construir el pipeline

| Defecto | Factor | Cómo se detectó | Corrección |
|---|---|---|---|
| 2 vulnerabilidades críticas (`vite`, `cross-spawn`) y 2 altas (`react-router`, `tar`) | Seguridad | npm audit | Versiones corregidas en `package-lock.json` |
| `probar_tls.py` imprimía "NO CUMPLE" pero terminaba con éxito | Seguridad | Revisión del script | Código de salida distinto de 0 |
| La prueba "si la clave deja de valer" del panel del asesor dependía de la prueba anterior y fallaba sola | Adecuación funcional | Vitest en CI | La prueba revoca la clave de forma explícita |
| Scripts del pipeline que usaban argumentos sin validar | Mantenibilidad (SonarCloud) | Quality Gate | Rutas fijas e id numérico |
| La app no se revisaba en el CI: solo el servidor | Los tres | Diagnóstico inicial | Jobs por factor |
| 8 vulnerabilidades y 16 errores de fiabilidad en el primer análisis completo (contraseña local escrita en Compose, verificación TLS desactivada en un script, procesos que bloqueaban el event loop, entre otros) | Mantenibilidad (SonarCloud) | Quality Gate del PR #14 | Corregidos en el código, sin excluir archivos ni marcar falsos positivos |
