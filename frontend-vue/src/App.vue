<script setup lang="ts">
import {
  ApiOutlined,
  BranchesOutlined,
  CheckCircleOutlined,
  CloseCircleOutlined,
  CloudServerOutlined,
  DatabaseOutlined,
  FileSearchOutlined,
  ToolOutlined
} from "@ant-design/icons-vue";
import { Alert, App as AntApp, Button } from "ant-design-vue";
import { computed, ref, watch } from "vue";
import ChatComposer from "./components/ChatComposer.vue";
import ConversationThread from "./components/ConversationThread.vue";
import { useDeepAgentSession } from "./composables/useDeepAgentSession";
import { API_BASE_URL, WS_BASE_URL } from "./lib/config";
import type { ChatTurn, ConnectionState, UploadedItem } from "./types";

function connectionLabel(state: ConnectionState): string {
  const labels: Record<ConnectionState, string> = {
    connecting: "连接中",
    connected: "已连接",
    reconnecting: "重连中",
    closed: "已关闭"
  };
  return labels[state];
}

function createTurn(content: string): ChatTurn {
  return {
    id: crypto.randomUUID ? crypto.randomUUID() : `${Date.now()}`,
    content,
    events: [],
    files: [],
    isRunning: true,
    result: "",
    timestamp: new Date().toISOString()
  };
}

const { message } = AntApp.useApp();
const query = ref("");
const stagedItems = ref<UploadedItem[]>([]);
const turns = ref<ChatTurn[]>([]);
const streamRef = ref<HTMLElement | null>(null);
const session = useDeepAgentSession();

watch(
  [session.events, session.files, session.isRunning, session.result],
  () => {
    if (turns.value.length === 0) {
      return;
    }

    const latestTurn = turns.value[turns.value.length - 1];
    const nextLatestTurn: ChatTurn = {
      ...latestTurn,
      events: session.events.value,
      files: session.files.value,
      isRunning: session.isRunning.value,
      result: session.result.value
    };

    turns.value = [...turns.value.slice(0, -1), nextLatestTurn];
  }
);

watch(turns, () => {
  const streamNode = streamRef.value;
  if (!streamNode) {
    return;
  }

  window.requestAnimationFrame(() => {
    streamNode.scrollTo({
      top: streamNode.scrollHeight,
      behavior: "smooth"
    });
  });
});

async function handleSubmit() {
  const cleanQuery = query.value.trim();
  if (!cleanQuery) {
    message.warning("请输入研搜任务");
    return;
  }

  const nextTurn = createTurn(cleanQuery);
  turns.value = [...turns.value, nextTurn];
  query.value = "";

  try {
    await session.submitTask(cleanQuery);
    message.success("任务已启动，执行过程会显示在对话中");
  } catch (error) {
    turns.value = turns.value.map((turn) =>
      turn.id === nextTurn.id
        ? {
            ...turn,
            isRunning: false,
            result: error instanceof Error ? error.message : "任务启动失败"
          }
        : turn
    );
    message.error(error instanceof Error ? error.message : "任务启动失败");
  }
}

async function handleCancel() {
  try {
    const response = await session.cancelCurrentTask();
    message.info(
      response.status === "cancelling"
        ? "取消请求已发送，正在等待当前调用结束"
        : "任务已取消"
    );
  } catch (error) {
    message.error(error instanceof Error ? error.message : "取消任务失败");
  }
}

async function handleUpload(items: UploadedItem[]) {
  try {
    const response = await session.uploadFiles(items);
    message.success(`已上传 ${response.files.length} 个文件`);
  } catch (error) {
    message.error(error instanceof Error ? error.message : "上传失败");
  } finally {
    stagedItems.value = [];
  }
}

function handleNewSession() {
  session.resetSession();
  turns.value = [];
  query.value = "";
  stagedItems.value = [];
}

const online = computed(() => session.connectionState.value === "connected");
</script>

