# Teoría Backend — de cero, paso a paso

Guía para construir **el backend del Contador de Intentos Diario** (`code.html`)
desde la nada, aprendiendo en el camino.

Está escrita como si te lo explicara en voz alta. Sin tecnicismos sueltos: cada
palabra rara se explica cuando aparece.

El compañero de este documento es `tecnologias.md`, donde está el resumen de lo
que se usó en ComparaLO. Aquí vamos al **orden**: qué se hace primero, qué
después, y por qué en ese orden y no otro.

---

## Índice

- [Parte 0 — Antes de tocar el teclado](#parte-0--antes-de-tocar-el-teclado)
- [Parte 1 — Preparar la máquina](#parte-1--preparar-la-máquina)
- [Parte 2 — Git y GitHub (el primer paso de verdad)](#parte-2--git-y-github-el-primer-paso-de-verdad)
- [Parte 3 — El entorno virtual](#parte-3--el-entorno-virtual)
- [Parte 4 — Tu primer endpoint con FastAPI](#parte-4--tu-primer-endpoint-con-fastapi)
- [Parte 5 — Pydantic: el portero](#parte-5--pydantic-el-portero)
- [Parte 6 — .env: los secretos fuera del código](#parte-6--env-los-secretos-fuera-del-código)
- [Parte 7 — PostgreSQL a secas (sin Python)](#parte-7--postgresql-a-secas-sin-python)
- [Parte 8 — Supabase: dónde va a vivir tu base](#parte-8--supabase-dónde-va-a-vivir-tu-base)
- [Parte 9 — SQLAlchemy: la base como clases de Python](#parte-9--sqlalchemy-la-base-como-clases-de-python)
- [Parte 10 — Alembic: los cambios de la base, versionados](#parte-10--alembic-los-cambios-de-la-base-versionados)
- [Parte 11 — Conectar los endpoints con la base](#parte-11--conectar-los-endpoints-con-la-base)
- [Parte 12 — Conectar el frontend (CORS)](#parte-12--conectar-el-frontend-cors)
- [Parte 13 — Pruebas automáticas](#parte-13--pruebas-automáticas)
- [Parte 14 — Autenticación (solo si hace falta)](#parte-14--autenticación-solo-si-hace-falta)
- [Parte 15 — Docker](#parte-15--docker)
- [Parte 16 — Publicarlo en internet](#parte-16--publicarlo-en-internet)
- [Resumen: el orden en una pantalla](#resumen-el-orden-en-una-pantalla)
- [Errores clásicos que te vas a comer](#errores-clásicos-que-te-vas-a-comer)

---

## Parte 0 — Antes de tocar el teclado

Preguntaste si lo primero es crear el repositorio en GitHub. Casi. Hay algo de
**15 minutos** que va antes, y saltárselo es el error más caro del backend.

### 0.1 ¿Para qué existe este backend?

Abre `code.html` en el navegador, registra unos intentos, y aprieta **F5**.

Todo desaparece.

Eso es *exactamente* el problema que resuelve un backend. Hoy tu contador guarda
todo en la memoria del navegador: existe mientras la pestaña esté abierta. En el
momento en que recargas, cierras, o abres la página en el celular, no hay nada.

Un backend es un programa que corre en una computadora encendida siempre
(un servidor), que **no tiene pantalla**, y cuyo único trabajo es guardar cosas y
responder preguntas.

```
   TU PÁGINA (code.html)            TU BACKEND               LA BASE DE DATOS
   ─────────────────────            ──────────               ────────────────
   El usuario aprieta
   "Registrar"              ──→   recibe la petición
                                  valida los datos
                                  los guarda          ──→    los escribe en disco
                            ←──   responde "listo"    ←──
   la lista se actualiza
```

Las tres piezas son distintas y hacen cosas distintas. Meterlas en el mismo saco
es lo que más confunde al principio.

### 0.2 Qué tiene que guardar (esto en papel, ahora)

Léete tu propio `code.html` y fíjate qué información hay realmente. Yo lo hice y
son **dos cosas**:

1. Una **sesión**: se crea cuando aprietas Reset y vuelves a empezar. Tiene una
   fecha y hora de inicio. En el HTML es el bloque
   `"Sesión: 13/08/2026 - 09:41 PM"`.
2. Un **intento**: cada vez que aprietas "Registrar". Tiene su número dentro de
   la sesión, el tiempo del cronómetro (`00:04:12`) y la hora del reloj
   (`09:45 PM`).

Y hay una relación entre ellas: **una sesión tiene muchos intentos**. Un intento
pertenece a una sola sesión.

Dibujado:

```
   SESION                          INTENTO
   ──────                          ───────
   id             1                id                 1
   iniciada_en    2026-08-13 21:41 sesion_id          1   ← apunta a la sesión
                                   numero             1
                                   segundos_cronometro  252
                                   registrado_en      2026-08-13 21:45

                                   id                 2
                                   sesion_id          1   ← la misma sesión
                                   numero             2
                                   ...
```

Esto se llama **modelo de datos**, y es la decisión más importante de todo el
backend. Todo lo demás (los endpoints, el código, la pantalla) se puede cambiar
en una tarde. El modelo de datos, cuando ya tiene datos reales adentro, cuesta
muchísimo más.

Por eso va primero, antes que Git, antes que FastAPI, antes que nada.

### 0.3 Qué le vas a poder pedir al backend

De la pantalla salen estas acciones. Cada una va a ser un **endpoint** (una
dirección a la que la página le puede hablar):

| Lo que hace el usuario | Lo que le pide al backend |
|---|---|
| Aprieta Start después de un Reset | "Créame una sesión nueva" |
| Aprieta Registrar | "Guárdame un intento en la sesión 5" |
| Abre la página | "Dame las últimas sesiones con sus intentos" |
| Aprieta la papelera de un intento | "Borra el intento 12" |
| Aprieta la papelera de una sesión | "Borra la sesión 5 y todo lo suyo" |

Cinco cosas. Ese es tu backend completo. Escríbelas en un papel y guárdalo:
es tu lista de tareas para las próximas semanas.

> **La idea que hay que llevarse de la Parte 0:** el backend no se empieza
> eligiendo tecnología. Se empieza sabiendo qué se guarda y qué se pregunta.
> La tecnología es la última decisión, no la primera.

---

## Parte 1 — Preparar la máquina

Revisé tu computadora. Estás mejor de lo que crees:

| Herramienta | Estado |
|---|---|
| Python 3.11.9 | ✅ instalado (y también el 3.14) |
| Git 2.51 | ✅ instalado |
| PostgreSQL 18.4 | ✅ instalado |
| Docker | ❌ no está — **y está bien, no lo necesitas todavía** |

Lo de Docker no es un olvido: se instala en la Parte 15, cuando ya tengas algo
que meter adentro. Instalarlo ahora sería como comprar la caja de mudanza antes
de tener muebles.

### Un detalle: tienes dos Pythons

Tienes el 3.11 y el 3.14. Eso puede darte dolores de cabeza porque `pip install`
puede instalar en uno mientras tu proyecto corre en el otro.

Se arregla solo cuando hagas el entorno virtual (Parte 3), que fija una versión
para el proyecto. Por ahora, **usa el 3.11** para el backend: es el que usa
ComparaLO y el que tiene todas las librerías probadas.

Para elegir versión en Windows se usa el lanzador `py`:

```powershell
py -3.11 --version     # comprueba que responde 3.11.9
```

### Configura Git una sola vez en la vida

Git necesita saber quién eres para firmar tus cambios:

```powershell
git config --global user.name "Tu Nombre"
git config --global user.email "villasantearacayom@gmail.com"
git config --global init.defaultBranch main
```

La tercera línea evita un aviso molesto: hace que la rama principal se llame
`main` (el nombre moderno) en vez de `master`.

---

## Parte 2 — Git y GitHub (el primer paso de verdad)

Ahora sí, tenías razón: este es el primer paso práctico.

### 2.1 Qué es cada cosa

Se confunden todo el tiempo, así que:

- **Git** es un programa en **tu** computadora. Lleva la historia de tu proyecto:
  cada cambio que guardas queda registrado y puedes volver atrás. Funciona sin
  internet.
- **GitHub** es una página web donde subes esa historia para que esté respaldada
  y otros la vean. Es de una empresa (Microsoft). Hay alternativas (GitLab,
  Bitbucket) que hacen lo mismo.

Analogía: Git es el historial de versiones de tu documento. GitHub es el Google
Drive donde lo guardas.

**Puedes usar Git sin GitHub.** No al revés.

### 2.2 Por qué es lo primero

Porque el día que rompas algo — y lo vas a romper — quieres poder decir "devuélveme
la versión de ayer". Si empiezas Git a la semana, esa semana no tiene marcha
atrás.

Además, cada paso de esta guía va a terminar con un `git commit`. Así tu historia
va a contar tu aprendizaje.

### 2.3 Crear el repositorio

Hay dos formas. Te recomiendo **la segunda** porque tiene menos pasos para
equivocarse.

**Forma A — empezar local:** `git init` en tu carpeta y después conectarla a
GitHub. Más pasos, más posibilidad de liarse con el `remote`.

**Forma B — empezar en GitHub (recomendada):**

1. Entra a [github.com](https://github.com) → botón verde **New**.
2. Nombre: `contador-intentos-backend`.
3. **Privado** o público, da igual para aprender. Privado si tienes dudas.
4. Marca **Add a README file**.
5. En "Add .gitignore" elige la plantilla **Python**. ← esto es importante,
   te ahorra el error más común de todos (ver 2.5).
6. Create repository.

Ahora lo bajas a tu máquina:

```powershell
cd "D:\TIK TOK\CODIGO DE TEMPORISADOR\BACKEND"
git clone https://github.com/TU-USUARIO/contador-intentos-backend.git
cd contador-intentos-backend
```

Ya está. Esa carpeta es tu proyecto y ya está conectada a GitHub.

> **Nota sobre esta carpeta (`reloj_backend`):** tiene `code.html`, `DESIGN.md`,
> `tecnologias.md` y este archivo. Es tu **frontend + apuntes**. El backend va
> aparte, en la carpeta nueva. Son dos proyectos distintos y conviene que sean
> dos repositorios distintos, igual que en ComparaLO (app y backend estaban
> separados).

### 2.4 El ciclo de todos los días

Estos son los cuatro comandos que vas a usar mil veces:

```powershell
git status                       # ¿qué cambié desde la última vez?
git add app/main.py              # elijo qué quiero guardar
git commit -m "feat: primer endpoint"   # lo guardo con un mensaje
git push                         # lo subo a GitHub
```

Y cuando trabajas con alguien más, o desde otra computadora, **antes de empezar**:

```powershell
git pull                         # traigo lo que hicieron los demás
```

En `tecnologias.md` está subrayado y lo repito: **el `git pull` del principio no
es opcional**. Si subes sin traer antes, chocas.

### 2.5 `.gitignore`: lo que NUNCA sube

Este archivo es una lista de cosas que Git debe ignorar. Si elegiste la plantilla
de Python al crear el repo, ya viene medio hecho. Asegúrate de que tenga al
menos esto:

```gitignore
# Secretos — esto es lo crítico
.env

# El entorno virtual: son miles de archivos y se regeneran solos
.venv/
venv/

# Basura de Python
__pycache__/
*.pyc

# Basura del editor y de Windows
.vscode/
.idea/
Thumbs.db
```

**Por qué importa tanto la primera línea:** el `.env` va a tener la contraseña de
tu base de datos. Si lo subes a GitHub, esa contraseña es pública. Hay robots
que rastrean GitHub buscando exactamente eso, y encuentran claves en minutos.

Y lo peor: **borrarlo después no arregla nada**, porque Git guarda la historia.
La clave sigue estando en un commit viejo. La única solución de verdad es cambiar
la contraseña. Por eso el `.gitignore` va antes que el `.env`, no después.

### 2.6 Los mensajes de commit

Ponle un mensaje que le sirva a tu yo de dentro de tres meses. La convención que
usa ComparaLO y medio mundo:

```
feat: agrega endpoint para registrar intentos     ← funcionalidad nueva
fix: corrige el conteo cuando la sesión está vacía ← arreglo de un error
docs: actualiza el README                          ← solo documentación
refactor: separa los modelos en archivos           ← ordenar sin cambiar qué hace
chore: actualiza dependencias                      ← tareas de mantenimiento
```

No es obligatorio, pero se lee muchísimo mejor que "cambios" o "asdf".

### 2.7 Ramas: lo que ComparaLO haría distinto

En ComparaLO trabajaron tres personas empujando directo a `main`. Funcionó, pero
en `tecnologias.md` está anotado como "lo que haría distinto".

Una **rama** es una línea de trabajo paralela. Empiezas una función nueva en su
propia rama, la terminas, y recién ahí la juntas con `main`. Si la rompes, `main`
sigue sana.

**Y una rama no es una copia de la carpeta.** Es una *etiqueta que apunta a un
commit* y que se mueve sola cuando haces commits. Al crearla no se copia nada:
las dos etiquetas apuntan al mismo sitio. Después, solo se mueve la etiqueta en
la que estás parado, y por eso `main` se queda congelada donde estaba.

Lo que sí cambia son los archivos de tu carpeta: al saltar de rama, Git reescribe
el contenido para que coincida con esa línea de trabajo. La primera vez asusta
ver archivos aparecer y desaparecer. Tu `.venv/` no se toca nunca, porque está
en el `.gitignore`.

#### El ciclo completo

Son siete pasos. Los cinco primeros en la terminal, el sexto en el navegador.

```powershell
# 1. Partir siempre de una main actualizada
git checkout main
git pull

# 2. Crear la rama y saltar a ella (nace del commit donde estás parado ahora)
git checkout -b feat/registrar-intentos

# 3. Trabajas: editas, y haces commits normales (git add / git commit)

# 4. Subir la rama. El -u la enlaza con GitHub UNA sola vez;
#    después basta con "git push" a secas
git push -u origin feat/registrar-intentos

# 5. En GitHub: pestaña "Pull requests" → botón "Compare & pull request"
#    → revisas el diff → "Merge pull request" → "Confirm merge"
#    OJO: hasta que no pulses Merge, main NO tiene tu trabajo

# 6. Traer a tu máquina la main ya fusionada
git checkout main
git pull

# 7. Limpiar la rama, que ya no sirve para nada
git branch -d feat/registrar-intentos            # la local
git push origin --delete feat/registrar-intentos # la de GitHub
git fetch --prune                                # borra las etiquetas origin/… muertas
```

El paso 5 parece burocracia cuando trabajas solo — te apruebas tu propio PR. Pero
la pantalla del Pull Request te muestra **el diff completo de todo lo que vas a
meter en `main`**, junto. Esa revisión final es el 80% del valor de trabajar con
ramas.

Si `git pull` te dice `Already up to date` cuando esperabas cambios, casi siempre
es que **no pulsaste Merge**. La rama está subida, pero `main` en GitHub sigue
igual, así que no hay nada que traer.

#### Cómo leer lo que pasa: el comando que lo hace visible

```powershell
git log --oneline --graph --all --decorate
```

Ejecútalo **antes y después** de cada comando de Git que no entiendas y compara
las dos salidas: lo que cambió de sitio es lo que hizo el comando. Es más rápido
que cualquier explicación. Se lee de abajo (lo viejo) hacia arriba (lo nuevo):

```
*   a1b2c3d (HEAD -> main, origin/main) Merge pull request #1 from …
|\
| * 37e5a86 (origin/docs/prueba-ramas) docs: prueba del flujo de ramas
|/
* 3a0ca4e chore: ignora archivos del editor y de Windows
* 7298d14 Initial commit
```

- `*` es un commit, y `a1b2c3d` su identificador.
- Lo que va **entre paréntesis son las etiquetas** que apuntan a ese commit. Esto
  es lo importante: no son copias, son punteros.
- `HEAD -> main` significa "estás parado aquí, sobre la rama `main`".
- `origin/algo` es **lo que tiene GitHub**, según la última vez que hiciste
  `pull` o `fetch`.
- Si ves varias etiquetas amontonadas en el mismo commit, es que están idénticas.
  `main` y `origin/main` juntas = estás sincronizado con GitHub.
- Las rayitas `|\` y `|/` son la bifurcación: literalmente el dibujo de "salí de
  `main`, trabajé aparte, volví". El commit de arriba es el *merge commit*, el
  punto donde las dos líneas se vuelven a juntar.

Un detalle que despista: **si `main` no avanzó mientras trabajabas, el grafo sale
como una línea recta**, sin bifurcación. Es correcto. El dibujo con rayitas solo
aparece cuando las dos ramas tienen commits propios.

#### El botiquín (esto no son pasos, son urgencias)

**"Empecé a trabajar y estaba en `main`".** Pasa siempre. Si todavía no hiciste
push:

```powershell
git switch -c feat/lo-que-sea    # se lleva tus commits a la rama nueva
git switch main
git reset --hard origin/main     # deja main igual que en GitHub
```

Cuidado con ese `reset --hard`: borra lo que haya en tu `main` local que no esté
en GitHub. Úsalo solo justo después del `switch -c`, cuando ya sabes que tu
trabajo está a salvo en la otra rama.

**`error: your local changes would be overwritten by checkout`.** Git te está
protegiendo: tienes cambios sin commitear y saltar de rama los pisaría. O
commiteas, o los guardas aparte con `git stash` (y `git stash pop` al volver).

**`warning: … not yet merged to HEAD` al borrar una rama.** Traducido: "te dejo
borrarla porque está guardada en GitHub, pero ojo, tu `main` todavía NO tiene ese
trabajo". Es el aviso de que te faltó el Merge del paso 5.

**Conflictos al fusionar.** Aparecen cuando dos ramas tocan la misma línea del
mismo archivo. Trabajando solo casi no los vas a ver; salen si dejas una rama
abierta muchos días. La defensa real es que las ramas duren poco: una rama = una
funcionalidad = uno o dos días.

#### Cuándo empezar a usarlas

Trabajando solo, al principio, puedes ir directo a `main` sin drama. Pero
acostúmbrate a las ramas antes de que sean necesarias: cuando lo sean, ya vas a
saber.

La forma de aprenderlas es hacer el ciclo entero con un cambio **tonto** (una
línea en el `README.md`), para que toda tu atención esté en el flujo y no en el
código. Y hay un momento en que se entiende de golpe: cuando después de commitear
en la rama haces `git checkout main`, abres el archivo y **tu línea no está** —
no la borraste, está en la otra rama —, y al volver con `git checkout` la rama
reaparece. Haz ese ida y vuelta dos o tres veces.

Después, úsalas de verdad: **una rama por cada Parte de esta guía**.
`feat/primer-endpoint` para la Parte 4, `feat/esquemas-pydantic` para la 5,
`feat/modelos-sqlalchemy` para la 9. Para cuando llegues a la mitad del documento
habrás hecho el ciclo media docena de veces, que es más o menos lo que hace falta
para que deje de dar respeto.

> **Commit de esta parte:** ya lo hiciste al crear el repo. Ese README vacío es
> tu commit número uno.

---

## Parte 3 — El entorno virtual

### El problema

Tienes dos proyectos. Uno necesita FastAPI versión 0.100, el otro la 0.115. Si
instalas las librerías "en Python" a secas, se pisan: solo puede haber una
versión instalada, y uno de los dos proyectos se rompe.

### La solución

Un **entorno virtual** (`venv`) es una carpeta dentro de tu proyecto que tiene su
propia copia de Python y sus propias librerías. Cada proyecto el suyo, aislados.

```powershell
py -3.11 -m venv .venv          # crear (una sola vez)
.\.venv\Scripts\Activate.ps1    # activar (cada vez que abres una terminal)
```

Cuando está activo, el prompt de la terminal cambia:

```
(.venv) PS D:\...\contador-intentos-backend>
```

Ese `(.venv)` del principio es tu confirmación. **Si no lo ves, no está activo**,
y todo lo que instales va al Python general en vez de al proyecto.

> **Si PowerShell se queja** con algo de "ejecución de scripts está deshabilitada",
> corre esto una vez y vuelve a intentar:
> ```powershell
> Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
> ```

### `requirements.txt`

Es la lista de librerías del proyecto. La carpeta `.venv` **no** se sube a
GitHub (son miles de archivos), pero la lista sí. Con la lista, cualquiera
reconstruye el entorno idéntico.

```powershell
pip install fastapi uvicorn[standard]
pip freeze > requirements.txt      # guarda la lista
```

Y quien clone el proyecto:

```powershell
pip install -r requirements.txt    # reconstruye todo
```

> **Commit:** `chore: agrega requirements.txt y entorno virtual`

---

## Parte 4 — Tu primer endpoint con FastAPI

Aquí es donde por fin ves algo funcionando. Es la parte más agradecida.

### Qué es FastAPI

Es un **framework**: un conjunto de herramientas que convierte una función normal
de Python en una dirección de internet a la que se le puede hablar.

Crea `app/main.py`:

```python
from fastapi import FastAPI

app = FastAPI(title="Contador de Intentos")


@app.get("/")
async def raiz():
    return {"mensaje": "el backend está vivo"}
```

Y lo levantas:

```powershell
uvicorn app.main:app --reload
```

Abre `http://127.0.0.1:8000` en el navegador. Ahí está tu JSON.

### Desmenucemos ese comando

`uvicorn app.main:app --reload`

- **uvicorn** — el *servidor*. FastAPI decide **qué** responder; uvicorn es el
  que realmente escucha el puerto y atiende las conexiones. Son dos cosas
  distintas y hacen falta las dos.
- **app.main** — el archivo `app/main.py`.
- **:app** — la variable `app` dentro de ese archivo.
- **--reload** — reinicia solo cuando guardas un archivo. Comodísimo mientras
  desarrollas. **En producción nunca se usa.**

### `127.0.0.1` y el puerto

`127.0.0.1` (o `localhost`) significa "esta misma computadora". Tu backend por
ahora solo existe para ti; nadie de internet puede verlo. Eso está bien: se
publica al final (Parte 16).

`:8000` es el **puerto**: si la dirección IP es el edificio, el puerto es el
número de departamento. Tu backend vive en el 8000.

### El regalo de FastAPI: `/docs`

Entra a `http://127.0.0.1:8000/docs`.

Eso lo generó FastAPI **solo**, leyendo tu código. Es una página donde están
todos tus endpoints con un botón para probarlos sin escribir nada.

En ComparaLO los del frontend integraron la app leyendo esa página. Nadie
escribió un manual. Cuando tengas tus 5 endpoints, esta página es tu
documentación completa, gratis.

### Los verbos: GET, POST, DELETE

Cuando le hablas a un backend no solo dices *a qué dirección*, también dices
*qué quieres hacer*. Eso es el **método HTTP**:

| Verbo | Significa | En tu contador |
|---|---|---|
| **GET** | dame información, no cambies nada | traer las sesiones |
| **POST** | crea algo nuevo | registrar un intento |
| **PUT** / **PATCH** | modifica algo que ya existe | (no lo necesitas todavía) |
| **DELETE** | bórralo | borrar un intento |

La regla de oro: **un GET nunca cambia nada.** Si tu GET borra o crea cosas,
está mal, y te va a morder cuando el navegador lo repita solo.

### Los códigos de respuesta

Cada respuesta trae un número. Los que vas a ver:

| Código | Quiere decir |
|---|---|
| **200** | todo bien |
| **201** | creado (la respuesta correcta de un POST que crea algo) |
| **204** | hecho, y no tengo nada que devolverte (típico del DELETE) |
| **400** | me mandaste algo mal |
| **401** | no sé quién eres (falta login) |
| **403** | sé quién eres, pero no puedes |
| **404** | eso no existe |
| **422** | los datos no tienen la forma esperada (esto lo pone Pydantic) |
| **500** | se rompió **mi** código — este siempre es culpa tuya |

Truco para acordarse: **4xx = culpa de quien pregunta. 5xx = culpa tuya.**

### Los 5 endpoints de tu contador

Con lo de la Parte 0, tu API queda así:

```
POST   /api/sesiones                     → crea una sesión, devuelve su id
GET    /api/sesiones                     → lista las sesiones con sus intentos
DELETE /api/sesiones/{id}                → borra una sesión y todo lo suyo
POST   /api/sesiones/{id}/intentos       → registra un intento en esa sesión
DELETE /api/intentos/{id}                → borra un intento
```

Fíjate en el patrón: las direcciones son **sustantivos en plural** (`sesiones`,
`intentos`), y el **verbo** dice qué hacer. No se escribe
`/api/crearSesion` — eso mete el verbo en la dirección y duplica trabajo. Esta
forma de nombrar se llama **REST** y es la convención de casi todo internet.

Y fíjate en la anidación: `/api/sesiones/5/intentos` se lee solo — "los intentos
de la sesión 5".

### Escríbelos ya, aunque mientan

Créalos ahora mismo devolviendo datos inventados:

```python
@app.get("/api/sesiones")
async def listar_sesiones():
    return [
        {"id": 1, "iniciada_en": "2026-08-13T21:41:00", "intentos": []},
    ]
```

Esto se llama un **mock** (una maqueta). Sirve para dos cosas: ves la forma de tu
API completa antes de complicarte con la base de datos, y si alguien está
haciendo el frontend puede empezar ya.

> **Commit:** `feat: esqueleto de la API con los 5 endpoints`

---

## Parte 5 — Pydantic: el portero

### El problema

Alguien manda un intento sin número. O manda `"segundos": "hola"`. Si no revisas,
tu código explota en la mitad, o peor: guarda basura en la base.

Podrías llenar de `if` todo. No hace falta.

### La solución

**Pydantic** te deja declarar la forma que deben tener los datos. FastAPI la usa
para rechazar lo que no cuadra **antes** de que tu código se ejecute.

Crea `app/schemas.py`:

```python
from datetime import datetime
from pydantic import BaseModel, Field


class IntentoCrear(BaseModel):
    """Lo que la página manda al registrar un intento."""
    segundos_cronometro: int = Field(ge=0)   # ge = "greater or equal", 0 o más


class IntentoSalida(BaseModel):
    """Lo que el backend devuelve."""
    id: int
    numero: int
    segundos_cronometro: int
    registrado_en: datetime
```

Y en el endpoint:

```python
@app.post("/api/sesiones/{sesion_id}/intentos", status_code=201)
async def registrar_intento(sesion_id: int, datos: IntentoCrear) -> IntentoSalida:
    ...
```

Con eso: si mandan `segundos_cronometro: -5`, FastAPI responde **422** con un
mensaje que explica qué está mal. Tú no escribiste ni un `if`.

### Dos esquemas por cosa, no uno

Fíjate que hay `IntentoCrear` e `IntentoSalida`. Parece repetido pero no lo es:

- **Lo que entra** no trae `id` (todavía no existe) ni `registrado_en` (lo pone
  el servidor, no el cliente — si dejas que el cliente elija la hora, te puede
  mentir).
- **Lo que sale** los trae todos.

Esta separación es la que impide el error clásico de devolver la contraseña
encriptada de un usuario dentro del JSON de perfil.

> **Commit:** `feat: esquemas de validación con Pydantic`

---

## Parte 6 — .env: los secretos fuera del código

### La regla

**Nunca** escribas una contraseña, una clave de API o una URL de base de datos
dentro de un archivo `.py`. Ni "por ahora". Ni "solo para probar".

Razón práctica, más allá de la seguridad: el mismo código tiene que correr en tu
computadora y en el servidor, y ahí la base de datos es otra. Si la dirección
está escrita en el código, necesitas dos códigos distintos.

### El patrón (copiado tal cual de ComparaLO, funciona)

```
.env            ← los valores reales. En .gitignore. NUNCA sube a GitHub.
.env.example    ← las mismas claves con valores falsos. Este SÍ sube.
app/config.py   ← las declara con su tipo. Si falta una, la app no arranca.
el servidor     ← en producción no hay archivo: se ponen en el panel del hosting.
```

`.env`:

```
DATABASE_URL=postgresql+asyncpg://postgres:miclave@localhost:5432/contador
```

`.env.example` (este sí sube, y es el que le dice al que llega qué configurar
sin enseñarle ni un secreto):

```
DATABASE_URL=postgresql+asyncpg://usuario:clave@host:5432/basededatos
```

`app/config.py`:

```python
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DATABASE_URL: str
    DEBUG: bool = False

    class Config:
        env_file = ".env"


settings = Settings()
```

Necesitas `pip install pydantic-settings`.

Lo bueno de esto: `DATABASE_URL: str` no tiene valor por defecto, así que si
falta, **la app no arranca y te lo dice al segundo**. Mucho mejor que descubrirlo
a medio funcionamiento con un error incomprensible.

### Dos cosas que se aprenden por las malas

1. **Las variables se leen una sola vez, al arrancar.** Cambias el `.env` y no
   pasa nada hasta que reinicies. Vas a perder una tarde con esto alguna vez.
2. **Si un valor por defecto cuesta dinero, que el defecto sea apagado.** En
   ComparaLO había una variable que valía "encendido" si no existía, y encendido
   significaba pagar por cada búsqueda. Ausente y activo no deberían ser lo mismo.

> **Commit:** `feat: configuración por variables de entorno`
> (Comprueba con `git status` que `.env` NO aparece en la lista. Si aparece,
> revisa tu `.gitignore` antes de seguir.)

---

## Parte 7 — PostgreSQL a secas (sin Python)

**Esta es la semana que más te va a servir, y la que más gente se salta.**

Ya tienes PostgreSQL 18.4 instalado en tu máquina. Aprovéchalo: practica SQL puro
antes de meter Python en el medio. Si aprendes las dos cosas a la vez, cuando algo
falle no vas a saber de cuál de las dos es la culpa.

### Qué es una base de datos relacional

Es un programa aparte, que corre por su cuenta, y que guarda información en
**tablas**: filas y columnas, como un Excel. Pero con dos diferencias enormes:

1. **Las tablas se relacionan entre sí.** La tabla de intentos no repite la fecha
   de la sesión: guarda el `id` de la sesión y apunta a ella.
2. **La base hace cumplir las reglas.** Si dices que un campo no puede estar
   vacío, es *imposible* meterlo vacío. No depende de que tu código se acuerde.
   Esa garantía es lo que hace que valga la pena.

### Entra y crea tu base

```powershell
psql -U postgres
```

Te pide la contraseña que pusiste al instalarlo. Dentro:

```sql
CREATE DATABASE contador;
\c contador
```

(`\c` es "conéctate a"). Los comandos que empiezan con `\` son de la herramienta
`psql`, no de SQL. Los útiles: `\dt` lista las tablas, `\d sesiones` describe una
tabla, `\q` sale.

### Crea las tablas de tu contador

```sql
CREATE TABLE sesiones (
    id          SERIAL PRIMARY KEY,
    iniciada_en TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE intentos (
    id                  SERIAL PRIMARY KEY,
    sesion_id           INTEGER NOT NULL
                        REFERENCES sesiones(id) ON DELETE CASCADE,
    numero              INTEGER NOT NULL,
    segundos_cronometro INTEGER NOT NULL CHECK (segundos_cronometro >= 0),
    registrado_en       TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
```

Palabra por palabra, porque cada una hace algo:

- **`SERIAL PRIMARY KEY`** — un número que se incrementa solo (1, 2, 3...) y que
  identifica la fila de forma única. La **clave primaria** es el DNI de la fila.
- **`NOT NULL`** — este campo no puede quedar vacío. Se rechaza el intento.
- **`DEFAULT NOW()`** — si no le dices la hora, pone la actual. Así el servidor
  decide la hora, no el cliente.
- **`REFERENCES sesiones(id)`** — esto es la **clave foránea**: la relación. Le
  dice a PostgreSQL "este número tiene que ser el id de una sesión que existe".
  Si intentas meter un intento en la sesión 999 y no existe, lo rechaza.
- **`ON DELETE CASCADE`** — **el concepto más importante de esta parte.** Si
  borras la sesión 5, ¿qué pasa con sus intentos? Sin `CASCADE` quedan huérfanos,
  apuntando a algo que ya no existe (o directamente PostgreSQL no te deja borrar
  la sesión). Con `CASCADE`, se borran solos. En ComparaLO las 6 relaciones lo
  tienen.
- **`CHECK (... >= 0)`** — una regla propia. No se aceptan segundos negativos,
  nunca, por más que el código tenga un error.
- **`TIMESTAMPTZ`** — fecha y hora **con zona horaria**. Usa siempre esta, nunca
  `TIMESTAMP` a secas. El día que alguien abra tu app desde otro país, la
  diferencia te salva.

### Practica: mete datos y pregúntale cosas

```sql
-- crear una sesión
INSERT INTO sesiones DEFAULT VALUES;

-- registrar dos intentos en ella
INSERT INTO intentos (sesion_id, numero, segundos_cronometro)
VALUES (1, 1, 252), (1, 2, 480);

-- verlos
SELECT * FROM intentos;

-- lo interesante: juntar las dos tablas
SELECT s.id, s.iniciada_en, COUNT(i.id) AS total_intentos
FROM sesiones s
LEFT JOIN intentos i ON i.sesion_id = s.id
GROUP BY s.id
ORDER BY s.iniciada_en DESC;
```

Ese último es un **JOIN**: pegar dos tablas por su relación. Es la operación
central de las bases relacionales y la que hay que entender sí o sí.

Y ahora prueba el `CASCADE`:

```sql
DELETE FROM sesiones WHERE id = 1;
SELECT * FROM intentos;   -- vacío: se fueron con la sesión
```

**Dedícale un fin de semana entero a esto.** `CREATE TABLE`, `INSERT`, `SELECT`,
`WHERE`, `JOIN`, `GROUP BY`, `UPDATE`, `DELETE`. Sin Python. Es la inversión con
mejor retorno de todo el backend, porque SQL no cambia: lo que aprendas hoy te
sirve en veinte años y en cualquier lenguaje.

### Índices (para más adelante, pero que suene)

Cuando la tabla tenga muchas filas, buscar "todos los intentos de la sesión 5"
obliga a PostgreSQL a leerlas todas. Un **índice** es como el índice de un libro:
una estructura extra que le permite ir directo.

```sql
CREATE INDEX idx_intentos_sesion ON intentos(sesion_id);
```

Regla simple: **las columnas por las que filtras o unes seguido quieren índice.**
No hace falta ahora con 20 filas, pero que sepas que existe.

> **Commit:** `docs: esquema SQL inicial` (guarda el SQL en `sql/esquema.sql`
> aunque después uses Alembic — sirve de referencia.)

---

## Parte 8 — Supabase: dónde va a vivir tu base

### Aclaremos qué es, porque casi todo el mundo lo entiende mal

**Supabase no es una alternativa a PostgreSQL. Supabase te da un PostgreSQL.**

Es una empresa que te aloja una base PostgreSQL en internet, ya instalada y
mantenida, más un panel web para ver los datos, copias de seguridad, y algunos
extras (login, subida de archivos).

En ComparaLO — y lo verifiqué buscando en todo el código — **ningún archivo
importa la librería de Supabase**. Está en `requirements.txt` pero nadie la usa.
Lo único que se toma de Supabase es la dirección de conexión:

```
DATABASE_URL=postgresql+asyncpg://usuario:clave@host:5432/postgres
```

Y esa dirección funcionaría igual con un PostgreSQL de cualquier otro sitio.

| Sin Supabase | Con Supabase |
|---|---|
| Instalas y mantienes PostgreSQL en un servidor | Te lo dan hecho en 2 minutos |
| Tú te ocupas de las copias de seguridad | Vienen incluidas |
| Ves los datos con una herramienta aparte | Trae panel web |
| Gratis (pagas el servidor) | Plan gratuito con límites |

**Conclusión para ti: aprende PostgreSQL, no Supabase.** Supabase es un lugar
donde ponerlo. Si entiendes PostgreSQL, Supabase te toma una tarde.

### Cuándo pasarte a Supabase

Ahora mismo tienes PostgreSQL en tu máquina y va perfecto para aprender. Pasa a
Supabase cuando necesites que **algo que no es tu computadora** hable con la base:
cuando publiques el backend en internet (Parte 16), o si trabajas con alguien
más.

Cuando llegue el momento:

1. Cuenta en [supabase.com](https://supabase.com) → New project.
2. Elige contraseña de base de datos (guárdala, no la vuelve a mostrar).
3. Región: la más cercana a ti.
4. Settings → Database → **Connection string** → pestaña **URI**.
5. Esa cadena va a tu `.env`, cambiando `postgresql://` por
   `postgresql+asyncpg://` (ese `+asyncpg` le dice a Python qué driver usar,
   Parte 9).

Y cuando la tengas, corres tus migraciones de Alembic contra ella (Parte 10) y
las tablas aparecen solas. Esa es la gracia.

---

## Parte 9 — SQLAlchemy: la base como clases de Python

### Qué es un ORM

Ya sabes SQL (Parte 7). Podrías escribir SQL a mano desde Python y funcionaría.
Pero es incómodo: son textos sueltos, el editor no te ayuda, y los errores
aparecen recién al ejecutar.

Un **ORM** (Object-Relational Mapper) traduce entre las tablas de la base y las
clases de Python. En lugar de esto:

```sql
SELECT * FROM sesiones WHERE id = 5;
```

escribes esto:

```python
resultado = await db.execute(select(Sesion).where(Sesion.id == 5))
```

Ventaja real: el editor te autocompleta `Sesion.` y te avisa si escribes
`Sesion.iniciado_en` cuando la columna es `iniciada_en`. Antes de ejecutar.

> **Por eso la Parte 7 va antes.** El ORM esconde el SQL, no lo elimina. El día
> que una consulta vaya lenta o devuelva algo raro, vas a tener que mirar el SQL
> que generó. Si no sabes SQL, ahí te quedas.

### Los modelos

`app/models.py`:

```python
from datetime import datetime
from sqlalchemy import ForeignKey, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class Sesion(Base):
    __tablename__ = "sesiones"

    id: Mapped[int] = mapped_column(primary_key=True)
    iniciada_en: Mapped[datetime] = mapped_column(server_default=func.now())

    intentos: Mapped[list["Intento"]] = relationship(
        back_populates="sesion",
        cascade="all, delete-orphan",
    )


class Intento(Base):
    __tablename__ = "intentos"

    id: Mapped[int] = mapped_column(primary_key=True)
    sesion_id: Mapped[int] = mapped_column(
        ForeignKey("sesiones.id", ondelete="CASCADE")
    )
    numero: Mapped[int]
    segundos_cronometro: Mapped[int]
    registrado_en: Mapped[datetime] = mapped_column(server_default=func.now())

    sesion: Mapped["Sesion"] = relationship(back_populates="intentos")
```

Compara esto con el SQL de la Parte 7. Es lo mismo, escrito en Python. Por eso
convenía verlo primero en SQL: ahora esto no es magia, es traducción.

### El driver: asyncpg

SQLAlchemy decide **qué** preguntar. El **driver** es la pieza que de verdad
habla con PostgreSQL por la red. Con `async` se usa `asyncpg`:

```powershell
pip install sqlalchemy asyncpg
```

Nunca lo llamas directamente, pero es el que hace que `+asyncpg` de la
`DATABASE_URL` tenga sentido.

### Por qué `async`

Cuando tu backend le pide algo a la base, pasan unos milisegundos donde no hace
nada, solo espera. Sin `async`, ese tiempo está muerto: si llegan 10 peticiones,
se atienden una tras otra.

Con `async`, mientras una espera a la base, el servidor atiende otra. Por eso vas
a ver `async def` y `await` por todas partes.

**La regla que cuesta al principio:** si una función es `async`, todo lo que la
llama tiene que serlo también. Se contagia hacia arriba hasta el endpoint.

### La conexión

`app/database.py`:

```python
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from app.config import settings

engine = create_async_engine(settings.DATABASE_URL)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)


async def get_db():
    async with SessionLocal() as sesion:
        yield sesion
```

Ese `get_db` es una **dependencia** de FastAPI: se la pides en el endpoint y
FastAPI te da una conexión, y la cierra sola al terminar. Aunque tu código falle.

### Una trampa real, para que no te sorprenda

En ComparaLO pasó esto: en modo asíncrono, `db.delete(objeto)` puede reventar con
un error incomprensible (`MissingGreenlet`) porque SQLAlchemy intenta cargar las
relaciones por detrás sin poder esperar.

La solución fue usar un borrado más directo y dejar que el `ON DELETE CASCADE` de
PostgreSQL hiciera el trabajo. Anótalo: cuando veas `MissingGreenlet`, es esto.

> **Commit:** `feat: modelos SQLAlchemy y conexión a la base`

---

## Parte 10 — Alembic: los cambios de la base, versionados

### El problema

Tu base tiene 2 tablas. En dos semanas quieres agregarle una columna `nota` a los
intentos. La agregas a mano con `ALTER TABLE` en tu máquina y sigues.

Ahora: la base de tu compañero no tiene esa columna. Y la del servidor tampoco. Y
el código nuevo la usa. Todo roto, en dos sitios distintos, por un cambio de diez
segundos.

### La solución

**Alembic** convierte cada cambio de la base en un **archivo numerado dentro del
repositorio**. Cualquiera clona el proyecto, corre un comando, y tiene el esquema
exacto.

```
alembic/versions/
  0001_esquema_inicial.py
  0002_agrega_nota_a_intentos.py
```

Cada archivo tiene un `upgrade()` (qué hacer) y un `downgrade()` (cómo
deshacerlo), y declara de cuál viene con `down_revision`. Es una cadena.

### Cómo se usa

```powershell
pip install alembic
alembic init -t async alembic     # solo la primera vez
```

Luego editas `alembic/env.py` para que sepa dónde están tus modelos y tu
`DATABASE_URL`. A partir de ahí, el ciclo es siempre este:

```powershell
alembic revision --autogenerate -m "esquema inicial"   # genera el archivo
alembic upgrade head                                    # lo aplica
```

`--autogenerate` compara tus modelos de Python con la base real y escribe las
diferencias solo.

**Pero siempre lee el archivo que generó antes de aplicarlo.** No es infalible:
renombrar una columna lo interpreta a veces como "borra esta y crea esta otra", y
eso es perder datos.

Comandos del día a día:

```powershell
alembic upgrade head        # aplica todo lo que falte
alembic downgrade -1        # deshace el último cambio
alembic current             # ¿en qué versión está esta base?
alembic history             # la cadena completa
```

Y el truco que vale oro cuando tocas una base compartida:

```powershell
alembic upgrade 0001:0002 --sql
```

Te **muestra** el SQL que va a ejecutar, **sin ejecutarlo**. Lo lees, y si está
bien lo aplicas.

> **La regla de oro:** desde que Alembic existe en tu proyecto, **nunca más
> toques la base a mano.** Ni un `ALTER TABLE` suelto. Cada cambio, una migración.
> El día que rompas esa regla, Alembic y la realidad dejan de coincidir y
> arreglarlo es un dolor.

> **Commit:** `feat: migraciones con Alembic`

---

## Parte 11 — Conectar los endpoints con la base

Aquí se juntan todas las piezas y tu API deja de mentir.

```python
from fastapi import Depends, FastAPI, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.models import Intento, Sesion
from app import schemas

app = FastAPI(title="Contador de Intentos")


@app.post("/api/sesiones", status_code=201)
async def crear_sesion(db: AsyncSession = Depends(get_db)) -> schemas.SesionSalida:
    sesion = Sesion()
    db.add(sesion)
    await db.commit()
    await db.refresh(sesion)
    return sesion


@app.post("/api/sesiones/{sesion_id}/intentos", status_code=201)
async def registrar_intento(
    sesion_id: int,
    datos: schemas.IntentoCrear,
    db: AsyncSession = Depends(get_db),
) -> schemas.IntentoSalida:
    sesion = await db.get(Sesion, sesion_id)
    if sesion is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "esa sesión no existe")

    # el número siguiente lo decide el servidor, no el cliente
    ultimo = await db.scalar(
        select(func.max(Intento.numero)).where(Intento.sesion_id == sesion_id)
    )
    intento = Intento(
        sesion_id=sesion_id,
        numero=(ultimo or 0) + 1,
        segundos_cronometro=datos.segundos_cronometro,
    )
    db.add(intento)
    await db.commit()
    await db.refresh(intento)
    return intento
```

Tres cosas para fijarse:

**1. `Depends(get_db)`** — no creas la conexión tú. Se la pides a FastAPI y él te
la da y la cierra al terminar, pase lo que pase. Eso es **inyección de
dependencias**: pides lo que necesitas y alguien te lo trae.

**2. `raise HTTPException(404, ...)`** — la forma de responder un error. FastAPI
corta ahí y devuelve el código correcto. No `return {"error": "..."}` con un 200
— eso miente sobre lo que pasó.

**3. El número del intento lo calcula el servidor.** Podrías dejar que la página
mandara `numero: 3`, pero entonces dos pestañas abiertas mandarían el mismo. **Lo
que se pueda decidir en el servidor, se decide en el servidor.** El cliente
manda datos, no verdades.

### La regla que resume todo el backend

> **Nunca confíes en lo que llega de afuera.**

El frontend es de mentira. Cualquiera puede abrir la consola del navegador y
mandar lo que quiera a tu backend, saltándose tu HTML por completo. Validar en la
página es por comodidad del usuario; validar en el backend es lo único real.

### Organizar el código cuando crezca

Con 5 endpoints, `main.py` aguanta. Cuando sean 20, sepáralo así (es la estructura
de ComparaLO, con 58 endpoints, y funciona):

```
app/
  main.py          ← crea la app, junta los routers
  config.py        ← variables de entorno
  database.py      ← la conexión
  models.py        ← las tablas (o carpeta models/ con un archivo por tabla)
  schemas.py       ← los esquemas de Pydantic
  routers/
    sesiones.py    ← los endpoints de sesiones
    intentos.py    ← los endpoints de intentos
  services/
    ...            ← la lógica que no es ni web ni base de datos
```

La idea: **cada archivo con un solo trabajo.** El router recibe y responde. El
service piensa. El model guarda. Cuando algo falla, sabes en qué archivo mirar.

> **Commit:** `feat: los endpoints ya guardan en la base de datos`

---

## Parte 12 — Conectar el frontend (CORS)

Ahora cambias tu `code.html` para que en vez de guardar en memoria, le hable al
backend:

```javascript
const API = "http://127.0.0.1:8000";

async function registrarIntento(sesionId, segundos) {
    const respuesta = await fetch(`${API}/api/sesiones/${sesionId}/intentos`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ segundos_cronometro: segundos }),
    });
    if (!respuesta.ok) throw new Error("no se pudo registrar");
    return await respuesta.json();
}
```

### Y aquí te vas a estrellar con CORS

La primera vez que lo pruebes, la consola del navegador va a decir algo como
*"blocked by CORS policy"*.

**Qué pasa:** el navegador tiene una regla de seguridad. Una página servida desde
un sitio no puede llamar a otro sitio distinto, salvo que ese otro sitio diga
expresamente que la deja. Es para que una web maliciosa no pueda hacer peticiones
a tu banco usando tu sesión.

Tu HTML abierto como archivo, y tu backend en `127.0.0.1:8000`, son sitios
distintos para el navegador.

**Cómo se arregla** — el backend da permiso:

```python
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5500", "http://127.0.0.1:5500"],
    allow_methods=["*"],
    allow_headers=["*"],
)
```

**No pongas `allow_origins=["*"]`.** Funciona, y por eso todo el mundo lo copia,
pero significa "que me llame cualquier página de internet". Pon las direcciones
que de verdad usas.

> **Truco:** para que tu HTML tenga una dirección de verdad, ábrelo con la
> extensión **Live Server** de VS Code en vez de doble clic. Te lo sirve en
> `http://127.0.0.1:5500` y todo encaja mejor.

Cuando esto funcione, recarga la página con F5. Tus intentos siguen ahí.

**Ese es el momento en que entiendes para qué sirve un backend.** Todo lo anterior
fue para llegar acá.

> **Commit:** `feat: el frontend ya habla con el backend`

---

## Parte 13 — Pruebas automáticas

En `tecnologias.md` está esta frase sobre ComparaLO: *"No hay pytest en las
dependencias. Todo se probó con scripts sueltos escritos a mano. **En tu proyecto
nuevo, pon el framework de pruebas el primer día** — después cuesta muchísimo
más."*

Hazle caso. Y no hace falta que sea el primer día literal: ponlo aquí, cuando ya
tienes endpoints reales que probar.

### Qué es

Un programa que usa tu programa y comprueba que hace lo que debe. En vez de abrir
`/docs` y apretar botones a mano cada vez que cambias algo, corres un comando.

```powershell
pip install pytest httpx pytest-asyncio
```

`tests/test_intentos.py`:

```python
import pytest
from httpx import ASGITransport, AsyncClient
from app.main import app


@pytest.mark.asyncio
async def test_registrar_intento_en_sesion_inexistente_da_404():
    transporte = ASGITransport(app=app)
    async with AsyncClient(transport=transporte, base_url="http://test") as cliente:
        r = await cliente.post(
            "/api/sesiones/9999/intentos",
            json={"segundos_cronometro": 100},
        )
    assert r.status_code == 404
```

Y corres:

```powershell
pytest
```

### Por qué vale la pena aunque parezca trabajo extra

No es para encontrar errores hoy. Es para que dentro de dos meses, cuando toques
algo, sepas **en 5 segundos** si rompiste algo de lo que ya andaba. Sin pruebas,
cada cambio da miedo, y el miedo es lo que hace que los proyectos se paralicen.

Empieza con tres pruebas: el caso feliz, el 404, y el dato inválido. Ya con eso
ganas mucho.

> **Commit:** `test: primeras pruebas de los endpoints`

---

## Parte 14 — Autenticación (solo si hace falta)

**Pregúntate primero si la necesitas.** Si el contador es solo tuyo y corre en tu
máquina, no. Si va a estar en internet y cada persona debe ver solo sus sesiones,
sí.

### Las dos piezas

**bcrypt — guardar contraseñas.** No se guarda `micontraseña123`. Se guarda algo
así:

```
$2b$12$KIXvT3Y8n9pQm2LqF7RxUeH...
```

Eso es un **hash**: una operación que va en un solo sentido. Al iniciar sesión se
repite la operación con lo que escribiste y se comparan los resultados. Si roban
tu base, no se llevan ni una contraseña legible.

**Regla sin excepciones: las contraseñas nunca se guardan tal cual, ni cifradas
de forma reversible. Solo hasheadas.**

**JWT — saber quién es quién.** Cuando inicias sesión, el servidor te da un texto
largo (un **token**) que la app manda en cada petición siguiente.

Lo importante: va **firmado**. El servidor no guarda una lista de quién está
conectado; solo comprueba la firma. Si alguien cambia una letra, no cuadra y se
rechaza.

**Cuidado:** un JWT no está cifrado, solo firmado. Cualquiera que lo tenga puede
leer qué dice **y usarlo como si fuera tú** hasta que caduque. Por eso nunca se
pega en un chat ni en una captura de pantalla.

Cuando llegue el momento, esto es un módulo cerrado: registro, login, y una
dependencia `usuario_actual` que protege los endpoints. Se entiende bien de una
sentada.

---

## Parte 15 — Docker

### El problema

Tu backend funciona en tu máquina. Lo subes al servidor y falla: allá hay otra
versión de Python, falta una librería del sistema, la zona horaria es otra. El
clásico *"en mi computadora sí funcionaba"*.

### La solución

**Docker** empaqueta tu app con **todo lo que necesita para correr**: la versión
de Python, las librerías, hasta el sistema operativo de base. Ese paquete (una
**imagen**) funciona igual en cualquier lado.

No es una máquina virtual: es mucho más liviano, comparte el núcleo del sistema.

`Dockerfile`:

```dockerfile
FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

CMD alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}
```

Dos detalles que importan:

**1. El `requirements.txt` se copia antes que el resto del código.** Docker
guarda cada paso en caché. Si copiaras todo junto, cada vez que cambies una línea
volvería a instalar todas las librerías. Así, solo reinstala cuando cambian las
dependencias.

**2. `alembic upgrade head && uvicorn ...` — en ese orden.** Primero migra la
base, después levanta el servidor. Si el código nuevo espera una columna que no
existe todavía, falla feo.

Y `0.0.0.0` en vez de `127.0.0.1`: dentro del contenedor, `127.0.0.1` significa
"solo yo mismo" y nadie de afuera podría entrar.

```powershell
docker build -t contador-backend .
docker run -p 8000:8000 --env-file .env contador-backend
```

**Deja Docker para el final.** Es una capa más de cosas que pueden fallar, y
mientras aprendes lo que quieres es que fallen pocas cosas a la vez.

> **Commit:** `chore: dockeriza la aplicación`

---

## Parte 16 — Publicarlo en internet

Última pieza: que tu backend deje de vivir solo en tu computadora.

### Las opciones

| Dónde | Cómo es |
|---|---|
| **Render / Railway / Fly.io** | Conectas el repo de GitHub y despliega solo. Tienen plan gratis. **Empieza por aquí.** |
| **VPS (DigitalOcean, Hetzner)** | Alquilas una computadora entera. Control total, más trabajo. Es lo que usa ComparaLO. |

Para aprender, un servicio tipo Render: conectas GitHub, detecta tu Dockerfile,
y cada `git push` publica la versión nueva.

### La lista antes de publicar

- [ ] `.env` **no** está en GitHub (`git log --all -- .env` no debe devolver nada)
- [ ] Las variables de entorno están puestas en el panel del hosting
- [ ] `DATABASE_URL` apunta a la base de producción (Supabase), no a tu máquina
- [ ] `--reload` **no** está en el comando de arranque
- [ ] `allow_origins` de CORS tiene la dirección real de tu frontend
- [ ] `alembic upgrade head` corre antes de levantar el servidor
- [ ] Un endpoint `/health` que devuelva `{"ok": true}` para que el hosting sepa
      si sigue vivo

### Recuerda

En producción **no hay archivo `.env`**: las variables se ponen en el panel del
servicio. Y como se leen al arrancar, después de cambiarlas hay que **reiniciar**
para que surtan efecto.

---

## Resumen: el orden en una pantalla

```
  0.  Decidir qué se guarda            ← papel y lápiz, 15 minutos
  1.  Preparar la máquina              ← ya casi lo tienes
  2.  Git + GitHub + .gitignore        ← EL PRIMER PASO PRÁCTICO
  3.  Entorno virtual                  ← .venv y requirements.txt
  4.  FastAPI: endpoints falsos        ← ver /docs funcionando
  5.  Pydantic                         ← validar lo que entra y sale
  6.  .env + config.py                 ← secretos fuera del código
  7.  PostgreSQL SOLO (SQL puro)       ← ⭐ el fin de semana mejor invertido
  8.  Supabase                         ← solo cuando lo necesites en internet
  9.  SQLAlchemy                       ← la base como clases de Python
 10.  Alembic                          ← ⭐ cada cambio de la base, un archivo
 11.  Endpoints reales                 ← se juntan todas las piezas
 12.  Conectar code.html (CORS)        ← 🎉 F5 y los datos siguen ahí
 13.  pytest                           ← antes de que el proyecto crezca
 14.  JWT + bcrypt                     ← solo si hay varios usuarios
 15.  Docker                           ← empaquetar
 16.  Publicar                         ← que exista para el mundo
```

### Calendario realista

| Semana | Qué | Meta concreta |
|---|---|---|
| 1 | Partes 0–3 | El repo existe, el entorno anda, hiciste 5 commits |
| 2 | Partes 4–6 | `/docs` abierto con tus 5 endpoints (aunque mientan) |
| 3 | **Parte 7** | SQL a mano hasta que los JOIN te salgan sin pensar |
| 4 | Partes 9–10 | Modelos + una migración aplicada |
| 5 | Parte 11 | Los endpoints guardan de verdad |
| 6 | Parte 12 | **Recargas la página y todo sigue ahí** ← el gran momento |
| 7+ | 13–16 | Pruebas, Docker, publicar, y auth si hace falta |

No es una carrera. Si la semana 3 te toma dos, mejor: es la que más rinde.

---

## Errores clásicos que te vas a comer

Los pongo juntos para que cuando pase, lo reconozcas y no pierdas la tarde.

**"Subí el `.env` sin querer."**
Borrarlo no basta: sigue en la historia de Git. **Cambia la contraseña.** Es lo
único que arregla de verdad.

**"Instalé la librería y dice que no la encuentra."**
El entorno virtual no está activo. Mira si el prompt empieza con `(.venv)`.

**"Cambié el `.env` y no pasa nada."**
Se lee al arrancar. Reinicia el servidor.

**"blocked by CORS policy"**
Parte 12. El backend tiene que dar permiso explícito.

**"Toqué la base a mano y ahora Alembic se queja."**
Desde que Alembic existe, cada cambio es una migración. Sin excepciones.

**"MissingGreenlet"**
SQLAlchemy asíncrono intentando cargar una relación por detrás. Parte 9.

**"Funciona en mi máquina pero no en el servidor."**
Casi siempre: falta una variable de entorno, o las migraciones no corrieron.

**"Me salió 422 y no sé por qué."**
Es Pydantic rechazando los datos. La respuesta trae el detalle de qué campo y
qué esperaba. **Léela**, ahí está la respuesta.

**"Puse `allow_origins=['*']` porque no funcionaba."**
Funciona, sí. Pero es abrirle la puerta a cualquier página de internet. Pon las
direcciones reales.

---

## Lo último

Dos consejos que valen más que toda la lista técnica:

**Una cosa a la vez.** El impulso es instalar Docker, Supabase, FastAPI y
PostgreSQL el mismo día. No lo hagas. Cuando algo falle — y va a fallar — no vas
a saber cuál de las cuatro es. Haz que funcione una, haz commit, y pasa a la
siguiente.

**Escribe lo que aprendes.** `tecnologias.md` es útil precisamente porque alguien
se sentó a escribir "esto es lo que pasó y esto es lo que haría distinto". Ve
anotando tus propios tropiezos en este archivo, al final de cada parte. Dentro de
seis meses te vas a agradecer.

---

*Este documento acompaña a `tecnologias.md` (qué se usó en ComparaLO) y a
`code.html` (el frontend que este backend va a servir).*
