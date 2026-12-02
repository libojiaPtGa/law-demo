# 律衡 · 法律知识库问答（AI RAG 结课作业）

本地运行的法律领域 RAG 问答系统：登录后上传 PDF / 图片 / 文字 / 音频构建私有知识库，AI 依据知识库回答；回答前做法律领域守卫，全过程有安全审核与审计留痕。前端为深色开场的工业极简界面（深色侧边栏 + 浅灰内容区 + 单一强调色），适合课堂展示。

**技术栈**：Python 3.12 · FastAPI · SQLite · numpy 余弦检索 · Vue 3（全局构建）· axios · 零前端构建步骤

**演示账号**：`liptga / 123456`

---

## 功能一览

| 模块 | 能力 |
| --- | --- |
| 登录 | 固定账号；同 IP+用户名 5 次/10 分钟锁定；token 12 小时有效 |
| RAG 管理 | 拖拽/点选上传（PDF、图片、txt/md、音频）或粘贴文字入库；模型通道切换与连通性测试；重建索引；安全审计日志 |
| 开始对话 | 基于知识库的法律问答，引用编号可回溯原文片段；非法律问题拒答；提示词注入拦截；模型不可用时降级离线检索 |
| 已上传内容 | 文档列表、片段预览、原文件鉴权下载、两段确认删除 |
| 法律知识导航 | 权威法规库 / 学术与书籍 / 常用法典导读三组真实站点外链（新标签页打开） |
| 视觉 | 深炭灰侧边栏 + 浅灰内容区 + 单一强调色 #2563EB；登录后以「法」字墙实景为背景（低饱和遮罩保证可读性）；右下角常驻角色，未登录时气泡提示「赶紧去登录」；衬线标题 / 无衬线正文 / 等宽数字三层字体；无渐变、无投影、无 emoji |

---

## 界面预览

截图存放在 `docs/screens/`（1440×900，Edge 无头模式实拍）：

| 页面 | 文件 |
| --- | --- |
| 开场 / 登录 | [01-opening.png](docs/screens/01-opening.png) · [02-login.png](docs/screens/02-login.png) |
| 概览 | [03-home.png](docs/screens/03-home.png) |
| RAG 管理 | [04-rag.png](docs/screens/04-rag.png) |
| 开始对话 | [05-chat.png](docs/screens/05-chat.png) · [08-chat-answer.png](docs/screens/08-chat-answer.png) · [09-chat-cites.png](docs/screens/09-chat-cites.png) |
| 已上传内容 | [06-docs.png](docs/screens/06-docs.png) |
| 法律知识导航 | [07-nav.png](docs/screens/07-nav.png) |

---

## 快速开始

```powershell
# 1) 安装依赖（首次，Python 3.12 已验证）
pip install -r backend/requirements.txt

# 2) 可选：配置模型通道（不配置也能跑，自动降级离线哈希检索）
copy backend\.env.example backend\.env

# 3) 启动（项目根目录）
python run.py
```

浏览器打开 **http://127.0.0.1:8000**，用 `liptga / 123456` 登录。

> `run.py` 只有一行 `uvicorn.run("backend.app.main:app", host="127.0.0.1", port=8000)`；端口被占用时先 `netstat -ano | findstr :8000` 找到 PID，再 `taskkill /PID <pid> /F`。

---

## 项目结构

