"""AWC HTTP API 客户端（只读需求接口）。"""

from __future__ import annotations

import re

import httpx

from . import __version__

REQ_CODE_RE = re.compile(r"^REQ-\d{6}-\d{4}$", re.IGNORECASE)
UUID_RE = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
    r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
)

LIST_FILTER_KEYS = (
    "status",
    "type",
    "group_id",
    "project_id",
    "hospital_id",
    "created_by",
    "assignee",
    "handler",
    "mine",
    "q",
    "month",
    "commit_review_status",
    "rework_only",
    "priority",
    "due",
    "sort",
    "page",
    "page_size",
)


class AwcApiError(RuntimeError):
    """AWC API 返回错误或网络请求失败。"""

    def __init__(self, message: str, status_code: int | None = None, detail=None):
        super().__init__(message)
        self.status_code = status_code
        self.detail = detail


class RequirementNotFoundError(LookupError):
    """未找到指定编号或 ID 的需求。"""


def _format_detail(data) -> str:
    if isinstance(data, dict):
        detail = data.get("detail")
        if isinstance(detail, str):
            return detail
        if isinstance(detail, list):
            parts = []
            for item in detail:
                if isinstance(item, dict):
                    parts.append(str(item.get("msg") or item.get("detail") or item))
                else:
                    parts.append(str(item))
            return "; ".join(parts)
        if detail is not None:
            return str(detail)
        message = data.get("message")
        if message:
            return str(message)
        return str(data)
    if data is None:
        return ""
    return str(data)


class AwcClient:
    def __init__(
        self,
        base_url: str,
        token: str,
        *,
        timeout: float = 30.0,
        transport: httpx.BaseTransport | None = None,
    ):
        self.base_url = base_url.rstrip("/")
        self._client = httpx.Client(
            base_url=self.base_url,
            timeout=timeout,
            transport=transport,
            headers={
                "Authorization": f"Bearer {token}",
                "User-Agent": f"awc-mcp/{__version__}",
                "Accept": "application/json",
            },
        )

    def close(self) -> None:
        self._client.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()
        return False

    def _request(
        self,
        method: str,
        path: str,
        *,
        params=None,
        json=None,
        data=None,
        files=None,
    ):
        try:
            resp = self._client.request(
                method, path, params=params, json=json, data=data, files=files
            )
        except httpx.HTTPError as exc:
            raise AwcApiError(f"请求 AWC 失败: {exc}") from exc
        if resp.status_code >= 400:
            data = None
            try:
                data = resp.json()
            except ValueError:
                data = resp.text[:500] if resp.text else None
            detail = _format_detail(data)
            message = f"AWC API {resp.status_code}"
            if detail:
                message += f": {detail}"
            raise AwcApiError(message, status_code=resp.status_code, detail=data)
        if resp.status_code == 204 or not resp.content:
            return None
        try:
            return resp.json()
        except ValueError as exc:
            raise AwcApiError("AWC API 返回了非 JSON 响应") from exc

    def whoami(self) -> dict:
        return self._request("GET", "/api/users/me")

    def list_requirements(self, filters: dict | None = None) -> dict:
        params = {}
        for key, value in (filters or {}).items():
            if key not in LIST_FILTER_KEYS:
                continue
            if value is None or value == "":
                continue
            params[key] = value
        return self._request("GET", "/api/requirements", params=params)

    def get_requirement(self, requirement_id: str) -> dict:
        return self._request("GET", f"/api/requirements/{requirement_id}")

    def get_options(self) -> dict:
        return self._request("GET", "/api/requirements/options")

    def create_requirement(self, payload: dict) -> dict:
        """Create a requirement via multipart form (requires requirements:write)."""
        data = {}
        for key in (
            "title",
            "type",
            "group_id",
            "project_id",
            "new_program_name",
            "submitted_at",
            "detail",
            "rework_of_id",
        ):
            value = payload.get(key)
            if value is not None:
                data[key] = str(value)
        hospital_ids = payload.get("hospital_ids") or []
        if isinstance(hospital_ids, (list, tuple)):
            data["hospital_ids"] = ",".join(
                str(item).strip() for item in hospital_ids if str(item).strip()
            )
        elif hospital_ids:
            data["hospital_ids"] = str(hospital_ids)
        return self._request("POST", "/api/requirements", data=data)

    def get_stats(
        self, *, month: str = "", group_id: str = "", user_id: str = ""
    ) -> dict:
        params = {}
        if month:
            params["month"] = month
        if group_id:
            params["group_id"] = group_id
        if user_id:
            params["user_id"] = user_id
        return self._request("GET", "/api/requirements/stats", params=params)

    def resolve_requirement_id(self, value: str) -> str:
        text = str(value or "").strip()
        if not text:
            raise RequirementNotFoundError("需求 ID 或编号不能为空")
        if UUID_RE.match(text):
            return text.lower()
        if not REQ_CODE_RE.match(text):
            raise RequirementNotFoundError(
                f"需求标识格式不正确: {text}（应为 UUID 或 REQ-YYYYMM-NNNN 编号）"
            )
        data = self.list_requirements({"q": text, "page_size": 50})
        items = data.get("items") or []
        code = text.upper()
        for item in items:
            if str(item.get("code") or "").upper() == code:
                return str(item["id"])
        raise RequirementNotFoundError(f"未找到编号为 {code} 的需求")


