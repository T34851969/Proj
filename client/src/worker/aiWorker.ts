// AI Worker — 转发对话请求到后端 /api/chat(SSE 流式代理)。
// 协议:事件以空行分隔;同一事件内的多行 data 用 \n 还原(换行不丢失);
// 终止符 data: [DONE];任何网络/超时错误都以 error 标记回报,绝不悬挂 UI。
const REQUEST_TIMEOUT_MS = 125_000; // 后端 chat 上游超时 120s,留 5s 余量

interface WorkerIncoming {
  taskId: number;
  messages: Array<{ role: string; content: string }>;
  serverBase: string; // 服务端地址,留空 = 同源
  token: string;      // Bearer 令牌(工作线程无法读 localStorage,由主线程随任务下发)
  userLlm?: { apiUrl: string; apiKey: string; model: string }; // 自带 Key(BYOK)
}

self.onmessage = async (event: MessageEvent<WorkerIncoming>) => {
  const { taskId, messages, serverBase, token } = event.data;
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);

  const fail = (message: string) => {
    self.postMessage({ taskId, isComplete: true, error: true, result: message });
  };

  const extractErrorDetail = async (response: Response): Promise<string> => {
    const raw = await response.text().catch(() => "");
    if (!raw) return `错误码: ${response.status}`;
    try {
      const parsed = JSON.parse(raw) as { detail?: unknown; message?: unknown };
      if (typeof parsed?.detail === "string" && parsed.detail.trim()) {
        return parsed.detail.trim();
      }
      if (typeof parsed?.message === "string" && parsed.message.trim()) {
        return parsed.message.trim();
      }
    } catch {
      /* 非 JSON 文本直接回退原始截取 */
    }
    return raw.slice(0, 200);
  };

  try {
    const response = await fetch(`${serverBase}/api/chat`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify({ messages, stream: true, ...(event.data.userLlm ? { userLlm: event.data.userLlm } : {}) }),
      signal: controller.signal,
    });

    if (response.status === 401) {
      fail("未登录或登录已过期，请前往「账号与设置」重新登录");
      return;
    }
    if (response.status === 400) {
      const detail = await extractErrorDetail(response);
      fail(`请求参数错误：${detail}`);
      return;
    }
    if (!response.ok) {
      const detail = await extractErrorDetail(response);
      fail(detail);
      return;
    }
    if (!response.body) {
      fail("服务器未返回流数据");
      return;
    }

    // SSE 解析:按事件(空行分隔)聚合 data 行,事件内多行用 \n 还原,
    // 修复多行回复换行丢失的问题。
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let currentText = "";
    let buffer = "";
    let dataLines: string[] = [];

    const finishEvent = (): boolean => {
      const data = dataLines.join("\n");
      dataLines = [];
      if (!data) return false;
      if (data === "[DONE]") return true;
      currentText += data;
      self.postMessage({ taskId, isComplete: false, result: currentText });
      return false;
    };

    let done = false;
    while (!done) {
      const read = await reader.read();
      done = read.done;
      buffer += decoder.decode(read.value ?? new Uint8Array(), { stream: true });

      const lines = buffer.split("\n");
      buffer = lines.pop() || "";

      for (const rawLine of lines) {
        const line = rawLine.trimEnd();
        if (line === "") {
          if (finishEvent()) {
            self.postMessage({ taskId, isComplete: true, result: currentText });
            clearTimeout(timer);
            return;
          }
          continue;
        }
        if (line.startsWith("data:")) {
          dataLines.push(line.slice(5).replace(/^ /, ""));
        }
      }
    }
    // 流收尾:处理未换行的残余事件
    if (buffer.trimStart().startsWith("data:")) {
      dataLines.push(buffer.trimStart().slice(5).replace(/^ /, ""));
    }
    finishEvent();
    self.postMessage({ taskId, isComplete: true, result: currentText });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      fail("请求超时，请稍后重试");
    } else {
      fail("网络异常，请检查后端服务是否可用");
    }
  } finally {
    clearTimeout(timer);
  }
};
