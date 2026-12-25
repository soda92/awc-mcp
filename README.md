# awc-mcp

AWC 内部需求 / Bug 单的 MCP 工具（只读版）。

通过 AWC 现有 HTTP API 访问数据，不直连数据库，不绕过 AWC 的权限、可见范围和审计。

## 前置：AWC 设备令牌

需要使用带 `requirements:read` scope 的 AWC 设备令牌。可在 AWC 网页登录会话下调用 `/api/devices` 创建：

```bash
POST /api/devices
{"name": "awc-mcp", "expires_days": 180, "scopes": ["requirements:read"]}
```

返回的 `token` 只在创建时显示一次。

## 配置

优先读取环境变量，其次读取 `~/.config/awc-mcp/config.json`：

```bash
export AWC_BASE_URL="https://your-awc.example.com"
export AWC_API_TOKEN="..."
```

或创建配置文件（建议权限 600）：

```json
{
  "base_url": "https://your-awc.example.com",
  "token": "..."
}
```

## 安装

```bash
cd ~/src/awc-mcp
uv sync

# 安装全局命令
uv tool install --editable .
```

## 检查连接

```bash
awc-mcp check
```

会校验配置、当前用户身份和 `requirements:read` 权限，不打印 token。

## 安装到 OpenCode

```bash
opencode mcp add awc-mcp --global -- /home/soda/.local/bin/awc-mcp
opencode mcp list
```

## MCP 工具（只读）

- `whoami`：查看当前 token 对应身份
- `list_requirements`：查询/筛选需求列表（支持 status/type/mine/q/priority/due 等）
- `get_requirement`：查询单个需求详情，支持 UUID 或 `REQ-YYYYMM-NNNN` 编号
- `get_requirement_options`：查询组、项目、医院、用户等选项 ID
- `get_requirement_stats`：按月份/组/人查询需求统计

## 测试

```bash
uv run pytest
```
