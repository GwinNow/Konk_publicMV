# ============================================================
# OBSERVABILITY (WORKER)
# Global console error hook
# ============================================================

from datetime import datetime
import traceback
import sys


def _global_exception_hook(exc_type, exc, tb):
    try:
        ts = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
        print(f"[{ts}] UNCAUGHT ERROR: {exc_type.__name__}: {exc}")
        traceback.print_tb(tb)
    except Exception:
        pass


def install_observability() -> None:
    try:
        sys.excepthook = _global_exception_hook
    except Exception:
        pass

# ------------------------------------------------------------
# MANUAL SIGNAL LOGS
# ------------------------------------------------------------

def log_warn(message: str) -> None:
    try:
        ts = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
        print(f"[{ts}] WARNING: {message}")
    except Exception:
        pass


def log_info(message: str) -> None:
    try:
        ts = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
        print(f"[{ts}] INFO: {message}")
    except Exception:
        pass


def log_logic(message: str) -> None:
    """
    For silent logic bugs / unexpected states
    """
    try:
        ts = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
        print(f"[{ts}] LOGIC: {message}")
    except Exception:
        pass


def log_handled(where: str, err: Exception) -> None:
    """
    For exceptions you catch but still want to see
    """
    try:
        ts = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
        print(f"[{ts}] HANDLED in {where}: {type(err).__name__}: {err}")
    except Exception:
        pass
