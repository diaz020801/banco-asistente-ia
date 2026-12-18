"""RNF-05: revisa el FORMATO del set de prueba antes de entregarlo (no lo evalúa).

Lo corre quien escribe `consultas_prueba.jsonl`. A propósito NO usa el clasificador ni muestra
aciertos: si mostrara qué consultas falla, el set dejaría de ser independiente (ver
qa/dataset/README.md). Solo revisa que el evaluador lo pueda leer y que la prueba sea válida:

- errores (hay que corregirlos): JSON inválido, campos faltantes o de más, id repetido, intención
  desconocida, texto vacío o de más de 1000 caracteres, consulta repetida, consulta copiada del
  set de desarrollo o de un set de prueba ya usado (v1, v2), marcador mal escrito.
- avisos (revisar): total distinto de 700, % de críticas lejos del 80 %, intenciones con pocos
  casos.

Uso (PowerShell, desde backend/ con el entorno virtual activo):
    python ..\\qa\\validar_dataset.py ..\\qa\\dataset\\consultas_prueba.jsonl
"""

import argparse
import json
import re
import sys
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from conjuntos import conjunto  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
# Sets con los que ya se ajustó el clasificador: un set nuevo no puede repetir sus frases.
# v1 y v2 fueron sets de prueba: midieron 93 % y 95 % y desde entonces son de desarrollo.
SETS_USADOS = [
    RAIZ / "qa" / "dataset" / "consultas_desarrollo.jsonl",
    RAIZ / "qa" / "dataset" / "consultas_prueba_v1.jsonl",
    RAIZ / "qa" / "dataset" / "consultas_prueba_v2.jsonl",
]
CRITICAS = {"consultar_saldo", "consultar_movimientos", "transferir", "bloquear_tarjeta"}
INTENCIONES = CRITICAS | {"consulta_producto", "saludo", "fuera_de_dominio"}
CAMPOS = {"id", "texto", "intencion"}
TOTAL_ESPERADO = 700
CRITICAS_ESPERADAS = 0.80
MINIMO_POR_INTENCION = 10
MAX_CARACTERES = 1000  # lo mismo que acepta el chat (MensajeCrear.contenido)
MARCADOR = re.compile(r"\[[^\]]*\]")
MARCADOR_VALIDO = re.compile(r"^\[(CCI|CUENTA|TARJETA|DNI|DOCUMENTO|CORREO|TELEFONO)_\d{1,2}\]$")


@dataclass
class Reporte:
    errores: list[str] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)
    por_intencion: Counter = field(default_factory=Counter)

    @property
    def total(self) -> int:
        return sum(self.por_intencion.values())


def normalizar(texto: str) -> str:
    """Sin tildes, minúsculas y espacios simples: "¿Cuánto  TENGO?" == "¿cuanto tengo?"."""
    sin_tildes = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return " ".join(sin_tildes.lower().split())


def textos_de_desarrollo(rutas: list[Path] = SETS_USADOS) -> set[str]:
    textos: set[str] = set()
    for ruta in rutas:
        lineas = ruta.read_text(encoding="utf-8").splitlines() if ruta.exists() else []
        textos |= {normalizar(json.loads(x)["texto"]) for x in lineas if x.strip()}
    return textos


def _revisar_fila(fila: object, numero: int) -> list[str]:
    if not isinstance(fila, dict):
        return [f"línea {numero}: no es un objeto JSON"]
    errores = []
    if set(fila) != CAMPOS:
        errores.append(
            f"línea {numero}: campos {sorted(fila)}; deben ser exactamente {sorted(CAMPOS)}"
        )
    texto = fila.get("texto")
    if not isinstance(texto, str) or not texto.strip() or len(texto) > MAX_CARACTERES:
        errores.append(
            f"línea {numero}: texto vacío, no es texto o pasa de {MAX_CARACTERES} caracteres"
        )
    if fila.get("intencion") not in INTENCIONES:
        errores.append(f"línea {numero}: intención desconocida {fila.get('intencion')!r}")
    if isinstance(texto, str):
        malos = [m for m in MARCADOR.findall(texto) if not MARCADOR_VALIDO.match(m)]
        if malos:
            errores.append(f"línea {numero}: marcador mal escrito {malos} (p. ej. [CCI_1])")
    return errores


