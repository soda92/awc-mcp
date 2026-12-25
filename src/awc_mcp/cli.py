"""awc-mcp 命令行入口。"""

from __future__ import annotations

import argparse
import logging
import sys

from .client import AwcClient
from .config import load_config
from .server import mcp


def _check() -> int:
    try:
        cfg = load_config()
    except Exception as exc:
        print(f"配置错误: {exc}", file=sys.stderr)
        return 1
    print(f"base_url: {cfg.base_url}")
    print(
        "write_token: "
        + ("configured" if cfg.write_token else "missing (create_requirement disabled)")
    )
    try:
        with AwcClient(cfg.base_url, cfg.token) as client:
            user = client.whoami()
            print(
                "user: {} ({}) role={} dept={} group={}".format(
                    user.get("username", ""),
                    user.get("display_name", ""),
                    user.get("role", ""),
                    user.get("department_name", ""),
                    user.get("group_name", ""),
                )
            )
            data = client.list_requirements({"page": 1, "page_size": 1})
            print(f"requirements: OK, total={data.get('total', 0)}")
    except Exception as exc:
        print(f"连接检查失败: {exc}", file=sys.stderr)
        return 1
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="awc-mcp",
        description="AWC 需求/Bug 单 MCP 服务",
    )
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("serve", help="启动 MCP stdio 服务（默认）")
    sub.add_parser("check", help="检查配置、身份与 requirements:read 权限")
    return parser


def main(argv: list[str] | None = None) -> int:
    logging.getLogger("httpx").setLevel(logging.WARNING)
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "check":
        return _check()
    mcp.run(transport="stdio")
    return 0


if __name__ == "__main__":
    sys.exit(main())
