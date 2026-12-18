"""Ejecuta un control de calidad del pipeline y anota su resultado para la tabla final.

Corre el comando, muestra su salida, agrega una fila en $RESULTADOS y termina con el MISMO código
de salida: si la herramienta falla, el job falla. Nunca convierte un fallo en éxito. El factor
ISO/IEC 25010 sale de $FACTOR.

    python qa/ci/control.py --herramienta bandit --umbral "0 altos" -- bandit -r app

--extraer toma el dato medido de la salida (última coincidencia) y --minimo exige que su primer
grupo sea al menos ese número. Para un paso que es una acción (SonarCloud) se usa --estado.
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ANSI = re.compile(r"\x1b\[[0-9;]*m")
ESTADOS = {"success": "cumple", "failure": "falla", "skipped": "omitido", "cancelled": "falla"}


def anotar(args: argparse.Namespace, estado: str, resultado: str) -> None:
    fila = {
        "factor": args.factor,
        "herramienta": args.herramienta,
        "umbral": args.umbral,
        "resultado": resultado,
        "estado": estado,
    }
    destino = Path(os.environ["RESULTADOS"])
    destino.parent.mkdir(parents=True, exist_ok=True)
    with destino.open("a", encoding="utf-8") as archivo:
        archivo.write(json.dumps(fila, ensure_ascii=False) + "\n")


def ejecutar(comando: list[str]) -> tuple[int, str]:
    """Muestra la salida en vivo y la devuelve sin colores."""
    programa = shutil.which(comando[0]) or comando[0]
    lineas = []
    with (
        subprocess.Popen(  # noqa: S603 - el comando lo fija el workflow
            [programa, *comando[1:]],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
        ) as proceso
    ):
        for linea in proceso.stdout or []:
            sys.stdout.write(linea)
            sys.stdout.flush()
            lineas.append(ANSI.sub("", linea))
    return proceso.returncode, "".join(lineas)


def medir(args: argparse.Namespace, codigo: int, salida: str) -> tuple[int, str]:
    """Código final y texto del resultado."""
    generico = args.ok if codigo == 0 else f"falló (código {codigo})"
    if not args.extraer:
        return codigo, generico
    hallados = list(re.finditer(args.extraer, salida))
    if not hallados:
        # Sin el dato no se puede comprobar el mínimo: se considera incumplido.
        return (codigo or 1, "no se encontró el dato") if args.minimo else (codigo, generico)
    grupos = hallados[-1].groups() or (hallados[-1].group(),)
    if args.minimo and float(grupos[0]) < args.minimo:
        codigo = codigo or 1
    return codigo, args.formato.format(*grupos)


def leer_argumentos(argv: list[str]) -> tuple[argparse.Namespace, list[str]]:
    corte = argv.index("--") if "--" in argv else len(argv)
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--factor", default=os.environ.get("FACTOR"))
    parser.add_argument("--herramienta", required=True)
    parser.add_argument("--umbral", required=True)
    parser.add_argument("--ok", default="sin hallazgos", help="texto si pasa y no hay dato")
    parser.add_argument("--extraer", help="expresión regular con el dato medido")
    parser.add_argument("--formato", default="{0}", help="texto con los grupos de --extraer")
    parser.add_argument("--minimo", type=float, help="mínimo del primer grupo de --extraer")
    parser.add_argument("--estado", choices=ESTADOS, help="resultado de un paso ya ejecutado")
    return parser.parse_args(argv[:corte]), argv[corte + 1 :]


def main(argv: list[str]) -> int:
    args, comando = leer_argumentos(argv)
    if args.estado:
        anotar(
            args,
            ESTADOS[args.estado],
            args.ok if args.estado == "success" else ESTADOS[args.estado],
        )
        return 0
    if not comando:
        raise SystemExit("Falta el comando después de --")
    codigo, resultado = medir(args, *ejecutar(comando))
    anotar(args, "cumple" if codigo == 0 else "falla", resultado)
    return codigo


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