def _revisar_repetidos(
    filas: list[tuple[int, dict]], desarrollo: set[str], reporte: Reporte
) -> None:
    ids: dict[str, int] = {}
    textos: dict[str, int] = {}
    for numero, fila in filas:
        if fila["id"] in ids:
            reporte.errores.append(
                f"línea {numero}: id {fila['id']!r} repetido (línea {ids[fila['id']]})"
            )
        ids.setdefault(fila["id"], numero)
        clave = normalizar(fila["texto"])
        if clave in textos:
            reporte.errores.append(
                f"línea {numero}: consulta repetida (igual a la línea {textos[clave]})"
            )
        textos.setdefault(clave, numero)
        if clave in desarrollo:
            reporte.errores.append(f"línea {numero}: está en el set de DESARROLLO; escribe otra")


def _revisar_distribucion(reporte: Reporte) -> None:
    total = reporte.total
    if total != TOTAL_ESPERADO:
        reporte.avisos.append(f"hay {total} consultas; se esperaban {TOTAL_ESPERADO}")
    if total:
        criticas = sum(reporte.por_intencion[i] for i in CRITICAS) / total
        if abs(criticas - CRITICAS_ESPERADAS) > 0.05:
            reporte.avisos.append(f"críticas = {criticas:.0%}; la distribución sugerida es 80 %")
    for intencion in sorted(INTENCIONES):
        if reporte.por_intencion[intencion] < MINIMO_POR_INTENCION:
            reporte.avisos.append(
                f"{intencion}: solo {reporte.por_intencion[intencion]} casos "
                f"(mínimo sugerido {MINIMO_POR_INTENCION})"
            )


def validar(lineas: list[str], desarrollo: set[str]) -> Reporte:
    reporte = Reporte()
    validas: list[tuple[int, dict]] = []
    for numero, linea in enumerate(lineas, start=1):
        if not linea.strip():
            continue
        try:
            fila = json.loads(linea)
        except json.JSONDecodeError as error:
            reporte.errores.append(f"línea {numero}: JSON inválido ({error.msg})")
            continue
        errores = _revisar_fila(fila, numero)
        reporte.errores += errores
        if not errores:
            validas.append((numero, fila))
            reporte.por_intencion[fila["intencion"]] += 1
    _revisar_repetidos(validas, desarrollo, reporte)
    _revisar_distribucion(reporte)
    return reporte


def imprimir(reporte: Reporte) -> str:
    lineas = [f"Consultas válidas: {reporte.total}", ""]
    for intencion in sorted(INTENCIONES):
        tipo = "crítica" if intencion in CRITICAS else "otra"
        lineas.append(f"  {intencion:<24} {reporte.por_intencion[intencion]:>4}  ({tipo})")
    lineas += ["", f"ERRORES ({len(reporte.errores)}):", *[f"  - {e}" for e in reporte.errores]]
    lineas += ["", f"AVISOS ({len(reporte.avisos)}):", *[f"  - {a}" for a in reporte.avisos]]
    veredicto = "LISTO para entregar" if not reporte.errores else "CORREGIR los errores"
    lineas += ["", veredicto]
    return "\n".join(lineas) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("archivo", type=conjunto)
    archivo = parser.parse_args().archivo
    reporte = validar(archivo.read_text(encoding="utf-8").splitlines(), textos_de_desarrollo())
    sys.stdout.buffer.write(imprimir(reporte).encode("utf-8"))
    sys.exit(1 if reporte.errores else 0)


if __name__ == "__main__":
    main()
