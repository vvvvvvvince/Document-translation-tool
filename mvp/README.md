# Offline Translation MVP

## 1) 安装依赖

```powershell
C:/Users/lidongye/AppData/Local/Programs/Python/Python310/python.exe -m pip install -r requirements.txt
```

## 2) 启动后端

在 `mvp` 目录执行：

```powershell
C:/Users/lidongye/AppData/Local/Programs/Python/Python310/python.exe -m uvicorn backend.main:app --reload
```

服务默认地址：`http://127.0.0.1:8000`

## 3) 打开前端

直接在浏览器打开 `frontend/index.html`。

## 4) 使用流程

1. 选择 `.md` 或 `.docx` 文件并创建任务。
2. 点击开始翻译。
3. 等待状态变成 `completed`。
4. 点击下载结果。

## 5) 当前范围

- 本地离线翻译（zh -> en）。
- 支持 md/docx。
- 任务状态查询与结果下载。
- 任务信息保存在内存中，重启服务会清空。