```
law_project/
├── run.py                       # 启动入口（uvicorn.run → backend.app.main:app）
├── README.md
├── backend/
│   ├── requirements.txt
│   ├── .env.example             # 模型通道配置模板（复制为 .env）
│   ├── smoke_test.py            # 42 项接口断言：可执行的功能规格书
│   ├── data/                    # 运行时生成（勿提交）：law_rag.db、uploads/、.secret
│   └── app/                     # 应用包
│       ├── main.py              # 装配：生命周期 / CORS / 安全头 / 异常处理器 / 路由 / 静态托管
│       ├── deps.py              # 路由依赖：客户端 IP、Bearer token 登录校验
│       ├── schemas.py           # 请求模型（Pydantic 长度约束）
│       ├── core/                # ▸ 基础设施层（与业务无关）
│       │   ├── config.py        #   配置、四通道注册表 PROVIDERS、路径与阈值
│       │   ├── db.py            #   SQLite：documents / chunks / kv / audit 四张表
│       │   ├── security.py      #   token 签名、限流器、上传白名单+魔数、注入正则
│       │   └── response.py      #   统一响应 ok() / fail() 与业务码映射
│       ├── services/            # ▸ 业务层（一个业务一个文件）
│       │   ├── auth_service.py      # 登录、锁定、审计
│       │   ├── document_service.py  # 上传校验、解析、入库、删除、重建
│       │   ├── chat_service.py      # 问答编排：限流→注入→检索→守卫→生成→审计
│       │   ├── settings_service.py  # 模型通道读写/切换/测试、统计
│       │   └── errors.py            # ServiceError（唯一业务异常出口）
│       ├── routers/             # ▸ 接口层（只做 HTTP 协议转换）
│       │   ├── auth.py  content.py  chat.py  settings.py  security.py
│       └── rag/                 # ▸ 检索能力层（不依赖 FastAPI）
│           ├── ingest.py        #   文件→文字：PDF / 图片 OCR / 音频转写 / 文本
│           ├── embedder.py      #   文字→向量：云端 / Ollama / 离线哈希三级
│           ├── store.py         #   切块、向量存取、余弦检索、重建索引
│           ├── llm.py           #   生成回答（system prompt 在此）+ 连通性测试
│           ├── guard.py         #   法律领域守卫（关键词 + 离题词 + 相似度）
│           └── netgate.py       #   连接熔断（30 秒内快速失败）
└── static/                      # 前端（FastAPI 直接托管在根路径）
    ├── index.html               # Vue 模板：开场 / 登录 / 主页 / 四大视图
    ├── css/style.css            # 设计令牌、组件样式、开场动画、响应式
    ├── js/main.js               # 接口层 api + Vue 应用（data/computed/watch/methods）
    └── vendor/                  # vue.global.prod.js / axios.min.js（离线可用）
```

### 分层与依赖方向

```
routers（接口层） ──► services（业务层） ──► rag / core（能力层 / 基础设施层）
      │                    │                      │
   HTTP 适配           流程编排、审计        纯函数与基础设施，不 import 上层
```

| 层 | 目录 | 职责 | 不该出现的东西 |
| --- | --- | --- | --- |
| 接口层 | `app/routers/` | 收参数、鉴权、调服务、`return ok(...)` | 业务判断、SQL、模型调用 |
| 业务层 | `app/services/` | 限流、审计、流程控制、抛 `ServiceError` | `fastapi` 的 Response、SQL 拼接 |
| 基础设施层 | `app/core/` | 配置、数据库、安全基元、响应封装 | 任何业务概念 |
| 能力层 | `app/rag/` | 解析、切块、向量、检索、生成、守卫 | `fastapi` 依赖（可独立测试） |
| 装配层 | `app/main.py` | 生命周期、中间件、异常映射、路由注册、静态托管 | 业务逻辑 |

### 三条请求链路（读代码时按这个顺序跟）

| 链路 | 文件顺序 | 关键点 |
| --- | --- | --- |
| 登录 | `routers/auth.py` → `services/auth_service.py` → `core/security.py` | 限流键 `IP:用户名`；token 为 HMAC 签名；`deps.current_user` 反解用户名 |
| 上传入库 | `routers/content.py` → `services/document_service.py` → `rag/ingest.py` → `rag/store.py` → `rag/embedder.py` | 白名单+魔数+大小 → 解析文字 → 切块 500/重叠 80 → 向量入 `chunks` 表 |
| 提问回答 | `routers/chat.py` → `services/chat_service.py` → `rag/store.py`(search) → `rag/guard.py` → `rag/llm.py` | 注入筛查 → 检索 top_k=4 → 法律守卫 → 生成，失败降级 `_fallback_answer` |

### 快速读懂源码的四步路线

1. **先跑再读**：`python run.py` 启动，另一个终端跑 `python backend/smoke_test.py`，42 条断言就是功能清单，读代码时逐条对照；
2. **读入口**：`run.py` → `app/main.py`（装配）→ `app/core/config.py`（所有旋钮：分块大小、top_k、阈值、四通道）；
3. **跟三条链路**（上表），每条只盯 3~5 个文件，遇到校验/拦截就回 `smoke_test.py` 找对应断言；
4. **回头读基础设施**：`core/db.py`（表字段）、`core/response.py`（统一格式）、`core/security.py`（限流/魔数/注入），最后读 `rag/store.py` 的 `search` 与 `rag/embedder.py` 的三级降级。

判断层次是否守规矩，只看一行：**`rag/` 和 `core/` 里出现 `fastapi` 就是越界**。

