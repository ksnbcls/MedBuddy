# 手机扫码上传问诊附件

## 1. 背景

患者端运行在医院终端上。终端不适合直接打开本地文件选择器，因此问诊附件改为：

1. 终端创建短时上传会话并展示二维码；
2. 患者用手机扫码进入公开上传页；
3. 手机上拍照或选择文件并上传；
4. 终端轮询上传会话，把手机附件加入待发送消息；
5. 终端继续使用原有消息发送接口，附件最终仍由 `file_resource` 管理。

二维码中只包含短时上传 token，不包含患者登录 token。

## 2. 数据表

迁移文件：`database/migrations/V004_attachment_upload_session.sql`。  
初始化脚本：`database/sql/14_attachment_upload_session.sql`。

| 表 | 用途 |
|---|---|
| `attachment_upload_session` | 保存患者、可选问诊、token 哈希、状态、过期时间和撤销时间 |
| `attachment_upload_item` | 保存会话中已上传的暂存文件元数据 |

安全约束：

- 数据库中只保存 SHA-256 token 哈希，不保存二维码 token 明文；
- token 使用 `secrets.token_urlsafe(32)` 生成；
- 默认有效期为 300 秒，可通过 `ATTACHMENT_UPLOAD_SESSION_TTL_SECONDS` 配置；
- 每个会话最多 5 个附件；
- 同一患者创建新会话时，旧的有效会话会被撤销；
- 会话撤销或过期后，不能再通过该二维码上传；
- 公开接口不返回患者身份或问诊信息。

## 3. 后端接口

### 终端侧（需要患者登录）

| 方法 | 路径 | 说明 |
|---|---|---|
| `POST` | `/api/attachment-upload-sessions` | 创建会话；请求体可传 `consultationId`，首条消息前可为空 |
| `GET` | `/api/attachment-upload-sessions/{sessionId}` | 轮询会话，返回已上传附件 |
| `DELETE` | `/api/attachment-upload-sessions/{sessionId}` | 撤销会话 |

创建响应包含 `id`、`sessionNo`、`token`、`expiresAt`、`expiresInSeconds`。  
终端拿到 `token` 后拼接手机页地址：

```text
{公开前端地址}/mobile-attachment-upload?token={token}
```

### 手机侧（不登录，使用 token）

| 方法 | 路径 | 说明 |
|---|---|---|
| `GET` | `/api/attachment-upload-sessions/public/{token}` | 查询会话及剩余可上传数量 |
| `POST` | `/api/attachment-upload-sessions/public/{token}/attachments?fileName=...` | 以原始请求体上传一个文件 |

公开上传接口返回现有的 `uploadId` 和文件元数据。手机上传只完成 **pending 暂存**；终端发送消息时通过 `attachmentUploadIds` 沿用原有 `AIAttachmentService.prepare/finalize` 流程，最终写入 `file_resource`。

主要错误状态：

- `404`：会话不存在或不属于当前患者；
- `410`：会话已过期或被撤销；
- `409`：会话附件数量已满；
- `413`：文件超过大小限制；
- `415`：文件类型不支持。

## 4. 前端

### 终端问诊页

文件：`frontend/src/views/patient/PatientConsultationApiView.vue`。

- 原“图片/文件”本地选择入口改为“手机扫码上传”；
- 弹窗展示二维码、有效期、已接收文件数量和本地上传提示；
- 每 2 秒轮询一次；
- 手机上传的附件自动加入 `pendingAttachments`，发送时仍使用 `attachmentUploadIds`；
- 关闭弹窗时撤销二维码会话；
- 二维码由离线内置的 MIT `qrcode-generator` 生成，不依赖 npm 网络安装。

### 手机上传页

文件：`frontend/src/views/patient/MobileAttachmentUploadView.vue`。  
路由：`/mobile-attachment-upload`，公开路由且允许已登录用户直接访问。

页面支持：

- 拍照上传；
- 从相册或手机文件中选择；
- 显示会话剩余可上传数量、有效期和已上传文件；
- 文件大小与类型校验。

### 手机访问地址

手机必须能访问前端页面。开发环境下：

1. `vite.config.js` 已设置 `server.host: true` 和 `preview.host: true`；
2. 终端应使用局域网地址打开，例如 `http://192.168.1.20:5173`；
3. 也可以在 `frontend/.env` 设置：

```text
VITE_PUBLIC_APP_URL=http://192.168.1.20:5173
```

如果终端仍通过 `localhost` 访问，二维码弹窗会显示警告，手机无法扫码打开。

## 5. 迁移与测试

当前测试库和正式库均已应用 V004，表数量从 27 张增加到 29 张。

增量库执行 `database/migrations/V004_attachment_upload_session.sql` 前需要备份。该文件包含 `USE medbuddy;`；如果要迁移到其他数据库名，应替换或移除该语句，否则会在运行时执行到其他库。

相关测试：

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest tests\test_attachment_upload_sessions.py -q

cd ..\frontend
npx vitest run src/__tests__/PatientConsultationApiView.spec.js src/__tests__/MobileAttachmentUploadView.spec.js
```
