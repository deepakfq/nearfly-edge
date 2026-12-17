"""NearFly Edge for Python. Needs only Python 3.9 and NearFly Edge running on the same computer."""
from __future__ import annotations

import datetime as _dt
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Iterable, Iterator, Optional

__all__ = ["NearFlyEdge", "NearFlyError"]
__version__ = "0.2.0"


class NearFlyError(Exception):
    def __init__(self, message: str, status: Optional[int] = None):
        super().__init__(message)
        self.status = status


def _ms(at: Any) -> Optional[int]:
    return int(at.timestamp() * 1000) if isinstance(at, _dt.datetime) else at


class NearFlyEdge:
    """Finds the NearFly Edge of this computer. Give ``url`` and ``token`` yourself to skip that."""

    def __init__(self, directory: Optional[str] = None, url: Optional[str] = None, token: Optional[str] = None, key: Optional[str] = None):
        d = Path(directory or os.environ.get("NEARFLY_EDGE_DIR") or Path.home() / ".nearfly-edge")
        try:
            self._token = token or (d / "token").read_text().strip()
            self._url = (url or f"http://127.0.0.1:{(d / 'port').read_text().strip()}").rstrip("/")
        except OSError:
            raise NearFlyError("NearFly Edge has not run on this computer yet. Start it: nearfly-edge run") from None
        # A proxy set for the web must never see this: it stays on the computer.
        self._open = urllib.request.build_opener(urllib.request.ProxyHandler({})).open
        if key:
            self.use_key(key)

    def _request(self, method: str, path: str, body: Any = None, timeout: float = 30):
        data = None if body is None else json.dumps(body).encode()
        headers = {"Authorization": f"Bearer {self._token}", "Content-Type": "application/json"}
        try:
            return self._open(urllib.request.Request(self._url + path, data=data, method=method, headers=headers), timeout=timeout)
        except urllib.error.HTTPError as e:
            try:
                why = json.loads(e.read()).get("error")
            except Exception:
                why = None
            raise NearFlyError(why or f"NearFly Edge answered {e.code}", e.code) from None
        except (urllib.error.URLError, ConnectionError):
            raise NearFlyError("NearFly Edge is not running. Start it: nearfly-edge run") from None

    def _call(self, method: str, path: str, body: Any = None, timeout: float = 30) -> Any:
        with self._request(method, path, body, timeout) as r:
            return json.loads(r.read())

    def status(self) -> dict:
        return self._call("GET", "/v1/status")

    def send(self, stream: str, value: Any, at: Any = None, id: Optional[str] = None) -> str:
        """Send one reading. It is on disk when this returns, and goes to every paired device now or when it is back."""
        return self._call("POST", "/v1/readings", {"stream": stream, "value": value, "at": _ms(at), "id": id})["ids"][0]

    def send_many(self, readings: Iterable[dict]) -> list:
        return self._call("POST", "/v1/readings", [{**r, "at": _ms(r.get("at"))} for r in readings])["ids"]

    def readings(self, stream: Optional[str] = None, after: int = 0, limit: int = 100) -> list:
        q = {"after": after, "limit": limit, **({"stream": stream} if stream else {})}
        return self._call("GET", "/v1/readings?" + urllib.parse.urlencode(q))["readings"]

    def events(self, stream: Optional[str] = None, after: Optional[int] = None) -> Iterator[tuple]:
        """Everything that happens: (event, data). Goes on by itself after a break."""
        last, pause = after, 0.5
        while True:
            try:
                q = {**({} if last is None else {"after": last}), **({"stream": stream} if stream else {})}
                with self._request("GET", "/v1/events?" + urllib.parse.urlencode(q), timeout=60) as r:
                    pause, event, data = 0.5, "message", ""
                    for raw in r:
                        line = raw.decode().rstrip("\r\n")
                        if line.startswith("event:"):
                            event = line[6:].strip()
                        elif line.startswith("data:"):
                            data += line[5:].lstrip()
                        elif not line:
                            if event == "missed":
                                break
                            if data:
                                d = json.loads(data)
                                if event == "start":  # where this began: a break before the first reading leaves no gap
                                    last = d["seq"] if last is None else last
                                else:
                                    if event == "reading":
                                        last = max(last or 0, d["seq"])
                                    yield event, d
                            event, data = "message", ""
            except NearFlyError as e:
                if e.status in (401, 403):
                    raise
            except OSError:
                pass
            time.sleep(pause)
            pause = min(pause * 2, 10)

    def watch(self, stream: Optional[str] = None, after: Optional[int] = None) -> Iterator[dict]:
        """Readings as they come, from now on. ``after``: start behind the last ``seq`` you have handled (0 = from the beginning)."""
        for event, data in self.events(stream, after):
            if event == "reading":
                yield data

    def devices(self) -> list:
        return self._call("GET", "/v1/devices")["devices"]

    def forget(self, device: str) -> None:
        self._call("DELETE", "/v1/devices/" + urllib.parse.quote(device, safe=""))

    def open_pairing(self, seconds: int = 120) -> None:
        self._call("POST", "/v1/pairing/open", {"seconds": seconds})

    def pair(self, device: str) -> str:
        return self._call("POST", "/v1/pairing", {"device": device})["id"]

    def pairings(self) -> list:
        """Show the digits on both devices and ask a person whether they are the same."""
        return self._call("GET", "/v1/pairing")["pairings"]

    def answer_pairing(self, pairing: str, same: bool) -> None:
        self._call("POST", "/v1/pairing/" + urllib.parse.quote(pairing, safe=""), {"same": same})

    def use_key(self, key: str, url: Optional[str] = None) -> dict:
        """Use a NearFly key, so paired computers on other networks are reached too. Edge keeps it; give it once."""
        return self._call("POST", "/v1/cloud", {"key": key, "url": url}, timeout=60)

    def drop_key(self) -> None:
        self._call("DELETE", "/v1/cloud")

    def cloud(self) -> dict:
        """on, connected, send, read and ``code``: what the other computer types to pair with this one."""
        return self._call("GET", "/v1/cloud")

    def pair_code(self, code: str) -> dict:
        """Pair with a computer anywhere by its code. Do the same on the other one with this one's code."""
        return self._call("POST", "/v1/pairing/code", {"code": code}, timeout=60)
