from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


class EdgePowerClientError(RuntimeError):
    """Raised when an EdgePower coordinator request fails."""


@dataclass(frozen=True)
class EdgePowerClient:
    base_url: str
    timeout: float = 10.0

    def __post_init__(self) -> None:
        normalized = self.base_url.rstrip("/")
        if not normalized:
            raise ValueError("base_url is required")
        object.__setattr__(self, "base_url", normalized)

    def health(self) -> dict[str, Any]:
        return self._request_json("GET", "/health")

    def register_node(self, node_id: str, public_key: str, capacity: dict[str, Any]) -> dict[str, Any]:
        return self._request_json(
            "POST",
            "/nodes",
            {"node_id": node_id, "public_key": public_key, "capacity": capacity},
        )

    def create_job(self, kind: str, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request_json("POST", "/jobs", {"kind": kind, "payload": payload})

    def get_job(self, job_id: str) -> dict[str, Any]:
        return self._request_json("GET", f"/jobs/{job_id}")

    def events(self, limit: int | None = None) -> dict[str, Any]:
        query = ""
        if limit is not None:
            query = "?" + urlencode({"limit": str(limit)})
        return self._request_json("GET", f"/events{query}")

    def _request_json(
        self,
        method: str,
        path: str,
        payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        url = f"{self.base_url}{path}"
        data = None
        headers = {"Accept": "application/json", "User-Agent": "edgepower-cli/0.1.0"}
        if payload is not None:
            data = json.dumps(payload, sort_keys=True).encode("utf-8")
            headers["Content-Type"] = "application/json"

        request = Request(url, data=data, headers=headers, method=method)
        try:
            with urlopen(request, timeout=self.timeout) as response:
                body = response.read().decode("utf-8")
                if not body:
                    return {}
                parsed = json.loads(body)
                if not isinstance(parsed, dict):
                    raise EdgePowerClientError("server returned a non-object JSON response")
                return parsed
        except HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            raise EdgePowerClientError(f"HTTP {exc.code}: {body}") from exc
        except URLError as exc:
            raise EdgePowerClientError(f"request failed: {exc.reason}") from exc
        except json.JSONDecodeError as exc:
            raise EdgePowerClientError("server returned invalid JSON") from exc
