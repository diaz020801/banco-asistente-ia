"""qa/validar_dataset.py: revisa el formato del set de prueba de RNF-05 sin evaluarlo."""

import importlib.util
import json
from pathlib import Path

RUTA = Path(__file__).resolve().parents[3] / "qa" / "validar_dataset.py"
_spec = importlib.util.spec_from_file_location("validar_dataset", RUTA)
validar_dataset = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(validar_dataset)


def fila(id_, texto, intencion="consultar_saldo") -> str:
    return json.dumps({"id": id_, "texto": texto, "intencion": intencion}, ensure_ascii=False)


def test_un_set_correcto_no_tiene_errores():
    lineas = [fila("P001", "saldo?"), "", fila("P002", "transfiere 50 al [CCI_1]", "transferir")]
    reporte = validar_dataset.validar(lineas, desarrollo=set())
    assert reporte.errores == []
    assert reporte.total == 2
    assert any("se esperaban 700" in a for a in reporte.avisos)


def test_detecta_errores_de_formato():
    lineas = [
        "{no es json",
        "[1, 2]",
        json.dumps({"id": "P1", "texto": "hola"}),
        fila("P2", "   "),
        fila("P3", "hola", "pedir_pizza"),
        fila("P4", "manda 10 al [cci 1]", "transferir"),
    ]
    reporte = validar_dataset.validar(lineas, desarrollo=set())
    por_linea = {
        n: [e for e in reporte.errores if e.startswith(f"línea {n}:")] for n in range(1, 7)
    }
    assert "JSON inválido" in por_linea[1][0] and "objeto" in por_linea[2][0]
    # Sin "intencion": campos incompletos e intención desconocida.
    assert "campos" in por_linea[3][0] and "desconocida" in por_linea[3][1]
    assert "texto vacío" in por_linea[4][0] and "desconocida" in por_linea[5][0]
    assert "marcador" in por_linea[6][0]
    assert reporte.total == 0 and "CORREGIR" in validar_dataset.imprimir(reporte)


def test_repetidos_y_copias_del_set_de_desarrollo():
    desarrollo = {validar_dataset.normalizar("¿Cuánto tengo en mi cuenta?")}
    lineas = [
        fila("P1", "mi saldo porfa"),
        fila("P1", "MI  SALDO porfá"),  # id repetido y misma consulta sin tildes ni mayúsculas
        fila("P3", "cuanto tengo en mi cuenta?"),
    ]
    errores = validar_dataset.validar(lineas, desarrollo).errores
    assert any("id 'P1' repetido" in e for e in errores)
    assert any("consulta repetida" in e for e in errores)
    assert any("DESARROLLO" in e for e in errores)


def test_avisa_si_la_distribucion_se_aleja_de_la_sugerida():
    lineas = [fila(f"P{i}", f"hola {i}", "saludo") for i in range(700)]
    reporte = validar_dataset.validar(lineas, desarrollo=set())
    assert reporte.errores == []
    assert any("críticas = 0%" in a for a in reporte.avisos)
    assert any("consultar_saldo: solo 0" in a for a in reporte.avisos)
    assert "LISTO" in validar_dataset.imprimir(reporte)


def test_el_set_de_desarrollo_real_se_puede_leer():
    assert len(validar_dataset.textos_de_desarrollo()) > 250
