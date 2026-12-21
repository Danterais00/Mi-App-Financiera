import subprocess
import sys
from pathlib import Path


def main():
    root = Path(__file__).resolve().parent
    cmd = [sys.executable, "-m", "pytest", "-v", "--tb=short"]
    proc = subprocess.run(cmd, cwd=root, capture_output=True, text=True)
    report_path = root / "qa_report.txt"
    contenido = (
        f"EXIT_CODE={proc.returncode}\n"
        f"--- STDOUT ---\n{proc.stdout}\n"
        f"--- STDERR ---\n{proc.stderr}\n"
    )
    report_path.write_text(contenido, encoding="utf-8")
    print(contenido)
    return proc.returncode


if __name__ == "__main__":
    raise SystemExit(main())
