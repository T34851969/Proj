# API 契约

> **低频查阅文档**：日常开发不用看。只在三种时候打开——改后端接口、接新客户端、排查 4xx/5xx。
>
> 本文是 HTTP 契约的**唯一出处**，内容与 `backend/app/routes/*.py`、`backend/app/models/schemas.py` 逐条对应。
> 部署、环境变量全量、数据目录见 [OPS.md](OPS.md)；工程约定见 [AGENTS.md](AGENTS.md)。
>
> 可运行的接口沙盒：服务启动后访问 `http://<host>:<port>/docs`（FastAPI Swagger UI）。

## 目录

- [0. 通用约定](#0-通用约定)
- [1. 接口总览](#1-接口总览)
- [2. 健康检查](#2-健康检查)
- [3. 账号与鉴权](#3-账号与鉴权)
- [4. 简历生成](#4-简历生成)
- [5. 导出 Word](#5-导出-word)
- [6. AI 对话（SSE）](#6-ai-对话sse)
- [7. 简历档案](#7-简历档案)
- [8. 知识库](#8-知识库)
- [9. 提示词模板](#9-提示词模板)
- [10. 模板市场（动态模板中心）](#10-模板市场动态模板中心)
- [11. 模型服务配置（admin）](#11-模型服务配置admin)
- [12. 运营后台（admin）](#12-运营后台admin)
- [13. 静态托管与 SPA 回退](#13-静态托管与-spa-回退)
- [附录 A 数据模型](#附录-a-数据模型)
- [附录 B 客户端接入要点](#附录-b-客户端接入要点)
- [附录 C 限额与超时](#附录-c-限额与超时)

---

## 0. 通用约定

| 项 | 约定 |
| --- | --- |
| 基础地址 | `http://<host>:<port>`，默认 `http://127.0.0.1:8000` |
| 接口前缀 | 除 `/` 与 SPA 回退外，**全部**为 `/api/*` |
| 编码 | 请求/响应均为 UTF-8 JSON；文件上传为 `multipart/form-data` |
| 时间 | ISO 8601 字符串，UTC 时区（如 `2026-11-18T00:26:30+00:00`） |
| 错误体 | `{"detail": "<可展示的中文文案>"}`；参数校验失败为 FastAPI 原生 422，`detail` 是数组 |

### 0.1 鉴权

请求头 `Authorization: Bearer <token>`，令牌由 `/api/auth/register` 或 `/api/auth/login` 签发。

| 路径 | 匿名可访问 | 说明 |
| --- | --- | --- |
| `GET /api/health` | 是 | 健康检查 |
| `/api/auth/*` | 是 | 注册/登录/登出/当前身份/改密 |
| `GET /api/templates`、`POST /api/templates/{id}/use` | 是 | 模板市场公开接口（任何 `AUTH_MODE` 下都放行；带令牌则按用户计） |
| 其余 `/api/*` | 视 `AUTH_MODE` | `required`（默认）→ 401；`optional` → 放行 |

- `AUTH_MODE=required` 且无有效令牌 → `401 {"detail":"未登录或令牌无效，请先注册/登录"}`
- `AUTH_MODE=required` 且非 admin 且对 `/api/knowledge-base/*` 做 `PUT`/`POST`/`DELETE` → `403 {"detail":"知识库管理仅限运营者账号"}`
- 令牌 7 天**滑动**过期（每次解析成功即续期），登出后立即失效，账号被禁用后令牌解析层直接拒绝。
- **迁移兼容**：`.env` 设置了 `ACCESS_CODE` 时，`X-Access-Code: <口令>` 头仍被接受，并映射为 `role=admin` 的内部用户（`id=0`、`username=__legacy_access_code__`）。新客户端不要依赖此通道。

### 0.2 限流

仅两处，滑动窗口 60 秒：

| 路由 | 键 | 超限 |
| --- | --- | --- |
| `POST /api/chat` | 已登录按 `user:<username>`，否则 `ip:<client.host>` | `429 {"detail":"请求过于频繁，请稍后再试"}` |
| `POST /api/generate-resume` | 同上 | 同上 |

窗口上限由 `RATE_LIMIT_PER_MINUTE`（默认 30）控制；设为 `0` 即关闭限流。

### 0.3 状态码语义

| 码 | 本项目中的含义 |
| --- | --- |
| 200 / 201 | 成功；201 仅用于 `auth/register`、`profiles`、`knowledge-base/documents`（含 upload）、`admin/templates` |
| 400 | 业务参数非法（文件名/格式/大小、旧密码错、URL 非法、档案超限、模板 Schema 非法、删除内置模板等） |
| 401 | 未登录、令牌无效/过期、账号被禁用、用户名或密码错误、上游 API Key 无效 |
| 403 | 权限不足（非 admin 访问管理接口）、注册关闭、邀请码错误 |
| 404 | 资源不存在（档案、知识库文档、用户、模板） |
| 409 | 用户名已被注册 |
| 422 | Pydantic 校验失败（字段长度/正则/枚举） |
| 429 | 限流或登录失败锁定 |
| 500 | 服务端内部错误（如 Word 生成失败） |
| 502 | 上游 LLM 未配置、连不上或返回错误 |
| 504 | 上游 LLM 超时 |

---

### /api/v1/* 错误响应

业务错误、参数校验、鉴权和限流错误统一返回 JSON。detail 为错误说明，code 为机器可读字符串，requestId 与响应头 X-Request-ID 一致。参数错误为 422，未登录为 401，权限不足为 403，资源不存在为 404，状态冲突为 409，超限为 429。原有接口保留原校验响应格式。

## 1. 接口总览

| 方法 | 路径 | 权限 | 说明 |
| --- | --- | --- | --- |
| GET | `/` | 匿名 | 前端入口页或运行提示 |
| GET | `/api/health` | 匿名 | 健康检查 |
| POST | `/api/auth/register` | 匿名 | 自助注册（201） |
| POST | `/api/auth/login` | 匿名 | 登录 |
| POST | `/api/auth/logout` | 登录 | 登出（吊销当前令牌） |
| GET | `/api/auth/me` | 登录 | 当前身份 |
| POST | `/api/auth/change-password` | 登录 | 修改自己的密码 |
| POST | `/api/v1/resume/diagnose` | 登录 | JD 体检（限流） |
| POST | `/api/v1/resume/tailor` | 登录 | 字段改写（限流） |
| POST | `/api/v1/interviews` | 登录 | 创建 |
| GET | `/api/v1/interviews` | 登录 | 历史 |
| GET | `/api/v1/interviews/{session_id}` | 登录 | 详情 |
| DELETE | `/api/v1/interviews/{session_id}` | 登录 | 删除 |
| POST | `/api/v1/interviews/{session_id}/turns` | 登录 | 回答 |
| POST | `/api/v1/interviews/{session_id}/finish` | 登录 | 复盘 |
| POST | `/api/generate-resume` | 登录 | 生成简历（限流） |
| POST | `/api/export-resume/docx` | 登录 | 导出 Word |
| POST | `/api/chat` | 登录 | AI 对话，SSE 流式（限流） |
| GET | `/api/profiles` | 登录 | 档案列表 |
| POST | `/api/profiles` | 登录 | 新建档案（201） |
| GET | `/api/profiles/{id}` | 登录 | 档案详情 |
| PUT | `/api/profiles/{id}` | 登录 | 更新档案 |
| DELETE | `/api/profiles/{id}` | 登录 | 删除档案 |
| GET | `/api/knowledge-base/config` | 登录 | 检索配置 |
| PUT | `/api/knowledge-base/config` | admin | 改检索配置 |
| GET | `/api/knowledge-base/documents` | 登录 | 文档列表 |
| POST | `/api/knowledge-base/documents` | admin | 新建文档（201） |
| POST | `/api/knowledge-base/documents/upload` | admin | 上传文件（201） |
| DELETE | `/api/knowledge-base/documents/{id}` | admin | 删除文档 |
| GET | `/api/prompt-templates` | 登录 | 提示词模板列表 |
| GET | `/api/templates` | 匿名 | 模板市场列表（仅已上架，可筛选/排序） |
| POST | `/api/templates/{id}/use` | 匿名 | 上报模板使用（计数 +1，防刷去重） |
| GET | `/api/admin/templates` | admin | 全部模板（含草稿/下架）及使用量 |
| POST | `/api/admin/templates` | admin | 新建模板（201） |
| PUT | `/api/admin/templates/{id}` | admin | 编辑模板元数据/Schema/排序/状态 |
| DELETE | `/api/admin/templates/{id}` | admin | 删除模板（内置模板不可删） |
| GET | `/api/llm-config` | admin | 模型服务配置 |
| PUT | `/api/llm-config` | admin | 保存模型服务配置（热生效） |
| DELETE | `/api/llm-config` | admin | 清除在线配置，回落 `.env` |
| POST | `/api/llm-config/test` | admin | 测试连通性 |
| GET | `/api/admin/users` | admin | 用户列表 |
| PATCH | `/api/admin/users/{id}/status` | admin | 启用/禁用用户 |
| POST | `/api/admin/users/{id}/reset-password` | admin | 重置用户密码 |
| GET | `/api/admin/stats` | admin | 统计概览 |
| GET | `/api/admin/events` | admin | 审计事件 |
| GET | `/{full_path}` | 匿名 | SPA 回退 |

---

## 2. 健康检查

### `GET /api/health`

无需鉴权。用于探活与排障，不查数据库。

**响应**

```json
{
  "ok": true,
  "now": "2026-11-18T00:26:30.123456+00:00",
  "provider": "llm-configured",
  "embedding": "ready",
  "auth": "disabled"
}
```

| 字段 | 取值 | 含义 |
| --- | --- | --- |
| `ok` | 恒 `true` | 进程存活即真 |
| `now` | ISO 8601 | 服务端当前时间 |
| `provider` | `llm-configured` / `local-fallback` | 在线配置与环境配置解析后 URL 和 Key 是否同时非空 |
| `embedding` | `ready` / `loading` / `unavailable: <原因>` / `not-installed` | 本地嵌入模型状态 |
| `auth` | `enabled` / `disabled` | **仅反映旧版 `ACCESS_CODE` 是否设置**，与 `AUTH_MODE` 无关 |

> provider 按运行时配置优先、环境配置兜底的顺序检查 URL 和 Key。保存或清除配置后立即生效，连通性由模型测试接口验证。

---

## 3. 账号与鉴权

### `POST /api/auth/register` → 201

**请求**

```json
{
  "username": "student01",
  "password": "abc12345",
  "email": "student01@example.com",
  "inviteCode": ""
}
```

| 字段 | 必填 | 约束 |
| --- | --- | --- |
| `username` | 是 | 4–32 位，正则 `^[A-Za-z0-9_-]+$` |
| `password` | 是 | 8–128 位，且**必须同时含字母与数字** |
| `email` | 否 | ≤254，可为空串 |
| `inviteCode` | 否 | ≤64，`REGISTRATION_MODE=invite` 时必填 |

**响应** `AuthResponse`（见附录 A），`role` 恒为 `user`。

**错误**

| 码 | detail | 触发 |
| --- | --- | --- |
| 403 | `当前未开放注册` | `REGISTRATION_MODE=closed` |
| 403 | `邀请码缺失或不正确` | `invite` 模式下码不对 |
| 409 | `用户名已被注册` | 重名 |
| 422 | `用户名须为 4-32 位字母、数字、下划线或连字符` / `密码长度至少 8 位` / `密码须同时包含字母和数字` | 校验失败 |

### `POST /api/auth/login`

**请求**：`{"username": "...", "password": "..."}`

**响应** `AuthResponse`。

**错误**

| 码 | detail | 触发 |
| --- | --- | --- |
| 401 | `用户名或密码不正确` | 用户不存在 / 密码错 / 账号被禁用（不区分，防枚举） |
| 429 | `失败次数过多，请 N 分钟后再试` | 同一 `(username, ip)` 连续失败 5 次，锁 15 分钟 |

### `POST /api/auth/logout`

吊销当前请求携带的令牌。**响应** `{"ok": true}`。无令牌时也返回成功（幂等）。

### `GET /api/auth/me`

**响应** `{"username": "...", "role": "user" | "admin", "email": "..."}`

未登录 → `401 {"detail":"未登录"}`。

### `POST /api/auth/change-password`

**请求** `{"oldPassword": "...", "newPassword": "..."}`

**响应** `{"ok": true}`。旧密码错 → `400 {"detail":"原密码不正确"}`；新密码同样须 8–128 位且含字母与数字。

---

## 4. 简历生成

### `POST /api/generate-resume`

**请求** `ResumeGenerateRequest`（24 个字段，全部可选，见附录 A）。

关键字段：

| 字段 | 默认 | 说明 |
| --- | --- | --- |
| `templateId` | `""` | 提示词模板 ID；**匹配不到时静默回落到第 1 个模板**，不报错 |
| `enableRag` | `true` | 关闭或检索词为空时不查知识库 |
| `retrievalTopK` | `null` | 1–100；`null` 用知识库配置里的默认值 |
| `wordCount` | `800` | 300–2000，目标字数 |
| `userLlm` | `null` | BYOK：本次请求临时使用的模型配置，服务端不落库 |

**RAG 检索词**由后端拼装：`targetRole`、`applicationPosition`、`major`、`courses`、`skillsText`、`selfIntroduction` 以空格连接，全部为空则不检索。

**响应** `GeneratedResumeResponse`

```json
{
  "resumeData": {
    "personalInfo": { "name": "...", "university": "...", "avatar": "", "...": "..." },
    "education": [{ "id": 1, "school": "...", "degree": "...", "major": "...", "startDate": "...", "endDate": "..." }],
    "workExperience": [],
    "skills": [{ "id": 1, "skillName": "..." }],
    "projects": [],
    "honors": [],
    "summary": "..."
  },
  "meta": {
    "provider": "llm",
    "templateId": "campus-concise",
    "templateName": "简约校招版",
    "knowledgeHits": [{ "documentId": "...", "documentName": "...", "category": "...", "score": 0.83, "snippet": "命中片段前 120 字…" }],
    "fallbackReason": ""
  }
}
```

`meta.provider` 为 `llm` 表示大模型生成成功；`local-fallback` 表示降级为模板拼装，此时 `fallbackReason` 给出原因（如超时、JSON 解析失败、未配置）。**降级也是 200**，客户端应据 `meta.provider` 提示用户。

`meta.knowledgeHits` 按相关度降序，同一文档可能因多个分块命中而出现多次（`documentId` 不唯一）。`score` 的量纲随匹配算法不同（关键词匹配无上限，向量余弦为 0–1），仅用于同次结果内排序。`snippet`（可选，旧服务端不返回）为命中分块压缩空白后的前 120 字，超出以 `…` 结尾，纯文本。

**错误**：`400 {"detail":"No prompt templates available"}` —— `data/prompt-templates.json` 缺失或为空。

---

## 5. 导出 Word

### `POST /api/export-resume/docx`

请求体就是上一步的 `resumeData`（`GeneratedResumeData`），不含 `meta`。

**响应**：二进制流

| 头 | 值 |
| --- | --- |
| `Content-Type` | `application/vnd.openxmlformats-officedocument.wordprocessingml.document` |
| `Content-Disposition` | `attachment; filename="resume.docx"` |

失败 → `500 {"detail":"生成 Word 文件失败: <异常>"}`。

---

## 6. AI 对话（SSE）

### `POST /api/chat`

**请求**

```json
{
  "messages": [
    { "role": "system", "content": "你是简历顾问" },
    { "role": "user", "content": "帮我改一下项目描述" }
  ],
  "stream": true,
  "userLlm": { "apiUrl": "https://api.deepseek.com/chat/completions", "apiKey": "sk-...", "model": "deepseek-chat" }
}
```

| 字段 | 约束 |
| --- | --- |
| `messages` | 至少 1 条；`role` ∈ `system` / `user` / `assistant` |
| `stream` | 默认 `true`；`false` 时服务端取上游完整响应后一次性推送 |
| `userLlm` | 可选 BYOK，三项都必填且非空才生效；缺省回落服务端配置 |

**响应**：`text/event-stream`

| 头 | 值 |
| --- | --- |
| `Content-Type` | `text/event-stream` |
| `Cache-Control` | `no-cache` |
| `Connection` | `keep-alive` |
| `X-Accel-Buffering` | `no`（禁用 nginx 缓冲） |

**SSE 协议（自定义简化版，不是 OpenAI 原格式）**

- 每个事件以空行 `\n\n` 结束，只有 `data:` 字段。
- 正文分片直接作为 `data:` 的内容，**不含 JSON 包装**。
- 正文里若含换行，会被编码为同一事件内的多行 `data:`，客户端必须用 `\n` 拼接还原（这是最容易写错的地方）。
- 终止符恒为 `data: [DONE]\n\n`。

```
data: 这段
data: 经历建议
data: 改成

data: 量化表述。
data: [DONE]

```

**错误**

| 码 | detail | 触发 |
| --- | --- | --- |
| 502 | `服务端未配置模型接口,可在「我的」中改用自带 Key 模式` | 无 `userLlm` 且在线配置和环境均未配 `LLM_API_URL`/`LLM_API_KEY` |
| 401 | `API Key 无效或已过期` | 上游返回 401 |
| 400 | `上游 API 返回 400: <body>` | 上游拒绝请求 |
| 502 | `上游 LLM API 请求失败: <异常>` / `上游 LLM API 错误 <code>: <body>` | 连接失败或上游 5xx |
| 504 | `连接上游 LLM API 超时（120秒）` | 建连/首包超时 |
| 502 | `无法连接到上游 LLM API: <url>` | 建连异常 |

> 上游连接在**开始推流之前**就完成校验，所以上表错误都是真实 HTTP 状态码，不会出现"200 + 断流"。但**流中途**的上游超时或网络错误无法再改状态码，此时服务端直接补 `data: [DONE]` 收尾，客户端看到的是一次正常结束——需要自行靠内容长度判断是否被截断。

---

## 7. 简历档案

档案是**账号级**的简历快照，用于多版本保存与切换。匿名请求一律 401（与 `AUTH_MODE` 无关）——匿名客户端的档案存在浏览器 localStorage 里。

### `GET /api/profiles`

**响应**：`ProfileMeta[]`（不含 `data`），按更新时间倒序。

### `POST /api/profiles` → 201

**请求** `{"name": "投字节的版本", "remark": "偏技术", "data": { ...ProfileSnapshot }}`

`name` 1–50 位必填，`remark` ≤200 可空，`data` 是任意 JSON 对象（服务端不校验内部结构，原样存取）。

**响应** `ProfileDetail`（`ProfileMeta` + `data`）。

### `GET /api/profiles/{id}` / `PUT /api/profiles/{id}` / `DELETE /api/profiles/{id}`

- `GET` → `ProfileDetail`；不存在 → `404 {"detail":"Profile not found"}`
- `PUT` 请求 `{"name"?: ..., "remark"?: ..., "data"?: ...}`，只更新给出的字段；返回更新后的 `ProfileDetail`
- `DELETE` → `{"removed": true}`；不存在 → 404

**错误**

| 码 | detail |
| --- | --- |
| 401 | `简历档案需要登录后使用` |
| 400 | `档案数量已达上限(50 份),请先删除不需要的档案`（仅 `POST`） |
| 400 | `档案数据过大(超过 512KB),请精简内容或压缩头像后重试`（`POST`/`PUT`） |
| 404 | `Profile not found`（`GET`/`PUT`/`DELETE`） |

---

## 8. 知识库

写操作（`PUT`/`POST`/`DELETE`）在 `AUTH_MODE=required` 下仅限 admin。存储为 `data/kb.sqlite3`（SQLite WAL），旧版 `knowledge-base.json` 在首次启动时自动迁移。

### `GET /api/knowledge-base/config`

**响应** `KnowledgeBaseConfig`，默认值：

```json
{ "chunkSize": 300, "chunkOverlap": 50, "retrievalTopK": 5, "matchAlgorithm": "token-overlap", "embeddingProvider": "local" }
```

### `PUT /api/knowledge-base/config`（admin）

**请求** `KnowledgeBaseConfigUpdate`，全部必填：

| 字段 | 范围 |
| --- | --- |
| `chunkSize` | 50–2000 |
| `chunkOverlap` | 0–500（且需小于 `chunkSize`） |
| `retrievalTopK` | 1–100 |
| `matchAlgorithm` | `token-overlap` / `vector-cosine` / `hybrid-rrf`（倒数排名融合，向量不可用时回退关键词） |
| `embeddingProvider` | `local` |

**响应** 更新后的 `KnowledgeBaseConfig`。

### `GET /api/knowledge-base/documents`

**响应** `KnowledgeDocument[]`：`{id, name, category, content, createdAt}`。

### `POST /api/knowledge-base/documents` → 201（admin）

**请求** `{"name": "...", "category": "...", "content": "..."}`

| 字段 | 约束 |
| --- | --- |
| `name` | 1–200 必填 |
| `category` | ≤100，默认 `""` |
| `content` | 1–500000 必填 |

### `POST /api/knowledge-base/documents/upload` → 201（admin）

`multipart/form-data`，字段名固定为 `file`。

| 限制 | 值 |
| --- | --- |
| 大小 | ≤ 20 MB |
| 格式 | `.docx` / `.pdf` / `.txt` / `.md`（按扩展名判断，并校验魔数） |

`name` 取文件名去扩展名，`category` 固定写入 `文件上传`。

**错误**

| 码 | detail |
| --- | --- |
| 400 | `缺少文件名` / `不支持的文件格式，仅支持 .docx / .pdf / .txt / .md` / `文件大小超过 20MB 限制` / `文件内容为空` |
| 400 | `文件内容与 .docx 格式不符(文件可能已损坏或被改名)`（`.docx` 需 `PK\x03\x04`，`.pdf` 需 `%PDF-`） |
| 400 | `未能从文件中提取到文本内容` |
| 500 | `文件解析失败: <异常>` |

### `DELETE /api/knowledge-base/documents/{id}`（admin）

**响应** `{"removed": true}`；不存在 → `404 {"detail":"Document not found"}`。

---

## 9. 提示词模板

### `GET /api/prompt-templates`

**响应** `PromptTemplate[]`，读自 `data/prompt-templates.json`。内置 5 套：

| `id` | `name` | 适用场景 |
| --- | --- | --- |
| `campus-concise` | 简约校招版 | 通用校招与实习投递 |
| `business-professional` | 商务正式版 | 管培生、运营、市场、职能岗位 |
| `creative-highlight` | 创意亮点版 | 新媒体、设计、产品、内容策划 |
| `tech-rag` | 技术研发版 | 前端、后端、算法、测试、数据 |
| `graduate-research` | 升学科研版 | 保研、考研复试、科研助理 |

`systemPrompt` 是喂给大模型的完整提示词，运营者可改。

---

## 10. 模板市场（动态模板中心）

模板存于独立 SQLite `data/templates.sqlite3`（WAL），首次启动自动建库并导入种子：

- **内置模板**（`renderMode: "builtin"`）4 套：`202501`–`202504` → `templateA`–`templateD`。ID 与 `folderPath` **永久冻结**（存量用户的 `resumeSetting.currentTemplate` 保存的就是这些 ID）；Vue 组件随客户端版本发布。
- **云端模板**（`renderMode: "schema"`）3 套：`202601`（单栏）、`202602`（左右双栏）、`202603`（顶部通栏）。客户端通用渲染器 `SchemaRenderer` 只凭 `schemaConfig` 渲染，**新增/修改无需客户端发版**。
- 旧版 `data/templates.json` 仅作为一次性迁移来源：其中运营者自加的条目会被导入；内置模板若已被运营者从该文件移除，则导入为 `archived`。导入完成后该文件不再被读取。
- 种子与客户端离线兜底列表 `client/public/templates.json` 必须一致（`tests/test_template_market.py` 断言）。

### `GET /api/templates`（匿名）

| 查询参数 | 默认 | 约束 |
| --- | --- | --- |
| `category` | 空 = 全部 | `tech` / `campus` / `business` / `creative`，其他值 422 |
| `layout` | 空 = 全部 | `single-column` / `two-column` / `banner-header`，其他值 422 |
| `q` | `""` | ≤50 字；不区分大小写匹配名称/描述/标签/作者 |
| `sort` | `default` | `default`（按 `sortOrder` 升序）/ `popular`（按 `usageCount` 降序） |

**响应** `ResumeTemplate[]`，只含 `status === "published"`。旧客户端读取的 `id/name/description/folderPath/thumbnail/author/link` 字段全部保留、语义不变（云端模板的 `folderPath` 为 `""`，旧客户端会忽略之）。

```json
{
  "id": "202602",
  "name": "墨绿书卷 · 商务双栏",
  "description": "云端动态模板:左侧填充色侧栏 + 衬线字体……",
  "category": "business",
  "tags": ["双栏", "衬线", "云端"],
  "layout": "two-column",
  "renderMode": "schema",
  "folderPath": "",
  "schemaConfig": { "version": 1, "layout": "two-column", "palette": { "primary": "#1f5f4a", "...": "..." } },
  "thumbnail": "",
  "author": "运营精选",
  "link": "",
  "status": "published",
  "sortOrder": 60,
  "usageCount": 12,
  "createdAt": "2026-12-07T08:00:00+00:00",
  "updatedAt": "2026-12-07T08:00:00+00:00"
}
```

`thumbnail`：内置模板为组件目录下的相对文件名（如 `preview.jpg`）；云端模板为 `""`（客户端自动渲染微缩预览）、`http(s)` 地址或 `data:image/{png|jpeg|webp|gif};base64,…`。

### `POST /api/templates/{id}/use`（匿名）

无请求体。**响应** `TemplateUsageResponse`：`{"id": "202601", "usageCount": 13, "counted": true}`。

- 防刷：同一调用方（已登录按用户名，否则按 IP）对同一模板 **10 分钟内只计一次**，且每分钟最多计 **20 次**；超出时仍返回 200，`counted=false`，`usageCount` 为当前值。台账在进程内存，重启清零。
- 模板不存在或未上架 → `404 {"detail":"模板不存在或未上架"}`

### Schema 结构（`TemplateSchemaConfig`）

服务端严格校验：**未知字段拒绝**、枚举/范围/颜色格式校验、序列化后 **≤16KB**；省略的嵌套对象/字段由服务端补默认值后入库。字段定义见附录 A。

| 字段 | 取值 | 含义 |
| --- | --- | --- |
| `layout` | `single-column` / `two-column` / `banner-header` | 单栏 / 左右双栏 / 顶部通栏页眉 + 主栏与窄侧栏 |
| `palette` | `#RRGGBB` ×6 | 主色/副色/正文/弱化/背景/分割线；用户「应用此模板」时主副色写入其简历设置，之后可自由改 |
| `header.style` | `left` / `center` / `banner` | 页眉对齐或通栏色块 |
| `sectionTitle.style` | `bar` / `underline` / `pill` / `minimal` | 分区标题装饰 |
| `columns` | `sidebarWidth` 26–42（%）、`sidebarPosition`、`sidebarSections`、`sidebarTone` | 双栏/通栏布局的侧栏宽度、位置、承载分区、底色（`filled`/`tinted`/`plain`） |
| `typography` | `fontFamily` `sans`/`serif`/`rounded`/`mono`、`fontSize` 12–18、`lineHeight` 1.2–2.2 | 字体族固定随模板；字号为应用时的默认值 |
| `spacing` | `paragraph` 0–30、`section` 0–30、`pagePaddingX` 0–65、`pagePaddingY` 0–35 | 应用时写入用户简历设置的默认间距/页边距 |

### `GET /api/admin/templates`（admin）

**响应** `ResumeTemplate[]`：全部状态（`published` / `draft` / `archived`），按 `sortOrder` 升序，含 `usageCount`。

### `POST /api/admin/templates` → 201（admin）

**请求** `TemplateCreateRequest`（附录 A）→ **响应** `ResumeTemplate`。服务端生成 `id`（`tpl-` + 12 位十六进制）。

- `renderMode: "schema"`（默认）：必须带 `schemaConfig`；顶层 `layout` 以 `schemaConfig.layout` 为准；`folderPath` 置空。
- `renderMode: "builtin"`：必须带 `folderPath`（`^[A-Za-z0-9_-]+$`，指向客户端已内置的组件目录），不接受 `schemaConfig`。
- `link` 只接受 `http(s)`；`thumbnail` 约束同上。全库上限 200 套。

### `PUT /api/admin/templates/{id}`（admin）

**请求** `TemplateUpdateRequest`（部分更新，未提供的字段不变）→ **响应** 更新后的 `ResumeTemplate`。上架/下架/归档即改 `status`，调整排序即改 `sortOrder`。

- `renderMode`、`folderPath` 创建后不可改（请求模型中不存在这两个字段）。
- 云端模板改布局请改 `schemaConfig.layout`；单改顶层 `layout` → 400。内置模板不接受 `schemaConfig` → 400。

### `DELETE /api/admin/templates/{id}`（admin）

**响应** `{"ok": true}`。内置模板 → `400 {"detail":"内置模板随客户端发布且可能被存量用户使用,不可删除;如需隐藏请下架或归档"}`。

**错误（管理接口通用）**：`400` Schema/字段非法（`detail` 指明出错路径，如 `schemaConfig 非法:palette.primary — …`）/ `404 {"detail":"模板不存在"}` / `401 {"detail":"请先登录运营者账号"}` / `403 {"detail":"该操作仅限运营者账号"}`。鉴权先于请求体校验，匿名请求一律 401。增删改均写审计事件（见 §12）。

---

## 11. 模型服务配置（admin）

在线配置层优先于 `.env`，**保存即热生效**，无需重启。API Key 明文存本地 SQLite，接口永不回传明文。

### `GET /api/llm-config`

**响应** `LlmConfigResponse`

```json
{ "apiUrl": "https://api.deepseek.com/chat/completions", "model": "deepseek-chat", "hasKey": true, "keyMasked": "••••••••abcd", "source": "runtime" }
```

`source`：`runtime` = 来自在线配置，`env` = 回落 `.env`。`keyMasked` 规则：密钥长度 >8 时显示后 4 位，否则显示前 2 位。

### `PUT /api/llm-config`

**请求** `{"apiUrl": "https://...", "apiKey": "sk-...", "model": "deepseek-chat"}`

`apiUrl` 必填且须为 `http`/`https`（前端会先 `strip()`）；`model` 必填；`apiKey` 可留空（表示沿用已存的）。

**错误**：`400 {"detail":"API URL 须为 http(s) 地址"}` / `400 {"detail":"请填写模型名称"}`

### `DELETE /api/llm-config`

清除在线配置，回落 `.env`。**响应** 同 `GET`。

### `POST /api/llm-config/test`

**请求** `{"apiUrl"?: "...", "apiKey"?: "...", "model"?: "..."}` —— 三项都可省略，省略项依次取在线配置、`.env`。

**响应** `{"ok": true, "message": "连接成功（模型 deepseek-chat）", "latencyMs": 320}`

失败也是 200，`ok=false`，`message` 为原因：`API URL 或 API Key 未配置` / `连接超时（10 秒）` / `无法连接: <异常类名>` / `上游返回 <code>: <body 前 120 字>`。测试超时固定 10 秒。

**权限错误**：`401 {"detail":"请先登录运营者账号"}` / `403 {"detail":"模型服务配置仅限运营者账号"}`

---

## 12. 运营后台（admin）

### `GET /api/admin/users`

**响应** `AdminUser[]`：`{id, username, email, role, disabled, createdAt, activeTokens}`。

### `PATCH /api/admin/users/{id}/status`

**请求** `{"disabled": true}` → **响应** 更新后的 `AdminUser[]`（全量列表）。禁用即时生效（令牌解析层拒绝）。

**错误**：`400 {"detail":"不能禁用自己的账号"}` / `404 {"detail":"用户不存在"}`

### `POST /api/admin/users/{id}/reset-password`

**请求** `{"newPassword": "..."}`（8–128 位，含字母与数字）→ **响应** `{"ok": true}`；不存在 → 404。

### `GET /api/admin/stats`

**响应** `AdminStats`

```json
{
  "last30Days": { "generate": 120, "chat": 88, "login": 40, "userTotal": 12, "userDisabled": 1 },
  "generateProviders": { "llm": 100, "local-fallback": 20 },
  "generateDaily14d": [{ "day": "2026-11-17", "count": 9 }],
  "topUsers": [{ "username": "student01", "events": 31 }]
}
```

`last30Days` 的键是事件类型（见下），`userTotal` / `userDisabled` 由用户表实时补齐。

### `GET /api/admin/events`

| 查询参数 | 默认 | 约束 |
| --- | --- | --- |
| `limit` | 100 | 钳制到 1–500 |
| `offset` | 0 | ≥0 |
| `type` | `""` | 空 = 不过滤 |

**响应** `AdminEvent[]`：`{id, at, userId, username, type, detail}`，按 `id` 倒序。

**事件类型全集**

| `type` | `detail` 内容 | 触发点 |
| --- | --- | --- |
| `register` | — | 注册成功 |
| `login` | — | 登录成功 |
| `password_change` | `self` | 用户自助改密 |
| `generate` | `llm` / `local-fallback` | 生成简历 |
| `export_docx` | — | 导出 Word |
| `chat` | — | 对话 |
| `llm_config_update` | 模型名 | 保存在线模型配置 |
| `llm_config_reset` | — | 清除在线配置 |
| `user_disabled` / `user_enabled` | 目标用户名 | 后台启停用户 |
| `password_reset` | 目标用户名 | 后台重置密码 |
| `template_create` | `<id> <名称>` | 后台新建模板 |
| `template_update` | `<id> <名称> → <状态>` | 后台编辑/上下架模板 |
| `template_delete` | `<id> <名称>` | 后台删除模板 |

**权限错误**：`401 {"detail":"请先登录运营者账号"}` / `403 {"detail":"该操作仅限运营者账号"}`

---

## 13. 静态托管与 SPA 回退

服务端可选地托管前端构建产物，实现单端口部署（不需要 nginx / Node）。

**产物目录探测顺序**（取第一个含 `index.html` 的）：`STATIC_DIR` 环境变量 → `<包根>/static` → `<包根>/../client/dist`。

| 路由 | 行为 |
| --- | --- |
| `GET /` | 有静态目录 → 返回 `index.html`；否则 `{"message":"AI Resume Backend is running","docs":"/docs"}` |
| `GET /{full_path:path}` | 见下表 |

`/{full_path:path}` 的判定顺序：

1. 无静态目录 → `404 {"detail":"前端静态资源未部署(未找到 index.html)"}`
2. 路径以 `api/` 开头 → `404`（避免吞掉未匹配的 API 路径）
3. 含 `..` 或以 `/`、`\` 开头 → `404`（目录穿越防护）
4. 命中静态目录内的真实文件 → 返回该文件
5. 末段带扩展名（如 `.js`、`.png`）但文件不存在 → `404`（静态资源缺失不应回退成 HTML）
6. 其余 → 返回 `index.html`（history 路由刷新不 404）

两条路由都不出现在 `/docs` 的 schema 里。

---

## 14. JD 体检与改写

`POST /api/v1/resume/diagnose` 接收 ResumeDiagnoseRequest，返回 ResumeDiagnoseResponse。JD 长度 20–12000，关键词覆盖、量化密度、分区完整和描述规范分别占 50、20、15、15 分。coverageRate 取值 0–1。关闭模型或调用失败时返回 rule-only。

`POST /api/v1/resume/tailor` 接收 ResumeTailorRequest，返回 ResumeTailorResponse。按 section 和 itemId 定位字段，技能按行分隔。新增数字或技术词标记 needs_confirmation。无模型时返回 local-fallback，两条接口均为 200，鉴权和限流同简历生成。

## 15. 模拟面试

仅登录用户可访问自己的记录，最多 50 场，超限返回 409。创建、回答和结束均限流。POST `/api/v1/interviews` 提交 InterviewCreateRequest（JD 10–12000 字，简历或单段经历必填，3–10 题），201 返回 InterviewSessionDetail。GET 集合返回 InterviewSessionMeta[]，GET 单条返回含全部轮次的详情，DELETE 成功返回 204。不存在或非本人返回 404。

POST 子路径 `/turns` 提交 InterviewTurnRequest（1–8000 字）。SSE 按顺序发送 decision（action 为 follow_up、next_topic 或 wrap_up，topicIndex 从 0 起，followUpDepth 最多 2，briefNote 描述判定）、delta（text）和 done（turnId、status、currentTopicIndex）。收到 done 后可重新读取断点。wrap_up 后只可结束，POST `/finish` 提交 InterviewFinishRequest，返回 InterviewReport，重复结束返回已有报告。无模型时使用本地问题及五维评分。

## 附录 A 数据模型

以 TypeScript 书写，字段名与后端 Pydantic 模型完全一致（后端用驼峰，不转下划线）。约束写在注释里。

```ts
// ============ 通用 ============

interface AuthResponse {
  token: string;
  expiresAt: string;        // ISO 8601
  username: string;
  role: "user" | "admin";
}

interface AuthMeResponse { username: string; role: "user" | "admin"; email: string }

interface HealthResponse {
  ok: boolean;
  now: string;
  provider: "llm-configured" | "local-fallback";
  embedding: string;        // ready | loading | unavailable: <原因> | not-installed
  auth: string;             // enabled | disabled（仅反映 ACCESS_CODE）
}

// ============ 生成简历 ============

interface UserLlmConfig {
  apiUrl: string;           // <=512
  apiKey: string;           // 1..512
  model: string;            // 1..128
}

interface StudentEducationInput {
  school: string; degree: string; major: string; startDate: string; endDate: string;
}

interface StudentWorkInput {
  company: string; position: string; startDate: string; endDate: string; description: string;
}

interface StudentProjectInput {
  projectName: string; role: string; startDate: string; endDate: string;
  briefIntroduction: string; description: string;
}

interface ResumeGenerateRequest {
  // 基本信息（全为可选字符串，默认 ""）
  name: string; gender: string; age: string; phone: string; email: string;
  website: string; school: string; major: string; degree: string;
  politicalStatus: string;
  // 求职意向
  applicationPosition: string; targetRole: string; targetIndustry: string; ranking: string;
  // 长文本（带长度上限）
  courses: string;          // <=5000
  skillsText: string;       // <=5000
  honorsText: string;       // <=5000
  interests: string;        // <=2000
  selfIntroduction: string; // <=10000
  // 生成配置
  templateId: string;       // "" -> 回落第 1 个模板
  enableRag: boolean;       // 默认 true
  retrievalTopK?: number | null; // 1..100
  wordCount: number;        // 300..2000，默认 800
  // 结构化经历
  educationExperiences: StudentEducationInput[];
  workExperiences: StudentWorkInput[];
  projectExperiences: StudentProjectInput[];
  // BYOK
  userLlm?: UserLlmConfig | null;
}

// 输出侧模型：所有字符串字段接受显式 null（后端统一转空串），但 id 必须为整数
interface PersonalInfo {
  name: string; gender: string; phone: string; email: string; university: string;
  politicalStatus: string; website: string; avatar: string; major: string;
  applicationPosition: string; age: string;
}

interface EducationItem {
  id: number; school: string; degree: string; major: string; startDate: string; endDate: string;
}

interface WorkExperienceItem {
  id: number; company: string; position: string; startDate: string; endDate: string; description: string;
}

interface SkillItem { id: number; skillName: string }

interface ProjectItem {
  id: number; projectName: string; role: string; startDate: string; endDate: string;
  briefIntroduction: string; description: string;
}

interface HonorItem { id: number; honorName: string; date: string; description: string }

interface GeneratedResumeData {
  personalInfo: PersonalInfo;
  education: EducationItem[];
  workExperience: WorkExperienceItem[];
  skills: SkillItem[];
  projects: ProjectItem[];
  honors: HonorItem[];
  summary: string;
}

interface KnowledgeHit {
  documentId: string; documentName: string; category: string; score: number;
  snippet?: string | null;  // 命中分块前 120 字摘录
}

interface GeneratedResumeMeta {
  provider: "llm" | "local-fallback";
  templateId: string;
  templateName: string;
  knowledgeHits: KnowledgeHit[];
  fallbackReason: string;   // 仅降级时非空
}

interface GeneratedResumeResponse {
  resumeData: GeneratedResumeData;
  meta: GeneratedResumeMeta;
}

// ============ 对话 ============

interface ChatMessage { role: "system" | "user" | "assistant"; content: string }

interface ChatRequest {
  messages: ChatMessage[];  // 至少 1 条
  stream?: boolean;         // 默认 true
  userLlm?: UserLlmConfig;
}

// ============ 档案 ============

interface ProfileMeta {
  id: string; name: string; remark: string; createdAt: string; updatedAt: string;
}

interface ProfileDetail extends ProfileMeta { data: unknown }  // 服务端原样存取

// ============ 知识库 ============

interface KnowledgeBaseConfig {
  chunkSize: number; chunkOverlap: number; retrievalTopK: number;
  matchAlgorithm: string; embeddingProvider: string;
}

interface KnowledgeBaseConfigUpdate {
  chunkSize: number;        // 50..2000
  chunkOverlap: number;     // 0..500
  retrievalTopK: number;    // 1..100
  matchAlgorithm: "token-overlap" | "vector-cosine" | "hybrid-rrf";
  embeddingProvider: "local";
}

interface KnowledgeDocument {
  id: string; name: string; category: string; content: string; createdAt: string;
}

// ============ 模板 ============

interface PromptTemplate {
  id: string; name: string; style: string; targetAudience: string;
  description: string; systemPrompt: string;
}

// ============ 模板市场 ============

type TemplateCategory = "tech" | "campus" | "business" | "creative";
type TemplateLayout = "single-column" | "two-column" | "banner-header";
type SectionKey = "personalInfo" | "education" | "projects" | "workExperience" | "skills" | "honors" | "summary";

interface ResumeTemplate {
  id: string; name: string; description: string;
  category: TemplateCategory;
  tags: string[];
  layout: TemplateLayout;
  renderMode: "builtin" | "schema";
  folderPath: string;                          // builtin: 客户端组件目录; schema: ""
  schemaConfig: TemplateSchemaConfig | null;   // 仅 schema
  thumbnail: string; author: string; link: string;
  status: "published" | "draft" | "archived";
  sortOrder: number; usageCount: number;
  createdAt: string; updatedAt: string;
}

interface TemplateSchemaConfig {
  version: 1;
  layout: TemplateLayout;
  palette: TemplateSchemaPalette;
  header: TemplateSchemaHeader;                // 省略时取默认
  sectionTitle: TemplateSchemaSectionTitle;
  columns: TemplateSchemaColumns;
  typography: TemplateSchemaTypography;
  spacing: TemplateSchemaSpacing;
}

interface TemplateSchemaPalette {              // 全部为 #RRGGBB
  primary: string; secondary: string;
  text: string;        // 默认 #333333
  muted: string;       // 默认 #6b7280
  background: string;  // 默认 #ffffff
  divider: string;     // 默认 #e5e7eb
}

interface TemplateSchemaHeader {
  style: "left" | "center" | "banner";           // 默认 left
  showAvatar: boolean;                           // 默认 true
  avatarShape: "circle" | "rounded" | "square";  // 默认 circle
}

interface TemplateSchemaSectionTitle { style: "bar" | "underline" | "pill" | "minimal" }

interface TemplateSchemaColumns {
  sidebarWidth: number;               // 26..42(%),默认 32
  sidebarPosition: "left" | "right";  // 默认 left
  sidebarSections: SectionKey[];      // 不可重复,≤7
  sidebarTone: "filled" | "tinted" | "plain";
}

interface TemplateSchemaTypography {
  fontFamily: "sans" | "serif" | "rounded" | "mono";
  fontSize: number;    // 12..18
  lineHeight: number;  // 1.2..2.2
}

interface TemplateSchemaSpacing {
  paragraph: number;     // 0..30
  section: number;       // 0..30
  pagePaddingX: number;  // 0..65
  pagePaddingY: number;  // 0..35
}

interface TemplateCreateRequest {
  name: string;                    // 1..40
  description?: string;            // ≤200
  category?: TemplateCategory;     // 默认 campus
  tags?: string[];                 // ≤8 个,单个 ≤16 字,自动去空去重
  layout?: TemplateLayout;         // schema 模式下被 schemaConfig.layout 覆盖
  renderMode?: "builtin" | "schema";  // 默认 schema
  folderPath?: string;             // builtin 必填,^[A-Za-z0-9_-]*$
  schemaConfig?: object | null;    // schema 必填,按 TemplateSchemaConfig 校验,≤16KB
  thumbnail?: string;              // ≤300000 字符
  author?: string;                 // ≤40
  link?: string;                   // http(s),≤300
  status?: "published" | "draft" | "archived";  // 默认 draft
  sortOrder?: number;              // 0..100000,默认 100
}

interface TemplateUpdateRequest {  // 全部可选;renderMode/folderPath 不可改
  name?: string; description?: string; category?: TemplateCategory;
  tags?: string[]; layout?: TemplateLayout; schemaConfig?: object | null;
  thumbnail?: string; author?: string; link?: string;
  status?: "published" | "draft" | "archived"; sortOrder?: number;
}

interface TemplateUsageResponse { id: string; usageCount: number; counted: boolean }

// ============ 模型服务配置 ============

interface LlmConfigResponse {
  apiUrl: string; model: string; hasKey: boolean;
  keyMasked: string; source: "env" | "runtime";
}

interface LlmTestResult { ok: boolean; message: string; latencyMs: number }

// ============ 运营后台 ============

interface AdminUser {
  id: number; username: string; email: string;
  role: "user" | "admin"; disabled: boolean;
  createdAt: string; activeTokens: number;
}

interface AdminStats {
  last30Days: Record<string, number>;
  generateProviders: Record<string, number>;
  generateDaily14d: Array<{ day: string; count: number }>;
  topUsers: Array<{ username: string; events: number }>;
}

interface AdminEvent {
  id: number; at: string; userId: number | null;
  username: string; type: string; detail: string;
}
```

---

```ts
interface ResumeDiagnoseRequest {
  resumeData: GeneratedResumeData;
  jobDescription: string;
  targetRole?: string;
  enableLlm?: boolean;
  userLlm?: UserLlmConfig | null;
}
interface AtsKeywordSummary {
  matchedKeywords: (string)[];
  missingKeywords: (string)[];
  coverageRate: number;
}
interface AtsRuleCheck {
  code: string;
  label: string;
  status: 'pass' | 'warn' | 'fail';
  detail: string;
}
interface JdEvidenceItem {
  jdRequirement: string;
  matchedQuote: string;
  section: string;
  matchLevel: 'strong' | 'partial' | 'missing';
  gapAdvice: string;
}
interface DiagnoseMeta {
  provider: 'llm' | 'rule-only';
  fallbackReason: string;
  latencyMs: number;
}
interface ResumeDiagnoseResponse {
  atsScore: number;
  keywordSummary: AtsKeywordSummary;
  ruleChecks: (AtsRuleCheck)[];
  evidenceMappings: (JdEvidenceItem)[];
  overallAdvice: string;
  meta: DiagnoseMeta;
}
interface ResumeTailorRequest {
  resumeData: GeneratedResumeData;
  jobDescription: string;
  focusSections?: ('summary' | 'workExperience' | 'projects' | 'skills')[];
  missingKeywords?: (string)[];
  enableRag?: boolean;
  userLlm?: UserLlmConfig | null;
}
interface ResumeDiffItem {
  id: string;
  section: 'summary' | 'workExperience' | 'projects' | 'skills';
  itemId: number | null;
  field: string;
  label: string;
  before: string;
  after: string;
  reason: string;
  factCheckStatus: 'verified' | 'needs_confirmation';
  warnings: (string)[];
}
interface TailorMeta {
  provider: 'llm' | 'local-fallback';
  fallbackReason: string;
  knowledgeHits: (KnowledgeHit)[];
  latencyMs: number;
}
interface ResumeTailorResponse {
  diffs: (ResumeDiffItem)[];
  meta: TailorMeta;
}
```

```ts
interface InterviewCreateRequest {
  title?: string;
  jobDescription: string;
  resumeData?: GeneratedResumeData | null;
  focusExperience?: string;
  style?: 'gentle' | 'technical' | 'stress' | 'hr';
  maxQuestions?: number;
  enableRag?: boolean;
  userLlm?: UserLlmConfig | null;
}
interface InterviewTurnRequest {
  answer: string;
  userLlm?: UserLlmConfig | null;
}
interface InterviewFinishRequest {
  userLlm?: UserLlmConfig | null;
}
interface InterviewTopicPlan {
  topic: string;
  question: string;
}
interface InterviewTurn {
  id: string;
  role: 'assistant' | 'user';
  content: string;
  topicIndex: number;
  followUpDepth: number;
  action: 'follow_up' | 'next_topic' | 'wrap_up' | 'answer';
}
interface RubricDimensionScore {
  key: 'technical_depth' | 'project_authenticity' | 'star_clarity' | 'jd_alignment' | 'adaptability';
  name: string;
  score: number;
  comment: string;
}
interface InterviewTurnReview {
  question: string;
  answerSummary: string;
  score: number;
  improvedAnswerHint: string;
}
interface InterviewReport {
  overallScore: number;
  recommendation: 'strong_hire' | 'hire' | 'borderline' | 'no_hire';
  dimensions: (RubricDimensionScore)[];
  strengths: (string)[];
  weaknesses: (string)[];
  turnReviews: (InterviewTurnReview)[];
  resumeFeedbackSuggestions: (string)[];
  provider: 'llm' | 'local-fallback';
}
interface InterviewSessionMeta {
  id: string;
  title: string;
  style: 'gentle' | 'technical' | 'stress' | 'hr';
  status: 'in_progress' | 'completed';
  currentTopicIndex: number;
  maxQuestions: number;
  createdAt: string;
  updatedAt: string;
}
interface InterviewSessionDetail extends InterviewSessionMeta {
  plan: (InterviewTopicPlan)[];
  turns: (InterviewTurn)[];
  knowledgeHits: (KnowledgeHit)[];
  report: InterviewReport | null;
}
```

## 附录 B 客户端接入要点

现有前端（`client/src`）的实现约定，新客户端照抄即可少踩坑。

### B.1 请求层

`client/src/api/agentAPI.ts`：

- `baseURL` 在请求拦截器里动态拼成 `${getServerBase()}/api` —— 服务端地址是运行时可配的（C/S 版可指向远端），不写死。
- 拦截器统一注入 `Authorization: Bearer <token>`，令牌取自 localStorage。
- 超时 **60 秒**。
- 响应拦截器把错误规范化为 `ApiError { code, message }`，`message` 优先用后端 `detail`，否则按状态码映射：401「未登录或登录已过期，请重新登录」/ 403「没有访问权限」/ 404「请求的资源不存在」/ 409「用户名已被注册」/ 413「上传文件过大(上限 20MB)」/ 422「输入格式不符合要求」/ 429「请求过于频繁，请稍后再试」/ 500「服务器内部错误，请稍后重试」/ 502「后端服务不可用或 LLM 未配置」/ 504「请求超时，请稍后重试」。
- 401 且有令牌时清会话并跳登录页（1 秒内不重复弹窗）。

### B.2 SSE 解析

`client/src/worker/aiWorker.ts`（跑在 Web Worker 里，因为工作线程读不到 localStorage，令牌由主线程随任务下发）：

- 用 `fetch` 而非 axios，超时 **125 秒**（后端上游 120 秒 + 5 秒余量），用 `AbortController` 实现。
- 按空行切事件，事件内多行 `data:` 用 `\n` 拼接——**不要**简单累加，否则回复里的换行全丢。
- 遇到 `data: [DONE]` 结束，不再追加内容。
- 网络/超时错误都以 `error` 标记回报主线程，绝不让 UI 悬挂。

### B.3 模板列表

`client/src/utils/getTemplates.ts`：先请求 `GET /api/templates`（成功后写入本地缓存 `localStorage["templates.cache.v1"]`）；为空或不可达时依次回退到本地缓存、随客户端打包的 `/templates.json`（离线桌面端可用，内含 3 套云端种子模板）。旧格式条目缺 `renderMode` 时按 `builtin` 处理。

- `renderMode: "builtin"` → 按 `folderPath` 加载 `src/template/<folderPath>/index.vue`；客户端没有该组件时该条目不显示。
- `renderMode: "schema"` → `src/template/SchemaRenderer.vue` 按 `schemaConfig` 渲染，预览与 PDF 导出共用同一组件。
- 「应用此模板」时调用 `POST /api/templates/{id}/use`（失败静默）；云端模板会把其主副色/字号/间距写入用户简历设置。

### B.4 前端路由与接口映射

| 路由 | 名称 | 主要接口 |
| --- | --- | --- |
| `/` | 简历制作 | `generate-resume`、`export-resume/docx`、`profiles*` |
| `/template` | 模板市场 | `templates`、`templates/{id}/use` |
| `/agent` | 智能体工作台 | `chat`（SSE） |
| `/setting` | 网站配置 | `health`、本地服务端地址设置 |
| `/me` | 我的 | `auth/*`、`profiles*`、`llm-config*`（BYOK 本地存储） |
| `/admin` | 运营后台 | `admin/*`（含 `admin/templates*`）、`llm-config*`、`knowledge-base/*` |
| `/aiDeep` | AI 深度交流 | `chat`（SSE） |
| `/auth` | 注册/登录 | `auth/register`、`auth/login` |

---

## 附录 C 限额与超时

| 项 | 值 | 位置 |
| --- | --- | --- |
| 单文件上传 | 20 MB | `routes/knowledge_base.py` |
| 允许的上传格式 | `.docx` `.pdf` `.txt` `.md` | 同上 |
| 知识库单文档正文 | 500,000 字符 | `schemas.py` |
| 每用户档案数 | 50 | `services/profile_store.py` |
| 单份档案数据 | 512 KB | 同上 |
| 生成简历上游超时 | 55 秒 | `config.py` `llm_timeout` |
| 对话上游超时 | 120 秒（建连 10 秒） | `config.py` `chat_timeout` |
| 模型配置连通性测试 | 10 秒 | `routes/llm_config.py` |
| 限流窗口 | 60 秒 / 30 次 | `config.py` `rate_limit_per_minute` |
| 令牌有效期 | 7 天滑动 | `config.py` `token_ttl_days` |
| 登录失败锁定 | 5 次 / 15 分钟 | `config.py` `lockout_threshold` / `lockout_minutes` |
| 审计事件默认返回 | 100 条（上限 500） | `routes/admin.py` |
| 模板 `schemaConfig` | 16 KB | `services/template_market_store.py` |
| 模板总数 | 200 套 | 同上 |
| 模板使用计数去重 | 同一调用方同一模板 10 分钟 1 次；每分钟 ≤20 次 | `routes/templates.py` `UsageGuard` |

环境变量的完整清单与部署侧含义见 [OPS.md §6.2](OPS.md)。
