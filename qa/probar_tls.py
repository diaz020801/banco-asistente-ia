"""RNF-02: el backend solo acepta TLS 1.3 (Caddy delante de FastAPI).

Requiere la demo levantada: docker compose -f infra/docker-compose.yml up -d --build
Comprueba contra https://localhost:8443:
  1. TLS 1.2 forzado → la conexión DEBE fallar.
  2. TLS 1.3 → conecta (versión y cifrado negociados).
  3. Certificado válido para "localhost" según la CA local de Caddy.
  4. /health responde por HTTPS.
  5. El chat responde por streaming SSE a través de Caddy.
  6. openssl s_client -tls1_2 (falla) y -tls1_3 (conecta), si openssl está disponible.
  7. Headers de seguridad.

Uso (PowerShell, desde backend/ con el entorno virtual activo):
    python ..\\qa\\probar_tls.py --guardar
"""

import argparse
import asyncio
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent))
from medir_latencia_llm import RAIZ, token_de_carlos  # noqa: E402

HOST, PUERTO = "localhost", 8443
OPENSSL_GIT = Path("C:/Program Files/Git/usr/bin/openssl.exe")


def raiz_de_caddy() -> Path:
    destino = Path(tempfile.mkdtemp()) / "caddy_root.crt"
    docker = shutil.which("docker") or "docker"
    subprocess.run(  # noqa: S603 - comando fijo
        [docker, "cp", "banco_caddy:/data/caddy/pki/authorities/local/root.crt", str(destino)],
        check=True, capture_output=True,
    )  # fmt: skip
    return destino


def contexto(version: ssl.TLSVersion, ca: Path | None) -> ssl.SSLContext:
    ctx = ssl.create_default_context(cafile=str(ca)) if ca else ssl.create_default_context()
    if ca is None:
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
    ctx.minimum_version = ctx.maximum_version = version
    return ctx


def conectar(version: ssl.TLSVersion, ca: Path | None) -> tuple[bool, str]:
    try:
        with (
            socket.create_connection((HOST, PUERTO), timeout=5) as crudo,
            contexto(version, ca).wrap_socket(crudo, server_hostname=HOST) as tls,
        ):
            return True, f"{tls.version()} · {tls.cipher()[0]}"
    except (ssl.SSLError, OSError) as error:
        return False, f"{type(error).__name__}: {error}"


def openssl(bandera: str, ca: Path) -> str:
    """openssl no envía SNI para "localhost" si no se le pide (-servername): sin SNI, Caddy no sabe
    qué certificado usar y corta con 'internal error' (comprobado el 23/10/2026)."""
    ejecutable = shutil.which("openssl") or (str(OPENSSL_GIT) if OPENSSL_GIT.exists() else None)
    if ejecutable is None:
        return "openssl no disponible"
    salida = subprocess.run(  # noqa: S603 - comando fijo
        [ejecutable, "s_client", "-connect", f"127.0.0.1:{PUERTO}", "-servername", HOST,
         "-CAfile", str(ca), bandera, "-brief"],
        input="", capture_output=True, text=True, timeout=15, check=False,
    )  # fmt: skip
    lineas = (salida.stdout + salida.stderr).strip().splitlines()
    claves = ("Protocol", "alert", "Cipher", "Verification", "ESTABLISHED")
    relevantes = [x.strip() for x in lineas if any(c in x for c in claves)]
    return " | ".join(relevantes[:4]) or " | ".join(lineas[:2])


async def chat_por_caddy(ca: Path) -> str:
    cabeceras = {"Authorization": f"Bearer {await token_de_carlos()}"}
    base = f"https://{HOST}:{PUERTO}/api/v1/chat"
    async with httpx.AsyncClient(base_url=base, verify=str(ca), headers=cabeceras) as api:
        conversacion = (await api.post("/conversaciones")).json()["id_conversacion"]
        async with api.stream(
            "POST",
            f"/conversaciones/{conversacion}/mensajes",
            json={"contenido": "¿cuánta plata tengo?"},
        ) as r:
            eventos = [
                x[7:] for x in [ln async for ln in r.aiter_lines()] if x.startswith("event: ")
            ]
            return f"HTTP {r.status_code} · {r.headers['content-type']} · eventos: {eventos}"


def comprobaciones(ca: Path) -> list[tuple[str, bool, str]]:
    ok12, detalle12 = conectar(ssl.TLSVersion.TLSv1_2, None)
    ok13, detalle13 = conectar(ssl.TLSVersion.TLSv1_3, None)
    okca, detalleca = conectar(ssl.TLSVersion.TLSv1_3, ca)
    salud = httpx.get(f"https://{HOST}:{PUERTO}/health", verify=str(ca))
    cabeceras = {k: salud.headers.get(k) for k in ("strict-transport-security", "server")}
    return [
        ("1. TLS 1.2 forzado se rechaza", not ok12, detalle12),
        ("2. TLS 1.3 conecta", ok13 and "TLSv1.3" in detalle13, detalle13),
        ("3. Certificado válido para localhost (CA de Caddy)", okca, detalleca),
        ("4. /health por HTTPS", salud.status_code == 200, f"HTTP {salud.status_code}"),
        ("7. Headers de seguridad (HSTS, sin Server)", bool(cabeceras["strict-transport-security"])
         and cabeceras["server"] is None, str(cabeceras)),
    ]  # fmt: skip


def reporte(resultados: list[tuple[str, bool, str]], extras: list[str]) -> str:
    cumple = all(ok for _, ok, _ in resultados)
    lineas = [
        "EVIDENCIA RNF-02 - TLS 1.3 (Caddy delante del backend)",
        f"Fecha: {datetime.now():%Y-%m-%d %H:%M} · https://{HOST}:{PUERTO} · Caddyfile: "
        "protocols tls1.3 · certificado de la CA local de Caddy",
        f"Resultado: {'CUMPLE: solo acepta TLS 1.3' if cumple else 'NO CUMPLE'}",
        "-" * 100,
        *(
            f"[{'OK' if ok else 'FALLA'}] {nombre}\n       {detalle}"
            for nombre, ok, detalle in resultados
        ),
        *extras,
    ]
    return "\n".join(lineas) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--guardar", action="store_true")
    argumentos = parser.parse_args()
    ca = raiz_de_caddy()
    resultados = comprobaciones(ca)
    extras = [
        f"[INFO] 5. Chat SSE a través de Caddy: {asyncio.run(chat_por_caddy(ca))}",
        f"[INFO] 6. openssl s_client -tls1_2: {openssl('-tls1_2', ca)}",
        f"[INFO] 6. openssl s_client -tls1_3: {openssl('-tls1_3', ca)}",
    ]
    texto = reporte(resultados, extras)
    sys.stdout.buffer.write(texto.encode("utf-8"))
    if argumentos.guardar:
        nombre = f"rnf02_tls13_{datetime.now():%Y-%m-%d}.txt"
        (RAIZ / "docs" / "evidencias" / nombre).write_text(texto, encoding="utf-8")
    return 0 if all(ok for _, ok, _ in resultados) else 1


if __name__ == "__main__":
    raise SystemExit(main())