---

## 模型连接（可选，四通道）

复制 `backend/.env.example` 为 `backend/.env` 后按需填写；界面「RAG 管理 → 模型连接」也能随时切换并「测试连接」。

**① 本地 Ollama**

```ini
MODEL_PROVIDER=local
OLLAMA_BASE_URL=http://127.0.0.1:11434
OLLAMA_CHAT_MODEL=qwen2.5:7b
OLLAMA_EMBED_MODEL=nomic-embed-text
```

```bash
ollama pull qwen2.5:7b
ollama pull nomic-embed-text
```

**② DeepSeek**（官方无 embeddings 接口，嵌入通道由 `EMBED_PROVIDER` 单独指定）

```ini
MODEL_PROVIDER=deepseek
DEEPSEEK_API_KEY=sk-你的密钥
DEEPSEEK_CHAT_MODEL=deepseek-chat
```

**③ 千问 DashScope（OpenAI 兼容模式）**

```ini
MODEL_PROVIDER=qwen
QWEN_API_KEY=sk-你的密钥          # 或 DASHSCOPE_API_KEY，二者等价
QWEN_CHAT_MODEL=qwen-plus
QWEN_EMBED_MODEL=text-embedding-v3
```

**④ 自定义 OpenAI 兼容（如硅基流动）**

```ini
MODEL_PROVIDER=cloud
CLOUD_BASE_URL=https://api.siliconflow.cn/v1
CLOUD_API_KEY=sk-你的密钥
CLOUD_CHAT_MODEL=deepseek-ai/DeepSeek-V3
CLOUD_EMBED_MODEL=BAAI/bge-m3
```

**API Key 读取优先级**：进程环境变量 > `backend/.env` > 代码默认值（已实测：环境变量 `QWEN_API_KEY=from_env`、`.env` 里 `QWEN_API_KEY=from_file` 时程序读到 `from_env`）。

**嵌入通道**：`EMBED_PROVIDER` 留空自动选择——对话通道有嵌入模型则沿用；否则千问（配了 Key 时）；否则本地 Ollama。切换嵌入模型后点「重建索引」统一向量签名。

**离线降级**：任何通道不可用（未配 Key、服务未启动、网络失败）都会自动降级为离线哈希检索（512 维，中文单字+二元组），系统始终可用；恢复后点「重建索引」统一向量。

---

## 环境变量速查

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `MODEL_PROVIDER` | `local` | 对话通道：`local` / `deepseek` / `qwen` / `cloud` |
| `EMBED_PROVIDER` | 空（自动） | 嵌入通道，四通道任意一个 |
| `DEEPSEEK_API_KEY` / `DEEPSEEK_BASE_URL` / `DEEPSEEK_CHAT_MODEL` | — / `https://api.deepseek.com/v1` / `deepseek-chat` | DeepSeek 通道 |
| `QWEN_API_KEY`（或 `DASHSCOPE_API_KEY`）/ `QWEN_BASE_URL` / `QWEN_CHAT_MODEL` / `QWEN_EMBED_MODEL` | — / DashScope 兼容地址 / `qwen-plus` / `text-embedding-v3` | 千问通道 |
| `CLOUD_BASE_URL` / `CLOUD_API_KEY` / `CLOUD_CHAT_MODEL` / `CLOUD_EMBED_MODEL` / `CLOUD_ASR_MODEL` | — / — / — / — / 空 | 自定义 OpenAI 兼容通道 |
| `OLLAMA_BASE_URL` / `OLLAMA_CHAT_MODEL` / `OLLAMA_EMBED_MODEL` | `http://127.0.0.1:11434` / `qwen2.5:7b` / `nomic-embed-text` | 本地通道 |
| `MAX_UPLOAD_MB` | `15` | 单文件大小上限（超限 413） |
| `TOKEN_TTL_HOURS` | `12` | 登录 token 有效期（小时） |
| `HTTP_TIMEOUT` | `90` | 模型请求读超时（秒）；连接超时固定 2 秒 + 30 秒熔断 |

分块大小、top_k、相似度阈值等检索参数在 `backend/app/core/config.py` 常量区调整。

---

## 安全审核机制

