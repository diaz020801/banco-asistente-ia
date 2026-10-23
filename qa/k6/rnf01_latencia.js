// RNF-01 (F-11): p95 ≤ 1,5 s con la mezcla de la sección 5 y N usuarios a la vez.
//
// Mezcla: 50 % críticas (plantilla), 25 % informativas repetidas (caché) y 25 % nuevas (modelo).
// ttft = evento `done.ttft_ms`, medido por el servidor hasta el primer fragmento (definición
// acordada el 22/10/2026). k6 no lee el SSE por partes, así que del lado del cliente solo mide
// el total (http_req_duration), que incluye TLS 1.3 por Caddy.
//
// Uso: qa\k6\correr_k6.ps1 (prepara token y caché, corre 1, 5 y 10 usuarios y guarda la evidencia)
//   k6 run -e DATOS=<json> -e USUARIOS=5 qa/k6/rnf01_latencia.js
import { check } from 'k6';
import exec from 'k6/execution';
import { Rate, Trend } from 'k6/metrics';
import { abrirConversacion, DATOS, enviar, OPCIONES_TLS } from './comun.js';

const USUARIOS = Number(__ENV.USUARIOS || 5);
const PETICIONES = Number(__ENV.PETICIONES || 40);
const META_MS = 1500;
const TIPOS = ['critica', 'nueva', 'critica', 'repetida'];
// Nuevas: el número cambia en cada una (y en cada corrida), así nunca coinciden con la caché.
const NUEVAS = [
  '¿Qué tasa paga el plazo fijo a {n} días?',
  '¿Cuánto rinde un depósito de {n} soles en un año?',
  '¿Qué comisión cobran por retirar {n} soles en un cajero de otro banco?',
  '¿Puedo pagar mi préstamo en {n} cuotas?',
];

const ttft = new Trend('ttft_ms', true);
const completas = new Rate('completas');
const tls13 = new Rate('tls13');

export const options = {
  ...OPCIONES_TLS,
  scenarios: {
    mezcla: {
      executor: 'shared-iterations',
      vus: USUARIOS,
      iterations: PETICIONES,
      maxDuration: '15m',
    },
  },
  thresholds: {
    ttft_ms: [`p(95)<${META_MS}`],
    'ttft_ms{tipo:critica}': ['p(95)<1500'],
    'ttft_ms{tipo:repetida}': ['p(95)<1500'],
    'ttft_ms{tipo:nueva}': ['p(95)<1500'],
    'http_req_duration{tipo:critica}': ['p(95)>0'],
    'http_req_duration{tipo:repetida}': ['p(95)>0'],
    'http_req_duration{tipo:nueva}': ['p(95)>0'],
    completas: ['rate==1'],
    tls13: ['rate==1'],
  },
  summaryTrendStats: ['med', 'p(95)', 'max'],
};

export function setup() {
  return { semilla: Math.floor(Date.now() / 1000) % 100000 };
}

function consulta(i, semilla) {
  const tipo = TIPOS[i % 4];
  const k = Math.floor(i / 4);
  if (tipo === 'critica') return [tipo, DATOS.criticas[i % DATOS.criticas.length]];
  if (tipo === 'nueva') return [tipo, NUEVAS[k % NUEVAS.length].replace('{n}', `${semilla + i}`)];
  return [tipo, DATOS.frecuentes[k % DATOS.frecuentes.length]];
}

export default function (datos) {
  const [tipo, texto] = consulta(exec.scenario.iterationInTest, datos.semilla);
  const id = abrirConversacion();
  const { respuesta, done } = enviar(id, texto, { tipo });
  const ok = check(respuesta, {
    'HTTP 200': (r) => r.status === 200,
    'termina con done': () => done !== undefined,
  });
  completas.add(ok);
  tls13.add(respuesta.tls_version === 'tls1.3');
  if (done) ttft.add(done.datos.ttft_ms, { tipo });
}
