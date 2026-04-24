const API_BASE = window.location.protocol === "http:" || window.location.protocol === "https:"
  ? window.location.origin
  : "http://127.0.0.1:8000";

const fileInput = document.getElementById("fileInput");
const createBtn = document.getElementById("createBtn");
const startBtn = document.getElementById("startBtn");
const refreshBtn = document.getElementById("refreshBtn");
const downloadBtn = document.getElementById("downloadBtn");
const picked = document.getElementById("picked");

const taskIdEl = document.getElementById("taskId");
const taskStatusEl = document.getElementById("taskStatus");
const taskProgressEl = document.getElementById("taskProgress");
const taskMessageEl = document.getElementById("taskMessage");
const progressBar = document.getElementById("progressBar");

let taskId = null;
let pollTimer = null;

fileInput.addEventListener("change", () => {
  const file = fileInput.files[0];
  picked.textContent = file ? `已选择: ${file.name}` : "尚未选择文件";
});

createBtn.addEventListener("click", async () => {
  const file = fileInput.files[0];
  if (!file) {
    alert("请先选择文件");
    return;
  }

  const formData = new FormData();
  formData.append("file", file);

  const resp = await fetch(`${API_BASE}/api/tasks`, {
    method: "POST",
    body: formData,
  });

  if (!resp.ok) {
    alert(`创建任务失败: ${await resp.text()}`);
    return;
  }

  const data = await resp.json();
  taskId = data.task_id;
  taskIdEl.textContent = taskId;
  startBtn.disabled = false;
  refreshBtn.disabled = false;
  taskMessageEl.textContent = "任务已创建，可开始翻译";
});

startBtn.addEventListener("click", async () => {
  if (!taskId) return;

  const resp = await fetch(`${API_BASE}/api/tasks/${taskId}/start`, { method: "POST" });
  if (!resp.ok) {
    alert(`启动失败: ${await resp.text()}`);
    return;
  }
  startPolling();
});

refreshBtn.addEventListener("click", () => {
  if (taskId) refreshTask();
});

function startPolling() {
  clearInterval(pollTimer);
  pollTimer = setInterval(() => {
    refreshTask();
  }, 1000);
}

async function refreshTask() {
  const resp = await fetch(`${API_BASE}/api/tasks/${taskId}`);
  if (!resp.ok) return;

  const task = await resp.json();
  taskStatusEl.textContent = task.status;
  taskProgressEl.textContent = `${task.progress}%`;
  taskMessageEl.textContent = task.message;
  progressBar.style.width = `${task.progress}%`;

  if (task.status === "completed") {
    clearInterval(pollTimer);
    downloadBtn.href = `${API_BASE}/api/tasks/${taskId}/download`;
    downloadBtn.classList.remove("disabled");
    downloadBtn.setAttribute("aria-disabled", "false");
  }

  if (task.status === "failed") {
    clearInterval(pollTimer);
    const detail = task.error_detail ? `\n\n${task.error_detail}` : "";
    taskMessageEl.textContent = `${task.message}${detail}`;
  }
}
