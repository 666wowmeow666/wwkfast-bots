"""
4logist CRM API client (OAuth2 password grant + Bearer JWT).
Compatible with existing pezdyuk/cerber usage and schema.json.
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
        self.base_url = settings.crm_base_url.rstrip("/")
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
                headers={"User-Agent": "WWKFast-Bots/2.0", "Accept": "application/json"},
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
        payload = {
            "grant_type": "password",
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "username": self.username,
            "password": self.password,
        }
        async with session.post(url, json=payload) as resp:
            text = await resp.text()
            if resp.status != 200:
                logger.error("CRM auth failed %s: %s", resp.status, text[:400])
                raise RuntimeError(f"CRM auth failed: {resp.status}")
            data = await resp.json()
            self._token = data["access_token"]
            expires_in = int(data.get("expires_in", 3600))
            self._token_expires_at = time.time() + expires_in
            logger.info("CRM token refreshed, expires in %ss", expires_in)
            return self._token

    def _api_paths(self, path: str) -> List[str]:
        path = path if path.startswith("/") else f"/{path}"
        if path.startswith("/api/"):
            return [path, path[4:]]
        return [f"/api{path}", path]

    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: Optional[Dict] = None,
        data: Any = None,
        json: Optional[Dict] = None,
    ) -> Any:
        token = await self._ensure_token()
        session = await self._get_session()
        headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}

        last_error: Optional[Exception] = None
        for p in self._api_paths(path):
            url = f"{self.base_url}{p}"
            try:
                kwargs: Dict[str, Any] = {"headers": headers, "params": params}
                if data is not None:
                    kwargs["data"] = data
                if json is not None:
                    kwargs["json"] = json
                async with session.request(method, url, **kwargs) as resp:
                    text = await resp.text()
                    logger.info("CRM %s %s → %s", method, p, resp.status)
                    if resp.status == 404:
                        continue
                    if resp.status >= 400:
                        logger.error("CRM error body: %s", text[:400])
                        raise RuntimeError(f"CRM error {resp.status}: {text[:200]}")
                    if not text:
                        return None
                    try:
                        return await resp.json()
                    except Exception:
                        return text
            except RuntimeError:
                raise
            except Exception as e:
                last_error = e
                logger.warning("CRM path %s failed: %s", p, e)
        if last_error:
            raise last_error
        raise RuntimeError(f"CRM path not found: {path}")

    async def list_orders(
        self,
        *,
        page: int = 1,
        limit: int = 50,
        order_code: Optional[str] = None,
        filters: Optional[Dict] = None,
    ) -> List[Dict]:
        """POST /orders/list — как в рабочем pezdyuk (FormData + filter orderCode)."""
        token = await self._ensure_token()
        session = await self._get_session()
        headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}

        form = aiohttp.FormData()
        if order_code:
            form.add_field("form_order_api_filter[orderCode]", str(order_code).strip())
        if filters:
            for k, v in filters.items():
                if v is not None:
                    form.add_field(k, str(v))

        params = {"page": str(page), "limit": str(limit)}
        last_err: Optional[Exception] = None
        for path in self._api_paths("/orders/list"):
            url = f"{self.base_url}{path}"
            try:
                async with session.post(url, headers=headers, data=form, params=params) as resp:
                    logger.info("CRM POST %s → %s", path, resp.status)
                    if resp.status == 404:
                        continue
                    if resp.status >= 400:
                        body = await resp.text()
                        logger.error("orders/list body: %s", body[:400])
                        raise RuntimeError(f"orders/list {resp.status}")
                    data = await resp.json()
                    if isinstance(data, dict):
                        return data.get("data") or data.get("items") or []
                    return data or []
            except RuntimeError:
                raise
            except Exception as e:
                last_err = e
                logger.warning("orders/list %s failed: %s", path, e)
        if last_err:
            raise last_err
        return []

    async def get_order_detail(self, order_id: str) -> Dict:
        """GET /orders/{id}/all-info"""
        token = await self._ensure_token()
        session = await self._get_session()
        headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}
        for path in self._api_paths(f"/orders/{order_id}/all-info"):
            url = f"{self.base_url}{path}"
            try:
                async with session.get(url, headers=headers) as resp:
                    logger.info("CRM GET %s → %s", path, resp.status)
                    if resp.status == 404:
                        continue
                    if resp.status >= 400:
                        body = await resp.text()
                        logger.error("all-info body: %s", body[:300])
                        continue
                    data = await resp.json()
                    if isinstance(data, dict):
                        return data.get("data") or data
                    return {}
            except Exception as e:
                logger.warning("all-info %s: %s", path, e)
        return {}

    @staticmethod
    def _order_codes_equal(a: str, b: str) -> bool:
        """Сравнение номеров: точное + без ведущих нулей."""
        a, b = str(a).strip(), str(b).strip()
        if a == b:
            return True
        if a.isdigit() and b.isdigit() and int(a) == int(b):
            return True
        return False

    async def fetch_order(self, code: str) -> Dict:
        """
        Рабочий путь из оригинального pezdyuk:
        1) POST orders/list с form_order_api_filter[orderCode]
        2) точное совпадение order_code
        3) GET orders/{id}/all-info
        4) fallback: list без фильтра (первые страницы) + клиентский match
        """
        code = str(code).strip()
        if not code:
            return {"error": "not_found"}

        try:
            orders = await self.list_orders(order_code=code, limit=50)
        except Exception as e:
            logger.error("list_orders failed: %s", e)
            err = str(e).lower()
            return {"error": "auth" if "auth" in err or "401" in err else "api"}

        logger.info("fetch_order %r → list returned %s item(s)", code, len(orders))

        match = None
        for o in orders:
            oc = o.get("order_code") or o.get("orderCode") or o.get("code") or ""
            if self._order_codes_equal(oc, code):
                match = o
                break
        if match is None and len(orders) == 1:
            match = orders[0]
            logger.info("fetch_order: single result fallback id=%s code=%s", match.get("id"), match.get("order_code"))

        if match is None:
            logger.info("fetch_order: no filter match, scanning recent pages")
            try:
                for page in range(1, 4):
                    batch = await self.list_orders(page=page, limit=100)
                    for o in batch:
                        oc = o.get("order_code") or o.get("orderCode") or o.get("code") or ""
                        if self._order_codes_equal(oc, code):
                            match = o
                            break
                    if match or not batch:
                        break
            except Exception as e:
                logger.warning("fetch_order scan fallback: %s", e)

        if match is None:
            return {"error": "not_found"}

        oid = match.get("id") or match.get("orderId")
        if oid:
            try:
                detail = await self.get_order_detail(str(oid))
                if detail:
                    detail.setdefault("order_code", match.get("order_code") or code)
                    detail.setdefault("id", oid)
                    return detail
            except Exception as e:
                logger.error("get_order_detail %s: %s", oid, e)
        return match

    async def get_order_statuses(self) -> Any:
        return await self._request("GET", "/order-statuses/list")

    async def list_clients(
        self,
        *,
        page: int = 1,
        limit: int = 50,
        client_id: Optional[str] = None,
        filters: Optional[Dict] = None,
    ) -> List[Dict]:
        form = aiohttp.FormData()
        if client_id:
            form.add_field("form[clientId][0]", str(client_id))
        if filters:
            for k, v in filters.items():
                if v is not None:
                    form.add_field(k, str(v))
        result = await self._request(
            "POST",
            "/clients/list",
            params={"page": page, "limit": limit},
            data=form,
        )
        if isinstance(result, dict):
            return result.get("data") or []
        return result or []

    async def fetch_client(self, client_id: str) -> Optional[Dict]:
        clients = await self.list_clients(client_id=str(client_id), limit=5)
        return clients[0] if clients else None

    async def find_client_by_phone(self, phone: str) -> Any:
        return await self._request("GET", f"/clients/contact-person/{phone}")

    async def list_order_documents(self, order_id: Optional[str] = None) -> List[Dict]:
        """Как в оригинале: form_document_api_filter[order] + visible-on-extranet."""
        token = await self._ensure_token()
        session = await self._get_session()
        headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}
        form = aiohttp.FormData()
        if order_id:
            form.add_field("form_document_api_filter[order]", str(order_id))
        for path in self._api_paths("/order-documents/list"):
            url = f"{self.base_url}{path}"
            try:
                async with session.post(url, headers=headers, data=form) as resp:
                    logger.info("CRM POST %s → %s", path, resp.status)
                    if resp.status == 404:
                        continue
                    if resp.status >= 400:
                        body = await resp.text()
                        logger.error("order-documents body: %s", body[:300])
                        continue
                    data = await resp.json()
                    docs = data.get("data") if isinstance(data, dict) else (data or [])
                    if not isinstance(docs, list):
                        return []
                    visible = []
                    for doc in docs:
                        if (
                            doc.get("is_visible_on_extranet")
                            or doc.get("extranet_visible")
                            or doc.get("client_visible")
                            or doc.get("available_for_client")
                            or True
                        ):
                            visible.append(doc)
                    return visible
            except Exception as e:
                logger.warning("order-documents %s: %s", path, e)
        return []

    async def get_document(self, document_id: str) -> Any:
        return await self._request("GET", f"/order-documents/get-document/{document_id}")

    async def get_current_user(self) -> Any:
        result = await self._request("GET", "/users/get-current-user")
        if isinstance(result, dict):
            return result.get("data") or result
        return result

    async def list_users(self) -> Any:
        return await self._request("GET", "/users/list")

    async def list_requests(
        self,
        *,
        page: int = 1,
        limit: int = 50,
        filters: Optional[Dict] = None,
    ) -> List[Dict]:
        form = aiohttp.FormData()
        if filters:
            for k, v in filters.items():
                if v is not None:
                    form.add_field(k, str(v))
        result = await self._request(
            "POST",
            "/requests/list",
            params={"page": page, "limit": limit},
            data=form if filters else None,
        )
        if isinstance(result, dict):
            return result.get("data") or []
        return result or []

    async def list_comments(self, filters: Optional[Dict] = None) -> Any:
        form = aiohttp.FormData()
        if filters:
            for k, v in filters.items():
                if v is not None:
                    form.add_field(k, str(v))
        return await self._request("POST", "/comments/list", data=form if filters else None)

    async def create_comment(self, data: Dict) -> Any:
        form = aiohttp.FormData()
        for k, v in data.items():
            if v is not None:
                form.add_field(k, str(v))
        return await self._request("POST", "/comments/new", data=form)


crm = CRMClient()
