import logging
from typing import Dict, Optional

import requests


class GpmClientError(Exception):
    """Raised when communication with the GPM local API fails."""


class GpmClient:
    """
    Minimal client for interacting with the GPM (GoLogin Profile Manager) local API.

    The client is intentionally flexible to accommodate the slightly different
    routes exposed by various GPM builds. Endpoints and HTTP methods can be
    overridden through the configuration file.
    """

    def __init__(
        self,
        base_url: str,
        start_path: str,
        start_method: str,
        stop_path: Optional[str],
        stop_method: str,
        api_token: Optional[str] = None,
        timeout: int = 60,
    ):
        self.base_url = base_url.rstrip("/")
        self.start_path = start_path
        self.start_method = start_method.upper()
        self.stop_path = stop_path
        self.stop_method = stop_method.upper()
        self.timeout = timeout
        self.session = requests.Session()
        if api_token:
            self.session.headers.update({"Authorization": f"Bearer {api_token}"})

    def start_profile(
        self, profile_id: str, extra_payload: Optional[Dict[str, str]] = None
    ) -> str:
        payload = {"profile_id": profile_id}
        if extra_payload:
            payload.update(extra_payload)

        response_data = self._perform_request(
            self.start_path, self.start_method, payload
        )
        ws_endpoint = self._extract_ws_endpoint(response_data)
        if not ws_endpoint:
            raise GpmClientError(
                "GPM start-profile response did not include a websocket endpoint"
            )
        logging.info("Started GPM profile %s", profile_id)
        return ws_endpoint

    def stop_profile(
        self, profile_id: str, extra_payload: Optional[Dict[str, str]] = None
    ) -> None:
        if not self.stop_path:
            return
        payload = {"profile_id": profile_id}
        if extra_payload:
            payload.update(extra_payload)
        try:
            self._perform_request(self.stop_path, self.stop_method, payload)
            logging.info("Stopped GPM profile %s", profile_id)
        except Exception as exc:  # noqa: broad-exception-caught
            logging.warning("Unable to stop GPM profile %s: %s", profile_id, exc)

    def _perform_request(self, path: str, method: str, payload: Dict[str, str]) -> Dict:
        if not path:
            raise GpmClientError("GPM endpoint path is not configured")
        url = f"{self.base_url}{path}"
        request_kwargs = {"timeout": self.timeout}
        method = method.upper()
        if method == "GET":
            request_kwargs["params"] = payload
            response = self.session.get(url, **request_kwargs)
        else:
            request_kwargs["json"] = payload
            response = self.session.request(method, url, **request_kwargs)
        response.raise_for_status()
        try:
            return response.json()
        except ValueError as exc:
            raise GpmClientError("GPM response is not valid JSON") from exc

    @staticmethod
    def _extract_ws_endpoint(response_data: Dict) -> Optional[str]:
        """استخراج remote_debugging_address من استجابة GPM API"""
        if not isinstance(response_data, dict):
            return None
        
        # الحصول على remote_debugging_address من data (حسب وثائق GPM API)
        profile_data = response_data.get("data", {}) if isinstance(response_data.get("data"), dict) else {}
        remote_address = profile_data.get("remote_debugging_address")
        
        if remote_address:
            # تحويل إلى http:// للاتصال عبر CDP
            if not remote_address.startswith(("http://", "ws://")):
                return f"http://{remote_address}"
            return remote_address
        
        # البحث عن WebSocket endpoints (للتوافق مع الإصدارات القديمة)
        candidates = [
            response_data.get("wsEndpoint"),
            response_data.get("ws_endpoint"),
            response_data.get("wsUrl"),
            response_data.get("ws_url"),
        ]

        for nested_key in ("data", "value", "result"):
            candidate = response_data.get(nested_key, {})
            if isinstance(candidate, dict):
                candidates.extend([
                    candidate.get("wsEndpoint"),
                    candidate.get("ws_endpoint"),
                    candidate.get("wsUrl"),
                    candidate.get("ws_url"),
                    candidate.get("remote_debugging_address"),
                ])

        for ws_endpoint in candidates:
            if ws_endpoint:
                # تحويل remote_debugging_address إلى http://
                if not ws_endpoint.startswith(("http://", "ws://")):
                    return f"http://{ws_endpoint}"
                return ws_endpoint
        return None

