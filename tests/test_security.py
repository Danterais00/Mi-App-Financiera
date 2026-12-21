from pathlib import Path
import ast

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
    gi = (ROOT / ".gitignore").read_text(encoding="utf-8")
    assert ".streamlit/secrets.toml" in gi
    assert ".env" in gi
