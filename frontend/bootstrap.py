"""Single place that makes the backend importable and reports database state."""

from pathlib import Path
import os
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = PROJECT_ROOT / "backend"

for path in (PROJECT_ROOT, BACKEND_DIR):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import database  # noqa: E402


def is_demo() -> bool:
    """Demo mode: `streamlit run frontend/app.py -- --demo` or PORTFOLIO_DEMO=1."""

    return "--demo" in sys.argv[1:] or os.environ.get("PORTFOLIO_DEMO") == "1"


def database_signature() -> tuple[str, int, int]:
    """Identify the current database file so cached reads expire when it changes."""

    path = Path(database.DATABASE_PATH)

    if not path.exists():
        return (str(path), 0, 0)

    stat = path.stat()
    return (str(path), stat.st_mtime_ns, stat.st_size)


def database_state() -> tuple[str, str | None]:
    """
    Return (state, technical detail).

    missing: no file, empty: no calculated data, invalid: unreadable, ready: usable.
    The file check comes first because opening a connection would create the file.
    """

    if not Path(database.DATABASE_PATH).exists():
        return "missing", None

    import dashboard_service

    try:
        history = dashboard_service.get_portfolio_history()
    except Exception as error:
        return "invalid", str(error)

    return ("empty", None) if history.empty else ("ready", None)
