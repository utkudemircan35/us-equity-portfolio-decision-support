"""Safe execution of operations that write to the database."""

from collections.abc import Callable
from threading import Lock
from typing import Any

import streamlit as st

import transaction_service

# One local database, so only one write may run at a time (double clicks included).
_WRITE_LOCK = Lock()


class OperationBusy(RuntimeError):
    """Another write is still running."""


class ShieldedCallback:
    """
    Keep Streamlit interruptions out of the backend.

    A click during a run makes Streamlit raise a BaseException from the next st.*
    call. Raised inside the progress callback, it would leave the backend halfway
    and skip its `except Exception` rollback. It is held here and raised again once
    the backend has finished.
    """

    def __init__(self, callback: Callable[[Any], None]) -> None:
        self._callback = callback
        self.interruption: BaseException | None = None

    def __call__(self, event: Any) -> None:
        if self.interruption is not None:
            return
        try:
            self._callback(event)
        except Exception:
            pass  # A display problem must not abort a database write.
        except BaseException as interruption:
            self.interruption = interruption


def run_write(
    operation: Callable[[Callable[[Any], None]], Any],
    callback: Callable[[Any], None],
    on_success: Callable[[Any], None] | None = None,
    clear_caches: Callable[[], None] = st.cache_data.clear,
) -> Any:
    """Run one write. Caches are cleared only after it succeeds."""

    if not _WRITE_LOCK.acquire(blocking=False):
        raise OperationBusy("Another update is still running.")

    shield = ShieldedCallback(callback)
    try:
        result = operation(shield)
        clear_caches()
        if on_success is not None:
            on_success(result)
    finally:
        _WRITE_LOCK.release()

    if shield.interruption is not None:
        raise shield.interruption
    return result


def import_with_rollback(run_import: Callable[[], Any], has_database: bool) -> Any:
    """
    Run a replacement import and restore the old database if it fails.

    run_portfolio_pipeline replaces the source tables in stage 2 and has no
    rollback of its own, so a failed price download would lose the old portfolio.
    """

    snapshot = transaction_service.create_database_snapshot() if has_database else None
    try:
        return run_import()
    except BaseException:
        if snapshot is not None:
            transaction_service.restore_database_snapshot(snapshot)
        raise
    finally:
        if snapshot is not None:
            snapshot.unlink(missing_ok=True)
