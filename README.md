# Offline Translation MVP

本项目提供本地文档翻译（zh -> en）能力，支持 `.md` 和 `.docx`。

## 环境要求

1. Windows 10/11
2. Python 3.10 - 3.12（推荐 3.12）
3. 可用的 `python` 或 `py` 命令

## 快速启动（推荐）

在项目根目录执行以下命令：

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
.\start_app.bat
```

启动后：

1. 后端地址为 `http://127.0.0.1:8000`
2. 脚本会自动打开前端页面

## 手动启动后端（可选）

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

## 验证服务是否正常

浏览器访问：

`http://127.0.0.1:8000/api/health`

返回 `status: ok` 即表示后端运行正常。

## 使用流程

1. 上传 `.md` 或 `.docx` 文件并创建任务。
2. 点击开始翻译。
3. 等待状态变为 `completed`。
4. 下载翻译结果。

## 常见问题

### 1) 首次翻译较慢

首次运行可能会下载 Argos 模型（一次性），之后可离线使用。

### 2) 修改了后端代码但效果没变化

需要重启服务，旧进程会继续使用内存中的旧代码。

### 3) 端口被占用

若 `8000` 端口被占用，先结束占用进程后再启动。

## 当前范围

1. 本地翻译（zh -> en）
2. 支持 md/docx
3. 任务状态查询与结果下载
4. 任务信息保存在内存，重启后会清空
