from pathlib import Path
import ast
import pytest

from data.security_helpers import (
    escapar_texto_ui,
    validar_url_segura,
    validar_tamano_archivo,
)

ROOT = Path(__file__).resolve().parent.parent


def test_sin_eval_exec_ni_pickle_en_codigo():
    forbidden = {"eval", "exec", "compile"}
    for py in ROOT.rglob("*.py"):
        if "tests" in py.parts:
            continue
        tree = ast.parse(py.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                assert node.func.id not in forbidden, f"{py}: uso de {node.func.id}"


def test_gitignore_excluye_secrets():
    gi_path = ROOT / ".gitignore"
    if not gi_path.exists():
        pytest.skip(".gitignore no presente en este paquete parcial")
    gi = gi_path.read_text(encoding="utf-8")
    assert ".streamlit/secrets.toml" in gi
    assert ".env" in gi


def test_escapar_texto_ui():
    out = escapar_texto_ui('<script>alert("x")</script>')
    assert "<script>" not in out
    assert "&lt;script&gt;" in out


def test_validar_url_segura():
    assert validar_url_segura("https://example.com/reporte") == "https://example.com/reporte"
    assert validar_url_segura("http://example.com") == "http://example.com"
    assert validar_url_segura("javascript:alert(1)") is None
    assert validar_url_segura("file:///etc/passwd") is None
    assert validar_url_segura("") is None


def test_validar_tamano_archivo():
    assert validar_tamano_archivo(1024) is True
    assert validar_tamano_archivo(0) is True
    assert validar_tamano_archivo(-1) is False
    assert validar_tamano_archivo(10 * 1024 * 1024) is False
