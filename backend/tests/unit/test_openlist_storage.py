from __future__ import annotations

import threading
import time

import httpx

from app.adapters.storage.openlist import OpenListStorage


class FakeClient:
    def __init__(self) -> None:
        self.calls = 0
        self.lock = threading.Lock()

    def request(self, method: str, url: str, **kwargs) -> httpx.Response:
        with self.lock:
            self.calls += 1
        time.sleep(0.02)
        return httpx.Response(200, json={"code": 200, "data": {"provider": "quark"}})


def test_provider_lookup_is_cached_across_threads() -> None:
    client = FakeClient()
    storage = OpenListStorage(base_url="http://openlist", token="t", client=client)
    barrier = threading.Barrier(8)
    results: list[bool] = []
    lock = threading.Lock()

    def worker() -> None:
        barrier.wait()
        value = storage._uploads_directly("/media/poster.jpg")
        with lock:
            results.append(value)

    threads = [threading.Thread(target=worker) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert results == [True] * 8
    assert client.calls == 1
