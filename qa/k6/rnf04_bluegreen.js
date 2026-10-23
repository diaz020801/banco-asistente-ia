// RNF-04 (F-11): cambiar el modelo azul → verde con 0 conversaciones interrumpidas.
//
// Escenario "en_curso": 50 conversaciones con el azul envían su 1.er mensaje a la vez y luego el 2.º.
// Escenario "cambio": a los 5 s (mensajes en curso) el administrador activa el verde.
// Escenario "nuevas": 10 conversaciones abiertas DESPUÉS del cambio.
// Criterios: todos los mensajes terminan con `done`; el 2.º mensaje de cada conversación lo
// responde el mismo color que el 1.º (drenado); las nuevas las responde el verde.
// Al terminar se vuelve al azul (reversión).
//
// Uso: qa\k6\correr_k6.ps1, o bien
//   k6 run -e DATOS=<json> -e ADMIN_KEY=<clave> qa/k6/rnf04_bluegreen.js
import http from 'k6/http';
import { check, sleep } from 'k6';
import { Counter, Rate, Trend } from 'k6/metrics';
import { abrirConversacion, API, cabeceras, enviar, OPCIONES_TLS } from './comun.js';

const CONVERSACIONES = 50;
const NUEVAS = 10;
const SEGUNDOS_ANTES_DEL_CAMBIO = 5;
// Una pregunta con un número distinto por mensaje: no está en la caché, la redacta el modelo
// y el mensaje sigue en curso cuando llega el cambio.
const PREGUNTA = '¿Qué tasa paga el plazo fijo a {n} días?';

const interrumpidos = new Counter('mensajes_interrumpidos');
const drenado = new Rate('mismo_color_que_al_empezar');
const nuevasEnVerde = new Rate('nuevas_en_verde');
const cambioMs = new Trend('activacion_verde_ms', true);

export const options = {
  ...OPCIONES_TLS,
  scenarios: {
    en_curso: { executor: 'per-vu-iterations', vus: CONVERSACIONES, iterations: 1, exec: 'enCurso', maxDuration: '20m' },
    cambio: { executor: 'per-vu-iterations', vus: 1, iterations: 1, exec: 'cambio', startTime: `${SEGUNDOS_ANTES_DEL_CAMBIO}s` },
    nuevas: { executor: 'per-vu-iterations', vus: NUEVAS, iterations: 1, exec: 'nueva', startTime: `${SEGUNDOS_ANTES_DEL_CAMBIO}s`, maxDuration: '20m' },
  },
  thresholds: {
    mensajes_interrumpidos: ['count==0'],
    mismo_color_que_al_empezar: ['rate==1'],
    nuevas_en_verde: ['rate==1'],
    activacion_verde_ms: ['max>0'],
  },
  summaryTrendStats: ['med', 'p(95)', 'max'],
};

const admin = () => cabeceras({ 'X-Admin-Key': __ENV.ADMIN_KEY });

function modelos() {
  return http.get(`${API}/admin/modelos`, admin()).json();
}

function activar(color) {
  const destino = modelos().find((m) => m.color === color);
  return http.post(`${API}/admin/modelos/${destino.id_modelo}/activar`, null, admin());
}

function mensaje(idConversacion, n, fase) {
  const { respuesta, meta, done } = enviar(idConversacion, PREGUNTA.replace('{n}', `${n}`), { fase });
  const ok = check(respuesta, { [`${fase}: termina con done`]: () => done !== undefined });
  interrumpidos.add(ok ? 0 : 1); // se suma siempre para que la métrica aparezca aunque sea 0
  return meta ? meta.datos.modelo.color : null;
}

export function setup() {
  if (activar('azul').status !== 200) throw new Error('No se pudo dejar el azul activo al empezar');
  return { semilla: Math.floor(Date.now() / 1000) % 100000 };
}

export function enCurso(datos) {
  const id = abrirConversacion();
  const n = datos.semilla + __VU * 2;
  const primero = mensaje(id, n, '1_durante_el_cambio');
  const segundo = mensaje(id, n + 1, '2_despues_del_cambio');
  drenado.add(primero !== null && primero === segundo);
}

export function cambio() {
  const r = activar('verde');
  check(r, { 'activar verde: HTTP 200': (x) => x.status === 200 });
  cambioMs.add(r.timings.duration);
}

export function nueva(datos) {
  // Espera a que el verde quede activo: la prueba de humo hace cola en Ollama detrás de los 50
  // mensajes en curso (medido: ~1 min). Hasta 3 min.
  for (let i = 0; i < 360 &&!modelos().some((m) => m.color === 'verde' && m.activo); i += 1) sleep(0.5);
  const id = abrirConversacion();
  nuevasEnVerde.add(mensaje(id, datos.semilla + 1000 + __VU, '3_nuevas') === 'verde');
}

export function teardown() {
  activar('azul'); // reversión: dejar todo como estaba
}