<template>
  <div class="chat-app-shell min-h-dvh">
    <aside class="chat-sidebar" aria-label="会话信息">
      <div class="sidebar-brand">
        <span class="panel-kicker">DEEPSEARCH</span>
        <h1>深度研搜</h1>
        <p>对话式多智能体研究台</p>
      </div>

      <Button class="new-chat-button" block @click="handleNewSession">
        新建研搜
      </Button>

      <div class="sidebar-section">
        <span class="sidebar-label">THREAD</span>
        <strong class="thread-id" :title="session.threadId.value">
          {{ session.threadId.value.slice(0, 8) }}
        </strong>
      </div>

      <div class="sidebar-status-list">
        <div
          :class="`sidebar-status ${online ? 'sidebar-status--online' : 'sidebar-status--warn'}`"
        >
          <ApiOutlined aria-hidden="true" />
          <span>WebSocket</span>
          <strong>{{ connectionLabel(session.connectionState.value) }}</strong>
        </div>
        <div class="sidebar-status">
          <BranchesOutlined aria-hidden="true" />
          <span>助手调度</span>
          <strong>{{ session.stats.value.assistantEvents }}</strong>
        </div>
        <div class="sidebar-status">
          <ToolOutlined aria-hidden="true" />
          <span>工具调用</span>
          <strong>{{ session.stats.value.toolEvents }}</strong>
        </div>
        <div
          :class="
            session.stats.value.errorEvents > 0
              ? 'sidebar-status sidebar-status--error'
              : 'sidebar-status'
          "
        >
          <CloseCircleOutlined aria-hidden="true" />
          <span>异常</span>
          <strong>{{ session.stats.value.errorEvents }}</strong>
        </div>
      </div>

      <div class="sidebar-section">
        <span class="sidebar-label">AGENTS</span>
        <ul class="agent-mini-list">
          <li>
            <CloudServerOutlined aria-hidden="true" />
            网络搜索助手
          </li>
          <li>
            <DatabaseOutlined aria-hidden="true" />
            数据库查询助手
          </li>
          <li>
            <FileSearchOutlined aria-hidden="true" />
            知识库助手
          </li>
        </ul>
      </div>

      <div class="sidebar-section sidebar-endpoints">
        <span class="sidebar-label">ENDPOINTS</span>
        <code>{{ API_BASE_URL }}</code>
        <code>{{ WS_BASE_URL }}</code>
      </div>
    </aside>

    <main class="chat-main">
      <header class="chat-topbar">
        <div>
          <span class="panel-kicker">CHAT WORKSPACE</span>
          <h2>深度研搜对话</h2>
        </div>
        <div
          :class="`run-indicator ${session.isRunning.value ? 'run-indicator--live' : ''}`"
        >
          <BranchesOutlined v-if="session.isRunning.value" aria-hidden="true" />
          <CheckCircleOutlined v-else aria-hidden="true" />
          {{ session.isRunning.value ? "研搜中" : "待命" }}
        </div>
      </header>

      <Alert
        v-if="session.lastError.value"
        class="chat-alert"
        :message="session.lastError.value"
        show-icon
        type="error"
      />

      <section ref="streamRef" class="chat-stream-panel">
        <ConversationThread
          :turns="turns"
          @use-example="(prompt: string) => (query = prompt)"
        />
      </section>

      <ChatComposer
        :is-cancelling="session.isCancelling.value"
        :is-running="session.isRunning.value"
        :is-uploading="session.isUploading.value"
        :query="query"
        :staged-items="stagedItems"
        :uploaded-items="session.uploadedItems.value"
        @cancel="handleCancel"
        @new-session="handleNewSession"
        @submit="handleSubmit"
        @update:query="(value: string) => (query = value)"
        @update:staged-items="(items: UploadedItem[]) => (stagedItems = items)"
        @upload="handleUpload"
      />
    </main>
  </div>
</template>
