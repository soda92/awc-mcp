"""AWC MCP 工具定义（需求/Bug 单读取与写入）。"""

from __future__ import annotations

from mcp.server.mcpserver import MCPServer

from . import __version__
from .client import (
    AwcClient,
    compact_requirement,
    compact_requirement_detail,
)
from .config import Config, load_config, require_write_token

DEFAULT_OPTION_KINDS = (
    "groups",
    "projects",
    "hospitals",
    "rd_users",
    "submitters",
    "types",
    "priorities",
    "statuses",
    "rework_reasons",
)
SMALL_OPTION_KINDS = ("groups", "types", "priorities", "statuses", "rework_reasons")

mcp = MCPServer(
    name="awc-mcp",
    version=__version__,
    instructions=(
        "AWC requirement/bug ticket tools. Read tools use the read token: "
        "whoami, list_requirements, get_requirement (UUID or REQ-YYYYMM-NNNN), "
        "get_requirement_options, get_requirement_stats. "
        "create_requirement uses the separate requirements:write token to "
        "create a new ticket; confirm title/detail/group/project before writing."
    ),
)


def _client() -> AwcClient:
    cfg = load_config()
    return AwcClient(cfg.base_url, cfg.token)


def _write_client() -> tuple[Config, AwcClient]:
    cfg = load_config()
    token = require_write_token(cfg)
    return cfg, AwcClient(cfg.base_url, token)


def _matches_query(item: dict, query: str) -> bool:
    needle = query.casefold()
    for key, value in item.items():
        if isinstance(value, str) and needle in value.casefold():
            return True
    return False


@mcp.tool()
def whoami() -> dict:
    """Return the AWC user identity associated with the configured token."""
    with _client() as client:
        user = client.whoami()
    return {
        "id": user.get("id", ""),
        "username": user.get("username", ""),
        "display_name": user.get("display_name", ""),
        "role": user.get("role", ""),
        "department_name": user.get("department_name", ""),
        "group_name": user.get("group_name", ""),
        "user_level": user.get("user_level", ""),
    }


@mcp.tool()
def list_requirements(
    status: str | None = None,
    type: str | None = None,
    group_id: str | None = None,
    project_id: str | None = None,
    hospital_id: str | None = None,
    created_by: str | None = None,
    assignee: str | None = None,
    handler: str | None = None,
    mine: str | None = None,
    q: str | None = None,
    month: str | None = None,
    commit_review_status: str | None = None,
    rework_only: str | None = None,
    priority: str | None = None,
    due: str | None = None,
    sort: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> dict:
    """List/search AWC requirements and bugs.

    Common filter values:
    - status: pending_review, rejected, open, assigned, in_progress, done, cancelled
    - type: requirement, bug, new_program
    - mine: created, claimed, assigned
    - due: overdue, today, 3d, unset
    - priority: s, a, b, c (comma-separated allowed)
    - rework_only: yes, rd, non_rd
    - sort: newest, oldest, created, etc.
    - q: free-text search over code/title/detail/project/creator
    """
    with _client() as client:
        data = client.list_requirements(
            {
                "status": status,
                "type": type,
                "group_id": group_id,
                "project_id": project_id,
                "hospital_id": hospital_id,
                "created_by": created_by,
                "assignee": assignee,
                "handler": handler,
                "mine": mine,
                "q": q,
                "month": month,
                "commit_review_status": commit_review_status,
                "rework_only": rework_only,
                "priority": priority,
                "due": due,
                "sort": sort,
                "page": page,
                "page_size": page_size,
            }
        )
    result = {
        "total": data.get("total", 0),
        "page": data.get("page", page),
        "page_size": data.get("page_size", page_size),
        "items": [compact_requirement(item) for item in (data.get("items") or [])],
    }
    if data.get("summary") is not None:
        result["summary"] = data["summary"]
    return result


@mcp.tool()
def get_requirement(requirement: str) -> dict:
    """Get full detail for one requirement, by UUID or REQ-YYYYMM-NNNN code."""
    with _client() as client:
        requirement_id = client.resolve_requirement_id(requirement)
        data = client.get_requirement(requirement_id)
    return compact_requirement_detail(data)


@mcp.tool()
def get_requirement_options(
    query: str = "",
    kinds: list[str] | None = None,
    limit: int = 50,
) -> dict:
    """Look up IDs/names for groups, projects, hospitals, users and enums.

    - Empty query with no kinds: returns small enum/group lists plus counts.
    - Non-empty query: searches projects, hospitals, rd_users, submitters and groups.
    - Use kinds to request specific lists, e.g. ["projects", "hospitals"].
    - limit caps items returned per kind (default 50).
    """
    with _client() as client:
        options = client.get_options()

    query = (query or "").strip()
    selected = [k for k in (kinds or []) if k in DEFAULT_OPTION_KINDS]
    if selected:
        result_kinds = selected
    elif query:
        result_kinds = list(DEFAULT_OPTION_KINDS)
    else:
        result_kinds = list(SMALL_OPTION_KINDS)

    result = {
        "query": query,
        "actor": options.get("actor") or {},
        "server_time_cn": options.get("server_time_cn", ""),
    }
    if not query and not kinds:
        result["counts"] = {
            key: len(options.get(key) or [])
            for key in DEFAULT_OPTION_KINDS
            if key not in SMALL_OPTION_KINDS
        }

    cap = max(1, min(int(limit or 50), 200))
    truncated = []
    for kind in result_kinds:
        if kind not in options:
            continue
        value = options.get(kind)
        if isinstance(value, list):
            items = [item for item in value if isinstance(item, dict)]
            if query:
                items = [item for item in items if _matches_query(item, query)]
            if len(items) > cap:
                truncated.append({"kind": kind, "matched": len(items), "returned": cap})
                items = items[:cap]
            result[kind] = items
        else:
            result[kind] = value
    if truncated:
        result["truncated"] = truncated
    return result


@mcp.tool()
def get_requirement_stats(
    month: str = "",
    group_id: str = "",
    user_id: str = "",
) -> dict:
    """Get monthly requirement workload statistics (YYYY-MM month optional)."""
    with _client() as client:
        return client.get_stats(month=month, group_id=group_id, user_id=user_id)


@mcp.tool()
def create_requirement(
    title: str,
    detail: str,
    type: str = "requirement",
    group_id: str = "",
    project_id: str = "",
    new_program_name: str = "",
    hospital_ids: list[str] | None = None,
    rework_of_id: str = "",
    submitted_at: str = "",
) -> dict:
    """Create a new AWC requirement/bug ticket using the requirements:write token.

    Before calling:
    - Use get_requirement_options to resolve group_id and project_id.
    - Confirm title, detail, group, project and type with the user.
    - For type=requirement/bug provide project_id; for type=new_program provide
      new_program_name and pass project_id="".
    """
    cfg, client = _write_client()
    with client:
        data = client.create_requirement(
            {
                "title": title,
                "detail": detail,
                "type": type,
                "group_id": group_id,
                "project_id": project_id,
                "new_program_name": new_program_name,
                "hospital_ids": hospital_ids or [],
                "rework_of_id": rework_of_id,
                "submitted_at": submitted_at,
            }
        )
    result = compact_requirement_detail(data)
    if result.get("id"):
        result["link"] = f"{cfg.base_url}/requirements/{result['id']}"
    return result
