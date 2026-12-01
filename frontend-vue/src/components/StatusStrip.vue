<script setup lang="ts">
import {
  ApiOutlined,
  BranchesOutlined,
  CheckCircleOutlined,
  CloseCircleOutlined,
  FileDoneOutlined,
  ToolOutlined
} from "@ant-design/icons-vue";
import { computed } from "vue";
import type { ConnectionState } from "../types";

const props = defineProps<{
  connectionState: ConnectionState;
  isRunning: boolean;
  stats: {
    toolEvents: number;
    assistantEvents: number;
    errorEvents: number;
    fileCount: number;
  };
}>();

function connectionLabel(state: ConnectionState): string {
  const labels: Record<ConnectionState, string> = {
    connecting: "连接中",
    connected: "已连接",
    reconnecting: "重连中",
    closed: "已关闭"
  };
  return labels[state];
}

const online = computed(() => props.connectionState === "connected");
</script>

<template>
  <section class="status-strip" aria-label="任务状态">
    <div :class="`metric-tile ${online ? 'metric-tile--online' : 'metric-tile--warn'}`">
      <ApiOutlined aria-hidden="true" />
      <div>
        <span>WebSocket</span>
        <strong>{{ connectionLabel(connectionState) }}</strong>
      </div>
    </div>
    <div :class="`metric-tile ${isRunning ? 'metric-tile--live' : ''}`">
      <BranchesOutlined v-if="isRunning" aria-hidden="true" />
      <CheckCircleOutlined v-else aria-hidden="true" />
      <div>
        <span>任务态</span>
        <strong>{{ isRunning ? "执行中" : "待命" }}</strong>
      </div>
    </div>
    <div class="metric-tile">
      <ToolOutlined aria-hidden="true" />
      <div>
        <span>工具调用</span>
        <strong>{{ stats.toolEvents }}</strong>
      </div>
    </div>
    <div class="metric-tile">
      <BranchesOutlined aria-hidden="true" />
      <div>
        <span>助手调度</span>
        <strong>{{ stats.assistantEvents }}</strong>
      </div>
    </div>
    <div class="metric-tile">
      <FileDoneOutlined aria-hidden="true" />
      <div>
        <span>产物</span>
        <strong>{{ stats.fileCount }}</strong>
      </div>
    </div>
    <div :class="`metric-tile ${stats.errorEvents > 0 ? 'metric-tile--error' : ''}`">
      <CloseCircleOutlined aria-hidden="true" />
      <div>
        <span>异常</span>
        <strong>{{ stats.errorEvents }}</strong>
      </div>
    </div>
  </section>
</template>
