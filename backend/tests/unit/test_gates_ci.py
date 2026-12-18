"""qa/ci y los gates de qa/: un incumplimiento SIEMPRE debe terminar con código distinto de 0."""

import importlib.util
import json
import sys
from pathlib import Path

import pytest

QA = Path(__file__).resolve().parents[3] / "qa"


def cargar(ruta: str):
    especificacion = importlib.util.spec_from_file_location(Path(ruta).stem, QA / ruta)
    modulo = importlib.util.module_from_spec(especificacion)
    sys.modules[Path(ruta).stem] = modulo
    especificacion.loader.exec_module(modulo)
    return modulo


@pytest.fixture
def control(tmp_path, monkeypatch):
    """Corre control.py sobre un comando de Python y devuelve (código, fila anotada)."""
    monkeypatch.setenv("RESULTADOS", str(tmp_path / "r.jsonl"))
    monkeypatch.setenv("FACTOR", "Seguridad")
    modulo = cargar("ci/control.py")

    def correr(*opciones: str, codigo: str = "") -> tuple[int, dict]:
        comando = ["--", sys.executable, "-c", codigo] if codigo else []
        salida = modulo.main(["--herramienta", "h", "--umbral", "u", *opciones, *comando])
        return salida, json.loads((tmp_path / "r.jsonl").read_text("utf-8").splitlines()[-1])

    return correr


def test_conserva_el_codigo_de_la_herramienta(control):
    codigo, fila = control(codigo="raise SystemExit(3)")
    assert (codigo, fila["estado"]) == (3, "falla")


@pytest.mark.parametrize(
    ("impreso", "esperado"),
    [("cobertura 99.7", (0, "cumple")), ("cobertura 79.9", (1, "falla")), ("", (1, "falla"))],
)
def test_minimo(control, impreso, esperado):
    opciones = ("--extraer", r"cobertura ([\d.]+)", "--minimo", "80")
    codigo, fila = control(*opciones, codigo=f"print({impreso!r})")
    assert (codigo, fila["estado"]) == esperado


def test_paso_omitido_no_cuenta_como_cumplido(control):
    codigo, fila = control("--estado", "skipped")
    assert (codigo, fila["estado"], fila["resultado"]) == (0, "omitido", "omitido")


@pytest.fixture
def reporte_zap(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "reportes" / "zap").mkdir(parents=True)
    return tmp_path / "reportes" / "zap" / "api.json"


@pytest.mark.parametrize(("riesgo", "esperado"), [("3", 1), ("2", 0)])
def test_zap_solo_bloquea_con_alertas_altas(reporte_zap, riesgo, esperado):
    alerta = {"alertRef": "1", "riskcode": riesgo, "riskdesc": "x", "name": "n", "count": "1"}
    reporte_zap.write_text(json.dumps({"site": [{"alerts": [alerta]}]}), "utf-8")
    assert cargar("ci/gate_zap.py").main() == esperado


@pytest.mark.parametrize("contenido", ['{"site": []}', None])
def test_zap_sin_analisis_falla(reporte_zap, contenido):
    if contenido:
        reporte_zap.write_text(contenido, "utf-8")
    with pytest.raises(SystemExit):
        cargar("ci/gate_zap.py").main()


@pytest.mark.parametrize(("job", "esperado"), [("success", 0), ("failure", 1), ("skipped", 1)])
def test_resumen_exige_todos_los_jobs(tmp_path, control, job, esperado):
    control("--estado", "success")
    assert cargar("ci/resumen.py").main([str(tmp_path), f"Seguridad={job}"]) == esperado


def test_derivar_todo_no_pasa_el_gate_de_intenciones():
    gate = cargar("evaluar_intenciones.py").incumplimientos
    assert gate({"acierto": 97.0, "correctas": 472}, 95.7, 472) == []
    assert gate({"acierto": 100.0, "correctas": 0}, 95.7, 472)
    assert gate({"acierto": 95.0, "correctas": 480}, 95.7, 472)


def test_defectos_agrupa_por_factor_los_jobs_que_fallaron():
    def job(nombre: str, conclusion: str) -> dict:
        pasos = [{"name": "bandit", "conclusion": conclusion}]
        return {"name": nombre, "conclusion": conclusion, "html_url": "https://j", "steps": pasos}

    modulo = cargar("ci/registrar_defectos.py")
    grupos = modulo.agrupar(
        [
            job("Calidad / Seguridad", "failure"),
            job("Calidad / Seguridad (TLS y OWASP ZAP)", "failure"),
            job("Calidad / Mantenibilidad", "success"),
            job("Calidad / Puerta de calidad", "failure"),
            job("APK de Android", "skipped"),
        ]
    )
    assert {e: len(j) for e, j in grupos.items()} == {"factor:seguridad": 2}
    ejecucion = {"head_branch": "main", "head_sha": "a" * 40, "html_url": "https://ejecucion"}
    texto = modulo.cuerpo(grupos["factor:seguridad"], ejecucion)
    assert "https://ejecucion" in texto and "bandit" in texto
