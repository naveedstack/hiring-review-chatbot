"""Write the synthetic trap resumes to backend/tests/fixtures/pdfs/ (for the screen recording and
for a real-AI run).  Usage, from backend/:  ../.venv/bin/python -m scripts.make_trap_fixtures"""

from pathlib import Path

from tests.fixtures import traps

OUT = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "pdfs"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, build in traps.ALL.items():
        (OUT / name).write_bytes(build())
        print("wrote", OUT / name)


if __name__ == "__main__":
    main()
