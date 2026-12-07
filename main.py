"""Root entrypoint supporting both `streamlit run main.py` and CLI subcommands."""

from __future__ import annotations

import argparse
import runpy
import subprocess
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent


def _running_in_streamlit() -> bool:
    try:
        from streamlit.runtime.scriptrunner_utils.script_run_context import (
            get_script_run_ctx,
        )

        return get_script_run_ctx() is not None
    except Exception:
        return False


def main() -> None:
    parser = argparse.ArgumentParser(
        description="business-intelligence-ai prediction platform CLI"
    )
    parser.add_argument(
        "command",
        nargs="?",
        choices=["init-db", "generate-sample", "api", "ui"],
        help="Action to perform.",
    )
    args = parser.parse_args()

    if args.command == "init-db":
        from database.connection import init_database

        init_database()
        print("Database initialized.")
    elif args.command == "generate-sample":
        from data.sample.generate_sample_data import generate_datasets

        p, s, i = generate_datasets()
        print(f"Sample CSVs generated: {len(p)} products, {len(s)} sales, {len(i)} inventory.")
    elif args.command == "api":
        subprocess.run(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "backend.main:app",
                "--host",
                "127.0.0.1",
                "--port",
                "8000",
                "--reload",
            ],
            check=True,
        )
    elif args.command == "ui":
        subprocess.run(
            [
                sys.executable,
                "-m",
                "streamlit",
                "run",
                str(ROOT_DIR / "app" / "main.py"),
                "--server.port",
                "8501",
            ],
            check=True,
        )
    else:
        parser.print_help()


if _running_in_streamlit():
    runpy.run_path(str(ROOT_DIR / "app" / "main.py"), run_name="__main__")
elif __name__ == "__main__":
    main()
