// Funciones compartidas por los scripts de k6 del banco.
import http from 'k6/http';

export const BASE = __ENV.BASE || 'https://localhost:8443';
export const API = `${BASE}/api/v1`;
export const DATOS = JSON.parse(open(__ENV.DATOS));

export const OPCIONES_TLS = {
  // La CA de Caddy es interna: el certificado se verifica en qa/probar_tls.py (RNF-02).
  // Aquí se exige TLS 1.3 y se comprueba en cada respuesta.
  insecureSkipTLSVerify: true,
  tlsVersion: { min: http.TLS_1_3, max: http.TLS_1_3 },
};

export function cabeceras(extra = {}) {
  return {
    headers: {
      Authorization: `Bearer ${DATOS.token}`,
      'Content-Type': 'application/json',
      ...extra,
    },
  };
}

export function abrirConversacion() {
  const r = http.post(`${API}/chat/conversaciones`, null, cabeceras());
  return r.status === 201 || r.status === 200 ? r.json('id_conversacion') : null;
}

// El backend responde con SSE (event: ... / data: ...). k6 recibe el cuerpo completo.
export function eventos(cuerpo) {
  const lista = [];
  let evento = null;
  for (const linea of (cuerpo || '').split(/\r?\n/)) {
    if (linea.startsWith('event: ')) evento = linea.slice(7);
    else if (linea.startsWith('data: ')) lista.push({ evento, datos: JSON.parse(linea.slice(6)) });
  }
  return lista;
}

export function enviar(idConversacion, contenido, etiquetas = {}) {
  const r = http.post(
    `${API}/chat/conversaciones/${idConversacion}/mensajes`,
    JSON.stringify({ contenido }),
    { ...cabeceras(), tags: etiquetas, timeout: '600s' },
  );
  const lista = r.status === 200 ? eventos(r.body) : [];
  const buscar = (nombre) => lista.find((e) => e.evento === nombre);
  return { respuesta: r, meta: buscar('meta'), done: buscar('done') };
}
