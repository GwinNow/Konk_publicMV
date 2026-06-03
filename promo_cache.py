from __future__ import annotations

import json
import os
import threading
import time
from typing import Any, Dict, Optional

from backend.services.analytics.promo_service import get_current_promo


PROMO_CACHE_PATH = (
    "/var/data/promo_cache"
    if os.getenv("RENDER")
    else "promo_cache"
)


_promo_ram: Dict[str, Dict[str, Any]] = {}
_promo_locks: Dict[str, threading.RLock] = {}
_promo_loading: Dict[str, threading.Event] = {}
_promo_last_access: Dict[str, float] = {}


if not os.path.exists(PROMO_CACHE_PATH):
    os.makedirs(PROMO_CACHE_PATH)


def _get_lock(store: str) -> threading.RLock:
    lock = _promo_locks.get(store)
    if lock is None:
        lock = threading.RLock()
        _promo_locks[store] = lock
    return lock


def _file_path(store: str) -> str:
    return os.path.join(PROMO_CACHE_PATH, f"{store}.json")


def _evict_idle_promos():

    now = time.time()

    removable = []

    for store, last_used in list(_promo_last_access.items()):

        if (now - last_used) > 1800:

            removable.append(store)

    for store in removable:

        _promo_ram.pop(store, None)
        _promo_last_access.pop(store, None)


def _load_disk(store: str):
    path = _file_path(store)

    if not os.path.exists(path):
        return None

    try:
        with open(path, "r") as f:
            return json.load(f)
    except Exception:
        return None


def _persist(store: str, data):
    path = _file_path(store)
    tmp = path + ".tmp"

    with open(tmp, "w") as f:
        json.dump(data, f, separators=(",", ":"))
        f.flush()
        os.fsync(f.fileno())

    os.replace(tmp, path)


def get_promo(store: str) -> Optional[Dict[str, Any]]:
    lock = _get_lock(store)

    with lock:

        _promo_last_access[store] = time.time()

        _evict_idle_promos()


        cached = _promo_ram.get(store)
        if cached is not None:
            return cached

        disk = _load_disk(store)
        if disk is not None:
            _promo_ram[store] = disk
            return disk
        existing = _promo_loading.get(store)
        if existing:
            wait_event = existing
            should_load = False
        else:
            wait_event = threading.Event()
            _promo_loading[store] = wait_event
            should_load = True

    if not should_load:
        wait_event.wait(timeout=10)

        with lock:
            return _promo_ram.get(store)

    data = None

    try:
        data = get_current_promo(store)
    except Exception:
        data = None

    finally:
        with lock:
            if data is not None:
                _promo_ram[store] = data

                try:
                    _persist(store, data)
                except Exception:
                    pass

            event = _promo_loading.pop(store, None)
            if event:
                event.set()

    return data


def invalidate_promo(store: str):
    lock = _get_lock(store)

    with lock:
        _promo_ram.pop(store, None)

        path = _file_path(store)

        try:
            if os.path.exists(path):
                os.remove(path)
        except Exception:
            pass
