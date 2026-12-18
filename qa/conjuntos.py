"""Ubica los conjuntos de consultas (.jsonl) para los scripts de RNF-05."""

from pathlib import Path

CARPETA = Path(__file__).resolve().parent / "dataset"


def conjunto(argumento: str) -> Path:
    """El archivo de qa/dataset/ con ese nombre. Los scripts no leen nada fuera de esa carpeta."""
    nombre = Path(argumento).name
    disponibles = sorted(CARPETA.glob("*.jsonl"))
    for archivo in disponibles:
        if archivo.name == nombre:
            return archivo
    nombres = ", ".join(a.name for a in disponibles)
    raise SystemExit(f"{nombre} no está en qa/dataset/. Disponibles: {nombres}")
