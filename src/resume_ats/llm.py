"""Gemini API client and API-key storage. The only module that talks to the internet.

The key lives in the operating system's credential store (Windows Credential Manager), never in the database
or the project folder. The GEMINI_API_KEY environment variable is used when no key has been saved.
"""
from __future__ import annotations

import json
import os
import time

import httpx
import keyring
from keyring.errors import KeyringError

BASE = "https://generativelanguage.googleapis.com/v1beta"
SERVICE, ACCOUNT = "resume-ats", "gemini-api-key"
RETRIES = 3


class LLMError(Exception):
    """A model call failed. The message is safe to show and never contains the key."""


def get_key() -> tuple[str | None, str | None]:
    """The key and where it came from: 'saved', 'environment' or None."""
    try:
        saved = keyring.get_password(SERVICE, ACCOUNT)
    except KeyringError:
        saved = None
    if saved:
        return saved, "saved"
    env = os.environ.get("GEMINI_API_KEY", "").strip()
    return (env, "environment") if env else (None, None)


def save_key(key: str) -> None:
    try:
        keyring.set_password(SERVICE, ACCOUNT, key)
    except KeyringError:
        raise LLMError("This computer's credential store refused the key. Set GEMINI_API_KEY before starting the server instead.")


def delete_key() -> None:
    try:
        if keyring.get_password(SERVICE, ACCOUNT):
            keyring.delete_password(SERVICE, ACCOUNT)
    except KeyringError:
        raise LLMError("The saved key could not be removed from the credential store.")


def _explain(resp: httpx.Response) -> str:
    try:
        body = resp.json()
        err = (body[0] if isinstance(body, list) and body else body).get("error", {})      # /interactions wraps some errors in a list
        detail = str(err.get("message") or "")[:300]
    except (ValueError, AttributeError):
        detail = ""
    if resp.status_code in (401, 403) or "api key not valid" in detail.lower():
        return "Google rejected the API key. Check it on the AI settings page."
    if resp.status_code == 429:
        return f"The Gemini usage limit was reached. Wait, or choose another model. {detail}".strip()
    if resp.status_code == 404:
        return f"The model was not found. Choose another on the AI settings page. {detail}".strip()
    return f"Gemini returned an error ({resp.status_code}). {detail}".strip()


class GeminiClient:
    def __init__(self, key: str, transport: httpx.BaseTransport | None = None, wait=time.sleep):
        self._http = httpx.Client(headers={"x-goog-api-key": key}, timeout=120, transport=transport)
        self._wait = wait

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self._http.close()

    def _send(self, method: str, path: str, **kw) -> dict:
        for attempt in range(RETRIES):
            last = attempt == RETRIES - 1
            try:
                resp = self._http.request(method, BASE + path, **kw)
            except httpx.HTTPError as exc:
                if last:
                    raise LLMError(f"Gemini could not be reached ({type(exc).__name__}).") from None
            else:
                if resp.is_success:
                    try:
                        return resp.json()
                    except ValueError:
                        raise LLMError("Gemini returned an unreadable response.") from None
                if last or not (resp.status_code == 429 or resp.status_code >= 500):
                    raise LLMError(_explain(resp))
            self._wait(4 * 2 ** attempt)
        raise AssertionError("unreachable")

    def models(self) -> list[str]:
        """Ids of the text models this key can list. Also serves as the connection test."""
        found = self._send("GET", "/models", params={"pageSize": 1000}).get("models", [])
        ids = {m["name"].removeprefix("models/") for m in found if "generateContent" in m.get("supportedGenerationMethods", [])}
        return sorted(i for i in ids if i.startswith("gemini") and not any(x in i for x in ("image", "tts", "audio", "live", "embedding", "robotics", "computer-use")))

    def complete(self, model: str, system: str, prompt: str, schema: dict) -> tuple[dict, dict]:
        """One structured call: the parsed JSON object and its token counts."""
        body = self._send("POST", "/interactions", json={
            "model": model, "system_instruction": system, "input": prompt, "store": False,      # do not keep it on Google's side
            "response_format": {"type": "text", "mime_type": "application/json", "schema": schema}})
        if body.get("status") != "completed":
            raise LLMError(f"Gemini did not finish the answer (status: {body.get('status')}).")
        text = "".join(c.get("text", "") for s in body.get("steps", []) if s.get("type") == "model_output"
                       for c in s.get("content", []) if c.get("type") == "text")
        try:
            out = json.loads(text)
        except ValueError:
            out = None
        if not isinstance(out, dict):
            raise LLMError("Gemini's answer was not the requested JSON.")
        u = body.get("usage") or {}
        return out, {"input_tokens": u.get("total_input_tokens") or 0,
                     "output_tokens": (u.get("total_output_tokens") or 0) + (u.get("total_thought_tokens") or 0)}
