from __future__ import annotations

import json
import os
import threading
import logging
import re
import time
from typing import Any, Dict, List

from backend.services.worker.spell_corrector import (
    build_dictionary,
    build_dictionary_index,
)

CATALOG_CACHE_PATH = (
    "/var/data/catalog_cache"
    if os.getenv("RENDER")
    else "catalog_cache"
)


_catalog_ram: Dict[str, List[Dict[str, Any]]] = {}
_catalog_locks: Dict[str, threading.RLock] = {}
_catalog_loading: Dict[str, threading.Event] = {}
_catalog_last_access: Dict[str, float] = {}


if not os.path.exists(CATALOG_CACHE_PATH):
    os.makedirs(CATALOG_CACHE_PATH)


def _get_lock(store: str) -> threading.RLock:
    lock = _catalog_locks.get(store)
    if lock is None:
        lock = threading.RLock()
        _catalog_locks[store] = lock
    return lock


def _file_path(store: str) -> str:
    return os.path.join(CATALOG_CACHE_PATH, f"{store}.json")

def _evict_idle_catalogs():

    now = time.time()

    removable = []

    for store, last_used in list(_catalog_last_access.items()):

        if (now - last_used) > 1800:

            removable.append(store)

    for store in removable:

        _catalog_ram.pop(store, None)
        _catalog_last_access.pop(store, None)
        _catalog_locks.pop(store, None)
        _catalog_loading.pop(store, None)

        logging.warning(
            "CATALOG_EVICTED=%s",
            store,
        )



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


def _build_token_index(items):

    token_index = {}

    for idx, item in enumerate(items):

        search_text = " ".join([
            item.get("item_name") or "",
            item.get("brand") or "",
            item.get("size") or "",
            item.get("weight") or "",
        ])

        tokens = set(
            re.findall(
                r"[a-z0-9]+",
                search_text.lower()
            )
        )

        for token in tokens:

            bucket = token_index.get(token)

            if bucket is None:

                token_index[token] = [idx]

            else:

                bucket.append(idx)

    return token_index


def _build_fuzzy_tokens(items):

    fuzzy_index = {}

    for item in items:

        if isinstance(item, dict):

            search_text = " ".join([
                item.get("item_name") or "",
                item.get("brand") or "",
                item.get("size") or "",
                item.get("weight") or "",
            ])

        else:

            search_text = " ".join([
                item.item_name or "",
                item.brand or "",
                item.size or "",
                item.weight or "",
            ])

        tokens = re.findall(
            r"[a-z0-9]+",
            search_text.lower()
        )

        for token in tokens:

            if len(token) < 4:
                continue

            first = token[0]

            bucket = fuzzy_index.get(first)

            if bucket is None:

                fuzzy_index[first] = {token}

            else:

                bucket.add(token)

    return {
        k: list(v)
        for k, v in fuzzy_index.items()
    }



def get_catalog(store: str) -> List[Dict[str, Any]]:
    lock = _get_lock(store)

    with lock:


        _catalog_last_access[store] = time.time()

        _evict_idle_catalogs()

        cached = _catalog_ram.get(store)

        if cached is not None:
            return cached["items"]

        disk = _load_disk(store)



        if disk is not None:

            for item in disk:

                item["_name_tokens"] = list(
                    re.findall(
                        r"[a-z0-9]+",
                        (item.get("item_name") or "").lower()
                    )
                )

                item["_brand_tokens"] = list(
                    re.findall(
                        r"[a-z0-9]+",
                        (item.get("brand") or "").lower()
                    )
                )

                meta_size = (
                    item.get("size")
                    or item.get("weight")
                    or item.get("volume")
                    or ""
                ).lower().replace(" ", "")

                item["_meta_size"] = meta_size

                item["_meta_numbers"] = list(
                    re.findall(
                        r"\d+",
                        meta_size,
                    )
                )

            token_index = _build_token_index(disk)


            dictionary = build_dictionary(disk)

            dictionary_index = build_dictionary_index(
                dictionary
            )

            fuzzy_tokens = _build_fuzzy_tokens(
                disk
            )

            _catalog_ram[store] = {
                "items": disk,
                "token_index": token_index,
                "dictionary": dictionary,
                "dictionary_index": dictionary_index,
                "fuzzy_tokens": fuzzy_tokens,
            }

            return disk


        existing = _catalog_loading.get(store)
        if existing:
            wait_event = existing
            should_load = False
        else:
            wait_event = threading.Event()
            _catalog_loading[store] = wait_event
            should_load = True

    if not should_load:
        wait_event.wait(timeout=10)

        with lock:

            cached = _catalog_ram.get(store)

            if cached:
                return cached["items"]

            return []


    data = []
    load_successful = False

    try:
        from backend.services.analytics.catalog_service import (
            _load_catalog,
        )

        data = _load_catalog(store)

        load_successful = True
    except Exception:
        data = []

    finally:
        with lock:

            if load_successful:

                for item in data:

                    item["_name_tokens"] = list(
                        re.findall(
                            r"[a-z0-9]+",
                            (item.get("item_name") or "").lower()
                        )
                    )

                    item["_brand_tokens"] = list(
                        re.findall(
                            r"[a-z0-9]+",
                            (item.get("brand") or "").lower()
                        )
                    )

                    meta_size = (
                        item.get("size")
                        or item.get("weight")
                        or item.get("volume")
                        or ""
                    ).lower().replace(" ", "")

                    item["_meta_size"] = meta_size

                    item["_meta_numbers"] = list(
                        re.findall(
                            r"\d+",
                            meta_size,
                        )
                    )

                token_index = _build_token_index(data)


                dictionary = build_dictionary(data)

                dictionary_index = build_dictionary_index(
                    dictionary
                )

                fuzzy_tokens = _build_fuzzy_tokens(
                    data
                )

                _catalog_ram[store] = {
                    "items": data,
                    "token_index": token_index,
                    "dictionary": dictionary,
                    "dictionary_index": dictionary_index,
                    "fuzzy_tokens": fuzzy_tokens,
                }


                try:
                    _persist(store, data)
                except Exception:
                    pass

            event = _catalog_loading.pop(store, None)
            if event:
                event.set()

    return data


def invalidate_catalog(store: str):
    lock = _get_lock(store)

    with lock:
        _catalog_ram.pop(store, None)

        path = _file_path(store)

        try:
            if os.path.exists(path):
                os.remove(path)
        except Exception:
            pass
