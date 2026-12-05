"""
4logist CRM API client (OAuth2 password grant + Bearer JWT).
Based on OpenAPI schema from schema.json and existing bot usage.
"""
from __future__ import annotations

import logging
import time
from typing import Any, Dict, List, Optional

import aiohttp

from shared.config import settings

logger = logging.getLogger(__name__)


class CRMClient:
    def __init__(self) -> None:
        self.base_url = settings.crm_base_url
        self.client_id = settings.crm_client_id
        self.client_secret = settings.crm_client_secret
        self.username = settings.crm_username
        self.password = settings.crm_password

        self._token: Optional[str] = None
        self._token_expires_at: float = 0.0
        self._session: Optional[aiohttp.ClientSession] = None

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=30),
                headers={"User-Agent": "WWKFast-Bots/2.0"},
            )
        return self._session

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()

    async def _ensure_token(self) -> str:
        if self._token and time.time() < self._token_expires_at - 60:
            return self._token

        session = await self._get_session()
        url = f"{self.base_url}/oauth/v2/token"
        data = {
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "grant_type": "password",
            "username": self.username,
            "password": self.password,
        }
        async with session.post(url, data=data) as resp:
            text = await resp.text()
            if resp.status != 200:
                logger.error("CRM auth failed %s: %s", resp.status, text[:300])
                raise RuntimeError(f"CRM auth failed: {resp.status}")
            payload = await resp.json()
            self._token = payload["access_token"]
            expires_in = int(payload.get("expires_in", 3600))
            self._token_expires_at = time.time() + expires_in
            logger.info("CRM token refreshed, expires in %ss", expires_in)
            return self._token

    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: Optional[Dict] = None,
        data: Optional[Dict] = None,
        json: Optional[Dict] = None,
        form: Optional[aiohttp.FormData] = None,
    ) -> Any:
        token = await self._ensure_token()
        session = await self._get_session()
        url = f"{self.base_url}{path}"
        headers = {"Authorization": f"Bearer {token}"}

        kwargs: Dict[str, Any] = {"headers": headers, "params": params}
        if form is not None:
            kwargs["data"] = form
        elif data is not None:
            kwargs["data"] = data
        elif json is not None:
            kwargs["json"] = json

        async with session.request(method, url, **kwargs) as resp:
            text = await resp.text()
            if resp.status >= 400:
                logger.error("CRM %s %s → %s: %s", method, path, resp.status, text[:400])
                raise RuntimeError(f"CRM error {resp.status}: {text[:200]}")
            if not text:
                return None
            try:
                return await resp.json()
            except Exception:
                return text

    async def list_orders(self, *, page: int = 1, limit: int = 50, filters: Optional[Dict] = None) -> Any:
        form = aiohttp.FormData()
        if filters:
            for k, v in filters.items():
                if v is not None:
                    form.add_field(k, str(v))
        return await self._request("POST", "/api/orders/list", params={"page": page, "limit": limit}, form=form if filters else None)

    async def get_order(self, order_id: str) -> Any:
        return await self._request("GET", f"/api/orders/{order_id}/all-info")

    async def get_order_statuses(self) -> Any:
        return await self._request("GET", "/api/order-statuses/list")

    async def list_requests(self, *, page: int = 1, limit: int = 50, filters: Optional[Dict] = None) -> Any:
        form = aiohttp.FormData()
        if filters:
            for k, v in filters.items():
                if v is not None:
                    form.add_field(k, str(v))
        return await self._request("POST", "/api/requests/list", params={"page": page, "limit": limit}, form=form if filters else None)

    async def list_clients(self, *, page: int = 1, limit: int = 50, filters: Optional[Dict] = None) -> Any:
        form = aiohttp.FormData()
        if filters:
            for k, v in filters.items():
                if v is not None:
                    form.add_field(k, str(v))
        return await self._request("POST", "/api/clients/list", params={"page": page, "limit": limit}, form=form if filters else None)

    async def find_client_by_phone(self, phone: str) -> Any:
        return await self._request("GET", f"/api/clients/contact-person/{phone}")

    async def list_order_documents(self, order_id: Optional[str] = None) -> Any:
        form = aiohttp.FormData()
        if order_id:
            form.add_field("form_order_document_api_filter[orderId][]", str(order_id))
        return await self._request("POST", "/api/order-documents/list", form=form)

    async def get_document(self, document_id: str) -> Any:
        return await self._request("GET", f"/api/order-documents/get-document/{document_id}")

    async def get_current_user(self) -> Any:
        return await self._request("GET", "/api/users/get-current-user")

    async def list_users(self) -> Any:
        return await self._request("GET", "/api/users/list")

    async def list_comments(self, filters: Optional[Dict] = None) -> Any:
        form = aiohttp.FormData()
        if filters:
            for k, v in filters.items():
                if v is not None:
                    form.add_field(k, str(v))
        return await self._request("POST", "/api/comments/list", form=form if filters else None)

    async def create_comment(self, data: Dict) -> Any:
        form = aiohttp.FormData()
        for k, v in data.items():
            if v is not None:
                form.add_field(k, str(v))
        return await self._request("POST", "/api/comments/new", form=form)


crm = CRMClient()
