# awc-mcp

AWC 内部需求 / Bug 单的 MCP 工具（读取 + 创建）。

通过 AWC 现有 HTTP API 访问数据，不直连数据库，不绕过 AWC 的权限、可见范围和审计。

## 前置：AWC 设备令牌

按最小权限拆成两个设备令牌：

- 读取 token（`requirements:read`）：`whoami`、查询列表/详情/选项/统计
- 写入 token（`requirements:write`）：仅用于 `create_requirement`

可在 AWC 网页登录会话下调用 `/api/devices` 创建（或使用「设备令牌」页面）：

```bash
POST /api/devices
{"name": "awc-mcp", "expires_days": 180, "scopes": ["requirements:read"]}

POST /api/devices
{"name": "awc-mcp-write", "expires_days": 180, "scopes": ["requirements:write"]}
```

返回的 `token` 只在创建时显示一次。

## 配置

优先读取环境变量，其次读取 `~/.config/awc-mcp/config.json`：

```bash
export AWC_BASE_URL="https://your-awc.example.com"
export AWC_API_TOKEN="..."       # requirements:read
export AWC_API_WRITE_TOKEN="..." # requirements:write，可选
```

或创建配置文件（建议权限 600）：

```json
{
  "base_url": "https://your-awc.example.com",
  "token": "...",
  "write_token": "..."
}
```

写入 token 也可以单独保存到 `~/.config/awc-mcp/write-token`（权限 600），
比写进 `config.json` 更容易单独撤销/替换。读取 token 仍保持只读。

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

会校验配置、当前用户身份和 `requirements:read` 权限，并提示写入 token 是否已配置；
不打印任何 token。

## 安装到 OpenCode

```bash
opencode mcp add awc-mcp --global -- /home/soda/.local/bin/awc-mcp
opencode mcp list
```

## MCP 工具

只读工具（使用读取 token）：

- `whoami`：查看当前 token 对应身份
- `list_requirements`：查询/筛选需求列表（支持 status/type/mine/q/priority/due 等）
- `get_requirement`：查询单个需求详情，支持 UUID 或 `REQ-YYYYMM-NNNN` 编号
- `get_requirement_options`：查询组、项目、医院、用户等选项 ID
- `get_requirement_stats`：按月份/组/人查询需求统计

写入工具（使用独立写入 token）：

- `create_requirement`：创建需求/Bug 单
  - 参数：`title`、`detail`（支持 Markdown）、`type`（requirement/bug/new_program）、
    `group_id`、`project_id`、`new_program_name`、`hospital_ids`、`rework_of_id`、`submitted_at`
  - 建议先调用 `get_requirement_options` 确认 `group_id` / `project_id`
  - 返回详情及 `link`（AWC 需求详情页链接）

## 测试

```bash
uv run pytest
```
