import asyncio

from awc_mcp import server


class FakeClient:
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def whoami(self):
        return {
            "id": "u1",
            "username": "alice",
            "display_name": "Alice",
            "role": "user",
            "department_name": "研发部",
            "group_name": "随访组",
            "user_level": "member",
        }

    def list_requirements(self, filters):
        assert filters["status"] == "open"
        assert filters["q"] == "体检"
        return {
            "total": 1,
            "page": 1,
            "page_size": 20,
            "items": [
                {
                    "id": "r1",
                    "code": "REQ-202612-0001",
                    "title": "体检需求",
                    "status": "open",
                    "status_label": "待认领",
                    "priority": "a",
                    "priority_label": "A 加急",
                    "assignee_display_name": "",
                    "claimed_by_display_name": "张三",
                }
            ],
        }

    def resolve_requirement_id(self, value):
        assert value == "REQ-202612-0001"
        return "r1"

    def get_requirement(self, rid):
        return {
            "id": rid,
            "code": "REQ-202612-0001",
            "title": "体检需求",
            "detail": "详情",
            "events": [],
            "attachments": [{"id": "a1", "file_name": "a.txt", "size_bytes": 10}],
        }

    def get_options(self):
        return {
            "groups": [{"id": "g1", "name": "体检组"}],
            "projects": [
                {"id": "p1", "name": "体检服务", "system_name": "宇信"},
                {"id": "p2", "name": "随访服务", "system_name": "宇信"},
            ],
            "hospitals": [{"id": "h1", "name": "东升医院"}],
            "rd_users": [{"id": "u1", "username": "alice", "display_name": "Alice"}],
            "submitters": [{"username": "bob", "display_name": "Bob"}],
            "types": [{"value": "requirement", "label": "需求"}],
            "priorities": [{"value": "a", "label": "A 加急"}],
            "statuses": [{"value": "open", "label": "待认领"}],
            "rework_reasons": [],
            "actor": {"username": "alice"},
            "server_time_cn": "2026-12-25 08:00:00",
        }

    def get_stats(self, month="", group_id="", user_id=""):
        return {"month": month, "group_id": group_id, "user_id": user_id}

    def create_requirement(self, payload):
        assert payload["title"] == "新增需求"
        assert payload["group_id"] == "__rd_department__"
        assert payload["project_id"] == "digital_employee_platform"
        assert payload["hospital_ids"] == []
        return {
            "id": "r-new",
            "code": "REQ-202612-0099",
            "title": payload["title"],
            "detail": payload["detail"],
            "status": "pending_review",
            "status_label": "待审核",
            "events": [],
            "attachments": [],
        }


def _patch(monkeypatch):
    monkeypatch.setattr(server, "_client", lambda: FakeClient())


class FakeWriteClient(FakeClient):
    pass


def _patch_write(monkeypatch):
    class FakeConfig:
        base_url = "https://szyg.example.com"

    monkeypatch.setattr(
        server, "_write_client", lambda: (FakeConfig(), FakeWriteClient())
    )


def test_server_tools(monkeypatch):
    _patch(monkeypatch)
    assert server.whoami()["username"] == "alice"

    listed = server.list_requirements(status="open", q="体检")
    assert listed["total"] == 1
    assert listed["items"][0]["owner"] == "张三"

    detail = server.get_requirement("REQ-202612-0001")
    assert detail["detail"] == "详情"
    assert detail["attachments"][0]["file_name"] == "a.txt"

    options = server.get_requirement_options()
    assert "groups" in options
    assert "counts" in options
    assert options["counts"]["projects"] == 2

    searched = server.get_requirement_options(query="体检")
    assert searched["projects"] == [
        {"id": "p1", "name": "体检服务", "system_name": "宇信"}
    ]
    assert searched["hospitals"] == []

    capped = server.get_requirement_options(kinds=["projects"], limit=1)
    assert len(capped["projects"]) == 1
    assert capped["truncated"] == [
        {"kind": "projects", "matched": 2, "returned": 1}
    ]

    stats = server.get_requirement_stats(month="2026-12")
    assert stats == {"month": "2026-12", "group_id": "", "user_id": ""}


def test_create_requirement_tool(monkeypatch):
    _patch_write(monkeypatch)
    created = server.create_requirement(
        title="新增需求",
        detail="## 背景\n\n内容",
        group_id="__rd_department__",
        project_id="digital_employee_platform",
    )
    assert created["code"] == "REQ-202612-0099"
    assert created["link"] == "https://szyg.example.com/requirements/r-new"


def test_mcp_server_registers_readonly_tools():
    tools = asyncio.run(server.mcp.list_tools())
    names = {tool.name for tool in tools}
    assert {
        "whoami",
        "list_requirements",
        "get_requirement",
        "get_requirement_options",
        "get_requirement_stats",
        "create_requirement",
    } <= names
