import httpx
import pytest

from awc_mcp.client import (
    AwcApiError,
    AwcClient,
    RequirementNotFoundError,
    compact_requirement_detail,
)


def _client(handler):
    return AwcClient(
        "https://awc.example.com",
        "tok-123",
        transport=httpx.MockTransport(handler),
    )


def test_client_sends_auth_and_filters():
    seen = {}

    def handler(request: httpx.Request):
        seen["auth"] = request.headers.get("authorization")
        seen["ua"] = request.headers.get("user-agent")
        seen["url"] = str(request.url)
        return httpx.Response(
            200,
            json={"items": [], "total": 0, "page": 1, "page_size": 20},
        )

    with _client(handler) as client:
        data = client.list_requirements(
            {"status": "open", "q": "体检", "page": 1, "ignored": "x"}
        )
    assert data["total"] == 0
    assert seen["auth"] == "Bearer tok-123"
    assert seen["ua"].startswith("awc-mcp/")
    assert "status=open" in seen["url"]
    assert "q=" in seen["url"]
    assert "ignored" not in seen["url"]


def test_client_formats_api_error_detail():
    def handler(request):
        return httpx.Response(403, json={"detail": "设备令牌无权访问该接口"})

    with _client(handler) as client:
        with pytest.raises(AwcApiError) as exc:
            client.list_requirements()
    assert exc.value.status_code == 403
    assert "设备令牌无权访问该接口" in str(exc.value)


def test_resolve_requirement_code_and_get_detail():
    calls = []

    def handler(request):
        calls.append(str(request.url))
        if request.url.path == "/api/requirements":
            return httpx.Response(
                200,
                json={
                    "items": [
                        {"id": "11111111-1111-1111-1111-111111111111", "code": "REQ-202612-0001"}
                    ],
                    "total": 1,
                },
            )
        if request.url.path.endswith("/11111111-1111-1111-1111-111111111111"):
            return httpx.Response(
                200,
                json={
                    "id": "11111111-1111-1111-1111-111111111111",
                    "code": "REQ-202612-0001",
                    "title": "测试需求",
                    "status": "open",
                    "status_label": "待认领",
                    "detail": "详细描述",
                    "events": [
                        {
                            "action": "submit",
                            "actor_username": "alice",
                            "note": "提交需求",
                            "created_at_cn": "2026-12-25 08:00:00",
                        }
                    ],
                    "attachments": [],
                },
            )
        return httpx.Response(404, json={"detail": "not found"})

    with _client(handler) as client:
        rid = client.resolve_requirement_id("req-202612-0001")
        assert rid == "11111111-1111-1111-1111-111111111111"
        detail = compact_requirement_detail(client.get_requirement(rid))

    assert len(calls) == 2
    assert detail["code"] == "REQ-202612-0001"
    assert detail["detail"] == "详细描述"
    assert detail["events"][0]["actor"] == "alice"
    assert detail["attachments"] == []


def test_resolve_requirement_not_found():
    def handler(request):
        return httpx.Response(200, json={"items": [], "total": 0})

    with _client(handler) as client:
        with pytest.raises(RequirementNotFoundError):
            client.resolve_requirement_id("REQ-202612-9999")
        with pytest.raises(RequirementNotFoundError):
            client.resolve_requirement_id("not-a-code")


def test_whoami_and_stats_endpoints():
    def handler(request):
        if request.url.path == "/api/users/me":
            return httpx.Response(200, json={"username": "alice"})
        if request.url.path == "/api/requirements/stats":
            assert request.url.params.get("month") == "2026-12"
            return httpx.Response(200, json={"ok": True})
        return httpx.Response(404)

    with _client(handler) as client:
        assert client.whoami()["username"] == "alice"
        assert client.get_stats(month="2026-12") == {"ok": True}


def test_create_requirement_posts_multipart_form():
    seen = {}

    def handler(request):
        seen["method"] = request.method
        seen["path"] = request.url.path
        seen["auth"] = request.headers.get("authorization")
        seen["content_type"] = request.headers.get("content-type", "")
        seen["body"] = request.content.decode("utf-8", "replace")
        return httpx.Response(
            200,
            json={
                "id": "11111111-1111-1111-1111-111111111111",
                "code": "REQ-202612-0099",
                "title": "测试创建",
                "detail": "## 内容",
                "status": "pending_review",
                "attachments": [],
                "events": [],
            },
        )

    with _client(handler) as client:
        data = client.create_requirement(
            {
                "title": "测试创建",
                "detail": "## 内容",
                "type": "requirement",
                "group_id": "__rd_department__",
                "project_id": "digital_employee_platform",
                "hospital_ids": ["h1", "h2"],
            }
        )
    assert data["code"] == "REQ-202612-0099"
    assert seen["method"] == "POST"
    assert seen["path"] == "/api/requirements"
    assert seen["auth"] == "Bearer tok-123"
    assert "application/x-www-form-urlencoded" in seen["content_type"]
    from urllib.parse import parse_qs
    form = parse_qs(seen["body"])
    assert form["title"] == ["测试创建"]
    assert form["detail"] == ["## 内容"]
    assert form["group_id"] == ["__rd_department__"]
    assert form["project_id"] == ["digital_employee_platform"]
    assert form["hospital_ids"] == ["h1,h2"]
