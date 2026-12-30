"""听风商户 OpenAPI v1。"""
import hashlib
import hmac
import http.client
import json
import re
import secrets
import time
from urllib.parse import urlsplit


class ApiError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def _id(value):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", value):
        raise ValueError("编号无效")
    return value


def _sign(secret, text):
    return hmac.new(secret.encode(), text.encode(), hashlib.sha256).hexdigest()


def verify_webhook(key_id, secret, headers, body: bytes):
    """传入原始请求体，校验成功返回批次。"""
    h = {k.lower(): v for k, v in headers.items()}
    def get(name):
        return h.get("x-tingfeng-" + name, "")
    ts, nonce = get("timestamp"), get("nonce")
    if (not secret or get("key-id") != _id(key_id)
            or not re.fullmatch("[0-9]{1,10}", ts) or abs(int(time.time()) - int(ts)) > 300
            or not re.fullmatch("[0-9a-f]{32}", nonce)):
        raise ValueError("回调标识或时间无效")
    expected = "v1=" + _sign(secret, f"v1\n{ts}\n{nonce}\n{hashlib.sha256(body).hexdigest()}")
    if not hmac.compare_digest(expected.encode(), get("signature").encode()):
        raise ValueError("回调签名无效")
    data = json.loads(body)
    if not isinstance(data, dict) or data.get("request_id") != _id(get("request-id")) or not isinstance(data.get("notifications"), list):
        raise ValueError("回调批次无效")
    return data


class Client:
    MIN_INCOME_USD = "min_income_usd"
    MIN_EXPENSE_USD = "min_expense_usd"
    AMOUNT_USD = "amount_usd"
    TRON_ACCOUNT_ACTIVATE = "tron.account.activate"
    MATCH_ROLE_SENDER = "sender"
    MATCH_ROLE_SUBJECT = "subject"
    ACTIVATION_FEE_SUN = "activation_fee_sun"
    TRON_STAKING_WITHDRAW = "tron.staking.withdraw"
    WITHDRAW_TYPE = "withdraw_type"
    WITHDRAW_PRINCIPAL = "principal"
    WITHDRAW_REWARD = "reward"
    APPROVAL_ACTION = "action"
    APPROVAL_APPROVE = "approve"
    APPROVAL_REVOKE = "revoke"
    MATCH_ROLE_OWNER = "owner"
    MATCH_ROLE_SPENDER = "spender"
    TRANSACTION_NORMAL = "normal"
    TRANSACTION_INTERNAL = "internal"

    def __init__(self, base_url, key_id, secret):
        u = urlsplit(base_url)
        if not secret or not u.hostname or u.username is not None or u.path not in ("", "/") or u.query or u.fragment or not (
                u.scheme == "https" or u.scheme == "http" and u.hostname == "127.0.0.1"):
            raise ValueError("请检查服务地址及密钥")
        self._url, self._key, self._secret = u, _id(key_id), secret

    def _request(self, method, path, data=None):
        target = "/api/v1/" + path
        body = b"" if data is None else json.dumps(data, ensure_ascii=False, allow_nan=False).encode()
        ts, nonce = str(int(time.time())), secrets.token_hex(16)
        text = "\n".join(["TINGFENG-API-V1", self._key, ts, nonce, method, target, hashlib.sha256(body).hexdigest()])
        headers = {"Content-Type": "application/json", "X-Tingfeng-Key-Id": self._key,
                   "X-Tingfeng-Timestamp": ts, "X-Tingfeng-Nonce": nonce,
                   "X-Tingfeng-Signature": _sign(self._secret, text)}
        cls = http.client.HTTPSConnection if self._url.scheme == "https" else http.client.HTTPConnection
        conn = cls(self._url.hostname, self._url.port, timeout=10)
        try:
            conn.request(method, target, body, headers)
            response = conn.getresponse()
            status, raw = response.status, response.read()
        finally:
            conn.close()
        try:
            result = json.loads(raw)
        except ValueError:
            raise ApiError(status, "响应不是 JSON") from None
        if not isinstance(result, dict) or not 200 <= status < 300 or not isinstance(result.get("data"), dict):
            raise ApiError(status, result.get("message", "请求失败") if isinstance(result, dict) else "响应格式错误")
        return result["data"]

    def app(self):
        return self._request("GET", "app")

    def events(self):
        return self._request("GET", "events")

    def addresses(self, limit=25, after_id=""):
        if type(limit) is not int or not 1 <= limit <= 100:
            raise ValueError("limit 应为 1–100")
        return self._request("GET", f"addresses?limit={limit}" + ("&after_id=" + _id(after_id) if after_id else ""))

    def address(self, monitor_id):
        return self._request("GET", "addresses/" + _id(monitor_id))

    def batch_create_addresses(self, items):
        return self.batch_addresses("create", items)

    def batch_update_addresses(self, items):
        return self.batch_addresses("update", items)

    def batch_delete_addresses(self, items):
        return self.batch_addresses("delete", items)

    def batch_query_addresses(self, items):
        return self.batch_addresses("query", items)

    def batch_addresses(self, action, items):
        return self._request("POST", "addresses/batch", {"action": action, "items": items})

    def create_address(self, data):
        if isinstance(data, str):
            data = {"address": data}
        return self._request("POST", "addresses", data)

    def update_address(self, monitor_id, data):
        return self._request("PATCH", "addresses/" + _id(monitor_id), data)

    def delete_address(self, monitor_id, data=None):
        return self._request("DELETE", "addresses/" + _id(monitor_id), data)
