<script setup lang="ts">
import {
  BranchesOutlined,
  CheckCircleOutlined,
  ClockCircleOutlined,
  CloseCircleOutlined,
  FileSearchOutlined,
  ToolOutlined
} from "@ant-design/icons-vue";
import { Empty } from "ant-design-vue";
import type { MonitorMessage } from "../types";

defineProps<{
  events: MonitorMessage[];
}>();

const simpleImage = Empty.PRESENTED_IMAGE_SIMPLE;

function formatTime(value: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return "--:--:--";
  }
  return date.toLocaleTimeString("zh-CN", {
    hour12: false,
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit"
  });
}
</script>

<template>
  <section class="console-panel event-panel" aria-labelledby="event-title">
    <div class="panel-heading">
      <div>
        <span class="panel-kicker">LIVE TRACE</span>
        <h2 id="event-title">实时执行轨迹</h2>
      </div>
      <span class="event-count">{{ events.length }}</span>
    </div>

    <div v-if="events.length === 0" class="empty-console">
      <Empty
        description="等待 WebSocket 推送任务事件"
        :image="simpleImage"
      />
    </div>

    <ol v-else class="event-stream">
      <li
        v-for="(event, index) in events"
        :key="`${event.timestamp}-${index}`"
        :class="`event-row event-row--${event.event}`"
      >
        <div class="event-icon">
          <BranchesOutlined v-if="event.event === 'assistant_call'" aria-hidden="true" />
          <ToolOutlined v-else-if="event.event === 'tool_start'" aria-hidden="true" />
          <FileSearchOutlined v-else-if="event.event === 'session_created'" aria-hidden="true" />
          <CheckCircleOutlined v-else-if="event.event === 'task_result'" aria-hidden="true" />
          <CloseCircleOutlined v-else-if="event.event === 'error'" aria-hidden="true" />
          <ClockCircleOutlined v-else aria-hidden="true" />
        </div>
        <div class="event-body">
          <div class="event-meta">
            <span>{{ event.event }}</span>
            <time :datetime="event.timestamp">{{ formatTime(event.timestamp) }}</time>
          </div>
          <p>{{ event.message }}</p>
          <pre v-if="Object.keys(event.data).length > 0">{{ JSON.stringify(event.data, null, 2) }}</pre>
        </div>
      </li>
    </ol>
  </section>
</template>