def compact_requirement(item: dict) -> dict:
    owner = (
        item.get("assignee_display_name")
        or item.get("claimed_by_display_name")
        or ""
    )
    return {
        "id": item.get("id", ""),
        "code": item.get("code", ""),
        "title": item.get("title", ""),
        "type": item.get("type", ""),
        "type_label": item.get("type_label", ""),
        "status": item.get("status", ""),
        "status_label": item.get("status_label", ""),
        "priority": item.get("priority", ""),
        "priority_label": item.get("priority_label", ""),
        "group_name": item.get("group_name", ""),
        "project_name": item.get("project_name", ""),
        "created_by": item.get("created_by_display_name")
        or item.get("created_by_username", ""),
        "owner": owner,
        "due_at": item.get("due_at_cn", ""),
        "due_text": item.get("due_text", ""),
        "is_overdue": bool(item.get("is_overdue", False)),
        "working_display": item.get("working_display", ""),
        "perf_month": item.get("perf_month", ""),
        "rework_label": item.get("rework_label") or "",
        "created_at": item.get("created_at_cn", ""),
        "done_at": item.get("done_at_cn", ""),
    }


def compact_requirement_detail(item: dict) -> dict:
    result = compact_requirement(item)
    result.update(
        {
            "detail": item.get("detail", ""),
            "hospitals": item.get("hospitals") or [],
            "approved_minutes": item.get("approved_minutes"),
            "approved_hours": item.get("approved_hours"),
            "reviewed_by": item.get("reviewed_by", ""),
            "reviewed_at": item.get("reviewed_at_cn", ""),
            "review_note": item.get("review_note", ""),
            "reject_reason": item.get("reject_reason", ""),
            "review_stage": item.get("review_stage", ""),
            "review_stage_label": item.get("review_stage_label", ""),
            "review_round": item.get("review_round", 0),
            "assignee": {
                "username": item.get("assignee_username", ""),
                "display_name": item.get("assignee_display_name", ""),
                "assigned_by": item.get("assigned_by", ""),
                "assigned_at": item.get("assigned_at_cn", ""),
            },
            "claimed_by": {
                "username": item.get("claimed_by_username", ""),
                "display_name": item.get("claimed_by_display_name", ""),
                "claimed_at": item.get("claimed_at_cn", ""),
            },
            "submitted_at": item.get("submitted_at", ""),
            "commit_sha": item.get("commit_sha", ""),
            "commit_review_status": item.get("commit_review_status", ""),
            "commit_review_status_label": item.get("commit_review_status_label", ""),
            "commit_reviewed_by": item.get("commit_reviewed_by", ""),
            "commit_reviewed_at": item.get("commit_reviewed_at_cn", ""),
            "commit_review_note": item.get("commit_review_note", ""),
            "working_seconds": item.get("working_seconds", 0),
            "natural_seconds": item.get("natural_seconds", 0),
            "perf_eligible": item.get("perf_eligible", True),
            "perf_exclude_reason": item.get("perf_exclude_reason", ""),
            "rework_of_id": item.get("rework_of_id", ""),
            "rework_reason_label": item.get("rework_reason_label", ""),
            "rework_children_count": item.get("rework_children_count", 0),
            "is_test": bool(item.get("is_test", False)),
            "permissions": item.get("permissions") or {},
            "events": [
                {
                    "action": ev.get("action", ""),
                    "actor": ev.get("actor_username", ""),
                    "from_status": ev.get("from_status", ""),
                    "to_status": ev.get("to_status", ""),
                    "note": ev.get("note", ""),
                    "at": ev.get("created_at_cn", ""),
                }
                for ev in (item.get("events") or [])
            ],
            "attachments": [
                {
                    "id": att.get("id", ""),
                    "file_name": att.get("file_name", ""),
                    "size_bytes": att.get("size_bytes", 0),
                    "content_type": att.get("content_type", ""),
                    "uploaded_by": att.get("uploaded_by", ""),
                    "uploaded_at": att.get("uploaded_at_cn", ""),
                }
                for att in (item.get("attachments") or [])
            ],
            "hour_review": item.get("hour_review"),
        }
    )
    return result