| 机制 | 实现 |
| --- | --- |
| 登录限流 | 同 IP+用户名 5 次/10 分钟，失败锁定并审计 |
| 会话凭证 | HMAC-SHA256 签名 token，12 小时过期，密钥持久化于 `data/.secret` |
| 上传白名单 | 仅 pdf/txt/md/png/jpg/jpeg/webp/gif/mp3/wav/m4a/ogg/flac |
| 内容校验 | 魔数（magic bytes）校验，扩展名与内容不符即拒绝 |
| 存储隔离 | 文件 UUID 重命名存 `backend/data/uploads`，不静态暴露，下载走鉴权接口 |
| 大小与频率 | 单文件 ≤15MB；上传 30 次/10 分钟 |
| 提示词注入 | 问题与上传文本双端正则筛查，命中即拦截并审计 |
| 法律领域守卫 | 关键词 + 离题词 + 检索相似度三重判定，非法律问题拒答 |
| 问答限流 | 20 次/60 秒 |
| 输出安全 | 前端无 `v-html`；安全响应头（nosniff / DENY / no-referrer） |
| CORS | 仅放行本机来源 |
| 审计日志 | 登录、上传、拒答、拦截、切换、删除等事件入库，界面可查 |
| SQL 注入 | 全部参数化查询 |
| 连接熔断 | 模型通道连接失败 30 秒内快速失败，防止慢请求绕过限流 |
| 错误脱敏 | 统一异常处理器只回中文文案，堆栈仅服务端日志 |

---

## 统一响应格式

所有 JSON 接口（`/api/*`）返回同一结构：

```json
// 成功：HTTP 200
{"code": 0, "message": "ok", "data": { "...": "业务数据" }}

// 失败：HTTP 状态码保留语义（401/413/429/500…）
{"code": 40100, "message": "登录已过期，请重新登录", "data": null}
```

| 业务码 | 含义 | 对应 HTTP |
| --- | --- | --- |
| 0 | 成功 | 200 |
| 40000 | 参数错误 / 业务规则不满足 | 400 |
| 40100 | 未登录 / 登录失效 | 401 |
| 40400 | 资源不存在 | 404 |
| 41300 | 文件超过大小限制 | 413 |
| 42200 | 参数校验失败（Pydantic） | 422 |
| 42900 | 触发频率限制 | 429 |
| 50000 | 服务器内部错误 | 500 |

实现：`app/core/response.py` 提供 `ok()` / `fail()`；服务层只抛 `ServiceError`，`main.py` 用四个异常处理器（ServiceError / HTTPException / 校验错误 / 兜底）统一映射。前端在 `main.js` 响应拦截器里拆封：`code=0` 直接返回 `data`，非 0 抛错交给 `errText` 展示 `message`。唯一例外：`GET /content/{id}/file` 返回二进制文件流。

---

## 接口一览（前缀 `/api`）

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/auth/login` | 登录，返回 token |
| GET | `/auth/me` | 当前用户 |
| POST | `/content/upload` | 上传文件入知识库（multipart） |
| POST | `/content/text` | 粘贴文字入库 |
| GET | `/content` | 文档列表 |
| GET | `/content/{id}` | 文档详情（含片段） |
| GET | `/content/{id}/file` | 下载原件（鉴权，二进制） |
| DELETE | `/content/{id}` | 删除文档 |
| POST | `/content/reindex` | 重建向量索引 |
| GET | `/stats` | 文档/片段计数 |
| POST | `/chat` | 法律问答 |
| GET/PUT | `/settings` | 读取/切换模型通道 |
| POST | `/settings/test` | 通道连通性测试 |
| GET | `/security/events` | 最近 100 条审计事件 |
| GET | `/health` | 探活（无鉴权） |

---

## 测试

```powershell
python run.py                    # 终端一：启动服务
python backend/smoke_test.py     # 终端二：42 项接口断言
```

覆盖：统一响应格式（三键齐全 / 失败业务码）、健康检查、登录成功/失败/锁定、token 校验、上传白名单与魔数、PDF/TXT/文字入库、法律问题放行、离题拒答、注入拦截、文档详情/下载/删除、设置读写、重建索引、审计事件、问答限流。

---

## 已知边界

- 图片与音频的文字提取依赖可选组件：`pytesseract` + Tesseract（中文语言包 `chi_sim`）；音频优先云端 `/audio/transcriptions`（`CLOUD_ASR_MODEL`），否则 `faster-whisper`。缺失时文件存档并给出警告，不影响系统其他功能。
- 演示环境使用固定账号与本地密钥，部署到公网前需替换为真实用户体系并启用 HTTPS。
- 检索为小规模余弦扫描（数万片段内性能足够），大规模场景需换专用向量库。
