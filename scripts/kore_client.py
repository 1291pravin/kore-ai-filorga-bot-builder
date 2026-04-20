"""Kore.ai Platform API client.

Thin wrapper around the Kore.ai XO Platform public APIs. Every call:
  - Refreshes the JWT if it is older than 55 minutes
  - Retries on 429 with exponential backoff (up to 5 attempts)
  - Raises KoreAPIError with the server message on 4xx/5xx so callers can
    surface actionable diagnostics

Endpoint paths reference the v10+ public API. If Kore.ai changes an endpoint,
update the constant at the top of the relevant method rather than hunting
through call sites.
"""

import time
from typing import Any, Optional

import requests

from jwt_util import generate_jwt


class KoreAPIError(Exception):
    """Raised when the Kore.ai API returns a non-retryable error."""

    def __init__(self, status: int, message: str, endpoint: str):
        self.status = status
        self.endpoint = endpoint
        super().__init__(f"[{status}] {endpoint}: {message}")


class KoreClient:
    def __init__(self, host: str, client_id: str, client_secret: str):
        self.host = host.rstrip("/")
        self.client_id = client_id
        self.client_secret = client_secret
        self._token: Optional[str] = None
        self._token_issued_at: float = 0

    # -------- Auth --------

    def _token_or_refresh(self) -> str:
        # Regenerate if missing or older than 55 min (Kore JWT TTL is 1h)
        if not self._token or (time.time() - self._token_issued_at) > 55 * 60:
            self._token = generate_jwt(self.client_id, self.client_secret)
            self._token_issued_at = time.time()
        return self._token

    def _headers(self, extra: Optional[dict] = None) -> dict:
        h = {
            "auth": self._token_or_refresh(),
            "Content-Type": "application/json",
        }
        if extra:
            h.update(extra)
        return h

    # -------- Core request helper --------

    def _request(
        self,
        method: str,
        path: str,
        *,
        json_body: Optional[dict] = None,
        params: Optional[dict] = None,
        files: Optional[dict] = None,
        max_retries: int = 5,
    ) -> Any:
        url = f"{self.host}{path}"
        delay = 1.0
        last_err = None

        for attempt in range(max_retries):
            headers = self._headers()
            if files:
                # requests will set multipart boundary itself
                headers.pop("Content-Type", None)

            resp = requests.request(
                method, url, headers=headers, json=json_body,
                params=params, files=files, timeout=60,
            )

            if resp.status_code == 429:
                time.sleep(delay)
                delay *= 2
                continue

            if 200 <= resp.status_code < 300:
                if resp.text:
                    try:
                        return resp.json()
                    except ValueError:
                        return resp.text
                return None

            # Non-retryable error
            try:
                msg = resp.json().get("errors") or resp.json().get("message") or resp.text
            except ValueError:
                msg = resp.text
            raise KoreAPIError(resp.status_code, str(msg), path)

        raise KoreAPIError(429, f"Exceeded {max_retries} retries", path)

    # -------- Bot lifecycle --------

    def ping(self) -> bool:
        """Sanity check that credentials work. Calls a lightweight endpoint."""
        try:
            self._request("GET", "/api/public/builder/bots")
            return True
        except KoreAPIError:
            return False

    def list_bots(self) -> list[dict]:
        result = self._request("GET", "/api/public/builder/bots")
        if isinstance(result, dict):
            return result.get("bots", [])
        return result or []

    def find_bot_by_name(self, name: str) -> Optional[dict]:
        for bot in self.list_bots():
            if bot.get("name") == name:
                return bot
        return None

    def create_bot(self, name: str, languages: list[str], auto_detect: bool = True) -> dict:
        body = {
            "name": name,
            "languages": languages,
            "primaryLanguage": languages[0],
            "autoLanguageDetection": auto_detect,
            "botType": "standard",
        }
        return self._request("POST", "/api/public/builder/bot", json_body=body)

    def delete_bot(self, bot_id: str) -> None:
        self._request("DELETE", f"/api/public/bot/{bot_id}")

    # -------- Intents --------

    def create_intent(self, bot_id: str, intent_name: str, language: str) -> dict:
        body = {"intentName": intent_name, "language": language}
        return self._request(
            "POST", f"/api/public/bot/{bot_id}/intent", json_body=body
        )

    def add_utterances(
        self, bot_id: str, intent_name: str, utterances: list[str], language: str
    ) -> dict:
        body = {
            "intent": intent_name,
            "utterances": utterances,
            "language": language,
        }
        return self._request(
            "POST", f"/api/public/bot/{bot_id}/utterance", json_body=body
        )

    # -------- Shopify integration --------

    def configure_shopify(
        self, bot_id: str, store_domain: str, admin_token: str
    ) -> dict:
        body = {
            "actionName": "Shopify",
            "authType": "preAuthorize",
            "authMode": "basicAuth",
            "credentials": {
                "subDomain": store_domain,
                "apiKey": admin_token,
            },
        }
        return self._request(
            "POST", f"/api/public/bot/{bot_id}/integration/shopify",
            json_body=body,
        )

    # -------- Dialog tasks --------

    def create_dialog_task(
        self, bot_id: str, intent_name: str, shopify_action: Optional[str],
        response_en: str, response_fr: str,
    ) -> dict:
        """Create a dialog task. If shopify_action is set, wire to Shopify node."""
        nodes = []
        if shopify_action:
            nodes.append({
                "type": "service",
                "name": f"{intent_name}_shopify_lookup",
                "serviceType": "shopify",
                "action": shopify_action,
            })
        nodes.append({
            "type": "message",
            "name": f"{intent_name}_response",
            "responses": {"en": response_en, "fr": response_fr},
        })

        body = {
            "dialogName": f"{intent_name}_dialog",
            "triggerIntent": intent_name,
            "nodes": nodes,
        }
        return self._request(
            "POST", f"/api/public/bot/{bot_id}/dialogTask",
            json_body=body,
        )

    # -------- Knowledge AI (FAQ upload) --------

    def upload_faq_document(self, bot_id: str, file_path: str) -> dict:
        with open(file_path, "rb") as f:
            files = {"file": (file_path.split("/")[-1], f)}
            return self._request(
                "POST", f"/api/public/bot/{bot_id}/knowledgeGraph/document",
                files=files,
            )

    # -------- Training --------

    def train_nlp(self, bot_id: str) -> dict:
        return self._request("POST", f"/api/public/bot/{bot_id}/mlmodel/train")

    def train_faq(self, bot_id: str) -> dict:
        return self._request("POST", f"/api/public/bot/{bot_id}/faq/train")

    def training_status(self, bot_id: str) -> dict:
        return self._request("GET", f"/api/public/bot/{bot_id}/mlmodel/status")

    def wait_for_training(self, bot_id: str, timeout_s: int = 600) -> None:
        deadline = time.time() + timeout_s
        while time.time() < deadline:
            status = self.training_status(bot_id)
            state = status.get("status", "").lower()
            if state in ("complete", "completed", "success"):
                return
            if state in ("failed", "error"):
                raise KoreAPIError(500, f"Training failed: {status}", "train")
            time.sleep(5)
        raise KoreAPIError(504, "Training timed out", "train")

    # -------- Channels --------

    def enable_web_channel(self, bot_id: str) -> dict:
        body = {"channel": "webclient", "status": "enabled"}
        return self._request(
            "POST", f"/api/public/bot/{bot_id}/channel", json_body=body
        )

    # -------- Publishing --------

    def publish_bot(self, bot_id: str, comment: str = "Initial automated deploy") -> dict:
        body = {"comments": comment, "allTasks": True}
        return self._request(
            "POST", f"/api/public/bot/{bot_id}/publish", json_body=body
        )

    # -------- Chat smoke test --------

    def send_chat(self, bot_id: str, message: str, user_id: str = "smoke-test") -> dict:
        body = {
            "message": {"text": message},
            "userId": user_id,
            "botId": bot_id,
        }
        return self._request(
            "POST", f"/api/public/bot/{bot_id}/message", json_body=body
        )
