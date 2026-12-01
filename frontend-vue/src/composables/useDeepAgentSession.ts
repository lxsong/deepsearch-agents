import { computed, onUnmounted, ref, watch } from "vue";
import { cancelTask, listSessionFiles, startTask, uploadSessionFiles } from "../lib/api";
import { WS_BASE_URL } from "../lib/config";
import { createThreadId, getStoredThreadId, storeThreadId } from "../lib/thread";
import type {
  ConnectionState,
  MonitorMessage,
  OutputFile,
  SocketMessage,
  UploadedItem
} from "../types";

const MAX_EVENTS = 120;

function extractString(data: Record<string, unknown>, key: string): string | null {
  const value = data[key];
  return typeof value === "string" ? value : null;
}

export function useDeepAgentSession() {
  let socket: WebSocket | null = null;
  let reconnectTimer: number | undefined;
  let heartbeatTimer: number | undefined;
  let filePollTimer: number | undefined;
  const uploadedNameSet = new Set<string>();

  const threadId = ref<string>(getStoredThreadId());
  const connectionState = ref<ConnectionState>("connecting");
  const events = ref<MonitorMessage[]>([]);
  const files = ref<OutputFile[]>([]);
  const sessionPath = ref("");
  const result = ref("");
  const lastError = ref("");
  const lastPongAt = ref("");
  const isRunning = ref(false);
  const isCancelling = ref(false);
  const isUploading = ref(false);
  const uploadedItems = ref<UploadedItem[]>([]);

  function clearSocketTimers() {
    if (reconnectTimer !== undefined) {
      window.clearTimeout(reconnectTimer);
      reconnectTimer = undefined;
    }
    if (heartbeatTimer !== undefined) {
      window.clearInterval(heartbeatTimer);
      heartbeatTimer = undefined;
    }
  }

  function clearFilePollTimer() {
    if (filePollTimer !== undefined) {
      window.clearInterval(filePollTimer);
      filePollTimer = undefined;
    }
  }

  function resetSession() {
    const nextThreadId = createThreadId();
    storeThreadId(nextThreadId);
    threadId.value = nextThreadId;
    events.value = [];
    files.value = [];
    sessionPath.value = "";
    result.value = "";
    lastError.value = "";
    uploadedItems.value = [];
    uploadedNameSet.clear();
    isRunning.value = false;
    isCancelling.value = false;
  }

  async function refreshFiles() {
    if (!sessionPath.value) {
      return;
    }

    const response = await listSessionFiles(sessionPath.value);
    if (response.error) {
      throw new Error(response.error);
    }
    files.value = response.files || [];
  }

  watch(
    threadId,
    (currentThreadId, _oldThreadId, onCleanup) => {
      let disposed = false;

      function connect() {
        clearSocketTimers();
        const hadSocket = Boolean(socket);
        socket?.close();
        connectionState.value = hadSocket ? "reconnecting" : "connecting";

        const nextSocket = new WebSocket(`${WS_BASE_URL}/ws/${encodeURIComponent(currentThreadId)}`);
        socket = nextSocket;

        nextSocket.onopen = () => {
          if (disposed || socket !== nextSocket) {
            return;
          }
          connectionState.value = "connected";
          lastError.value = "";
          heartbeatTimer = window.setInterval(() => {
            if (nextSocket.readyState === WebSocket.OPEN) {
              nextSocket.send("ping");
            }
          }, 25000);
        };

        nextSocket.onmessage = (event) => {
          if (socket !== nextSocket) {
            return;
          }
          try {
            const payload = JSON.parse(event.data) as SocketMessage;
            if (payload.type === "pong") {
              lastPongAt.value = new Date().toISOString();
              return;
            }

            if (payload.type !== "monitor_event") {
              return;
            }

            events.value = [...events.value, payload].slice(-MAX_EVENTS);

            if (payload.event === "session_created") {
              const path = extractString(payload.data, "path");
              if (path) {
                sessionPath.value = path;
              }
            }

            if (payload.event === "task_result") {
              const finalResult = extractString(payload.data, "result");
              result.value = finalResult || payload.message;
              isRunning.value = false;
              isCancelling.value = false;
            }

            if (payload.event === "task_cancelled") {
              result.value = result.value || payload.message;
              isRunning.value = false;
              isCancelling.value = false;
            }

            if (payload.event === "error") {
              lastError.value = payload.message;
              isRunning.value = false;
              isCancelling.value = false;
            }
          } catch (error) {
            lastError.value = error instanceof Error ? error.message : "WebSocket 消息解析失败";
          }
        };

        nextSocket.onerror = () => {
          if (!disposed && socket === nextSocket) {
            lastError.value = "WebSocket 连接异常，请确认后端服务已启动";
          }
        };

        nextSocket.onclose = () => {
          if (socket !== nextSocket) {
            return;
          }
          clearSocketTimers();
          if (disposed) {
            connectionState.value = "closed";
            return;
          }
          connectionState.value = "reconnecting";
          reconnectTimer = window.setTimeout(connect, 2000);
        };
      }

      connect();

      onCleanup(() => {
        disposed = true;
        clearSocketTimers();
        socket?.close();
      });
    },
    { immediate: true }
  );

  watch(
    [sessionPath, isRunning],
    ([currentPath, running], _oldValues, onCleanup) => {
      clearFilePollTimer();
      if (!currentPath) {
        return;
      }

      refreshFiles().catch((error: unknown) => {
        lastError.value = error instanceof Error ? error.message : "文件列表刷新失败";
      });

      filePollTimer = window.setInterval(() => {
        refreshFiles().catch((error: unknown) => {
          lastError.value = error instanceof Error ? error.message : "文件列表刷新失败";
        });
      }, running ? 2500 : 6000);

      onCleanup(() => {
        clearFilePollTimer();
      });
    },
    { immediate: true }
  );

  onUnmounted(() => {
    clearSocketTimers();
    clearFilePollTimer();
    socket?.close();
  });

  async function submitTask(query: string) {
    const cleanQuery = query.trim();
    if (!cleanQuery) {
      throw new Error("请输入研搜任务");
    }

    isRunning.value = true;
    isCancelling.value = false;
    events.value = [];
    result.value = "";
    lastError.value = "";

    try {
      const response = await startTask(cleanQuery, threadId.value);
      if (response.thread_id && response.thread_id !== threadId.value) {
        storeThreadId(response.thread_id);
        threadId.value = response.thread_id;
      }
      return response;
    } catch (error) {
      isRunning.value = false;
      isCancelling.value = false;
      throw error;
    }
  }

  async function cancelCurrentTask() {
    if (!isRunning.value) {
      throw new Error("当前没有正在执行的任务");
    }

    isCancelling.value = true;
    lastError.value = "";
    try {
      const response = await cancelTask(threadId.value);
      if (response.status === "cancelled") {
        isRunning.value = false;
        isCancelling.value = false;
        result.value = result.value || "任务已取消";
      }
      return response;
    } catch (error) {
      isCancelling.value = false;
      throw error;
    }
  }

  async function uploadFiles(items: UploadedItem[]) {
    if (items.length === 0) {
      throw new Error("请选择要上传的文件");
    }

    const nextItems = items.filter((item) => !uploadedNameSet.has(item.name));
    if (nextItems.length === 0) {
      return {
        status: "uploaded",
        files: Array.from(uploadedNameSet)
      };
    }

    isUploading.value = true;
    lastError.value = "";
    try {
      const response = await uploadSessionFiles(
        nextItems.map((item) => item.raw),
        threadId.value
      );
      const existingNames = new Set(uploadedItems.value.map((item) => item.name));
      const merged = [...uploadedItems.value];
      nextItems.forEach((item) => {
        if (!existingNames.has(item.name)) {
          existingNames.add(item.name);
          uploadedNameSet.add(item.name);
          merged.push(item);
        }
      });
      uploadedItems.value = merged;
      return response;
    } finally {
      isUploading.value = false;
    }
  }

  const stats = computed(() => {
    const toolEvents = events.value.filter((event) => event.event === "tool_start").length;
    const assistantEvents = events.value.filter((event) => event.event === "assistant_call").length;
    const errorEvents = events.value.filter((event) => event.event === "error").length;

    return {
      toolEvents,
      assistantEvents,
      errorEvents,
      fileCount: files.value.length
    };
  });

  return {
    connectionState,
    events,
    files,
    isCancelling,
    isRunning,
    isUploading,
    lastError,
    lastPongAt,
    refreshFiles,
    resetSession,
    result,
    sessionPath,
    stats,
    cancelCurrentTask,
    submitTask,
    threadId,
    uploadFiles,
    uploadedItems
  };
}
