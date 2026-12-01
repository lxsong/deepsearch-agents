<script setup lang="ts">
import {
  BranchesOutlined,
  CheckCircleOutlined,
  ClockCircleOutlined,
  CloseCircleOutlined,
  DownloadOutlined,
  FileMarkdownOutlined,
  FilePdfOutlined,
  FileSearchOutlined,
  FileTextOutlined,
  StopOutlined,
  ToolOutlined
} from "@ant-design/icons-vue";
import { Button, Tooltip } from "ant-design-vue";
import { computed, onUnmounted, ref, watch } from "vue";
import { getDownloadUrl } from "../lib/api";
import type { MonitorMessage, OutputFile } from "../types";
import MarkdownRenderer from "./MarkdownRenderer.vue";

const props = defineProps<{
  events: MonitorMessage[];
  files: OutputFile[];
  isRunning: boolean;
  result: string;
  timestamp: string;
}>();

const now = ref(Date.now());
const timelineRef = ref<HTMLOListElement | null>(null);
let timer: number | undefined;

function clearDurationTimer() {
  if (timer !== undefined) {
    window.clearInterval(timer);
    timer = undefined;
  }
}

watch(
  () => props.isRunning,
  (running) => {
    clearDurationTimer();
    if (!running) {
      return;
    }

    now.value = Date.now();
    timer = window.setInterval(() => {
      now.value = Date.now();
    }, 1000);
  },
  { immediate: true }
);

watch(
  () => props.events.length,
  () => {
    const timelineNode = timelineRef.value;
    if (!timelineNode) {
      return;
    }

    window.requestAnimationFrame(() => {
      timelineNode.scrollTop = timelineNode.scrollHeight;
    });
  }
);

onUnmounted(() => {
  clearDurationTimer();
});

function formatTime(value: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return "--:--";
  }
  return date.toLocaleTimeString("zh-CN", {
    hour12: false,
    hour: "2-digit",
    minute: "2-digit"
  });
}

function formatBytes(value: number): string {
  if (value < 1024) {
    return `${value} B`;
  }
  if (value < 1024 * 1024) {
    return `${(value / 1024).toFixed(1)} KB`;
  }
  return `${(value / 1024 / 1024).toFixed(1)} MB`;
}

function parseTime(value: string): number | null {
  const time = new Date(value).getTime();
  return Number.isNaN(time) ? null : time;
}

function formatDuration(value: number): string {
  const totalSeconds = Math.max(0, Math.floor(value / 1000));
  const hours = Math.floor(totalSeconds / 3600);
  const minutes = Math.floor((totalSeconds % 3600) / 60);
  const seconds = totalSeconds % 60;
  const paddedMinutes = String(minutes).padStart(2, "0");
  const paddedSeconds = String(seconds).padStart(2, "0");

  if (hours > 0) {
    return `${hours}:${paddedMinutes}:${paddedSeconds}`;
  }
  return `${paddedMinutes}:${paddedSeconds}`;
}

function getLastEventTime(events: MonitorMessage[], eventName?: string): number | null {
  for (let index = events.length - 1; index >= 0; index -= 1) {
    const event = events[index];
    if (!eventName || event.event === eventName) {
      return parseTime(event.timestamp);
    }
  }
  return null;
}

const durationLabel = computed(() => {
  const startedAt =
    (props.events[0] ? parseTime(props.events[0].timestamp) : null) ??
    parseTime(props.timestamp) ??
    now.value;
  const finishedAt =
    getLastEventTime(props.events, "task_result") ??
    (!props.isRunning ? getLastEventTime(props.events) : null) ??
    now.value;
  return formatDuration(finishedAt - startedAt);
});

const isCancelled = computed(() =>
  props.events.some((event) => event.event === "task_cancelled")
);

const syncLabel = computed(() =>
  props.isRunning
    ? `生成中 · 思考 ${durationLabel.value}`
    : `${isCancelled.value ? "已取消" : "已同步"} · 用时 ${durationLabel.value}`
);
</script>

<template>
  <article class="chat-message chat-message--assistant">
    <div class="message-avatar">AI</div>
    <div class="message-bubble">
      <div class="message-meta">
        <span>DeepSearch Agents</span>
        <time>{{ syncLabel }}</time>
      </div>

      <details
        class="thinking-block"
        :open="isRunning || events.length > 0"
      >
        <summary>
          <span>
            <BranchesOutlined aria-hidden="true" />
            深度研搜过程
          </span>
          <strong>{{ events.length }}</strong>
        </summary>

        <div v-if="events.length === 0" class="thinking-empty">
          <ClockCircleOutlined aria-hidden="true" />
          等待后端推送执行事件
        </div>

        <ol v-else ref="timelineRef" class="thinking-timeline">
          <li
            v-for="(event, index) in events"
            :key="`${event.timestamp}-${index}`"
            :class="`thinking-event thinking-event--${event.event}`"
          >
            <span class="thinking-event-icon">
              <BranchesOutlined v-if="event.event === 'assistant_call'" aria-hidden="true" />
              <ToolOutlined v-else-if="event.event === 'tool_start'" aria-hidden="true" />
              <FileSearchOutlined v-else-if="event.event === 'session_created'" aria-hidden="true" />
              <CheckCircleOutlined v-else-if="event.event === 'task_result'" aria-hidden="true" />
              <StopOutlined v-else-if="event.event === 'task_cancelled'" aria-hidden="true" />
              <CloseCircleOutlined v-else-if="event.event === 'error'" aria-hidden="true" />
              <ClockCircleOutlined v-else aria-hidden="true" />
            </span>
            <div>
              <div class="thinking-event-meta">
                <span>{{ event.event }}</span>
                <time :datetime="event.timestamp">
                  {{ formatTime(event.timestamp) }}
                </time>
              </div>
              <p>{{ event.message }}</p>
              <code
                v-if="event.event === 'assistant_call' || event.event === 'tool_start'"
              >
                {{ JSON.stringify(event.data) }}
              </code>
            </div>
          </li>
        </ol>
      </details>

      <div v-if="result" class="assistant-answer">
        <MarkdownRenderer :content="result" />
      </div>
      <div v-else class="assistant-answer assistant-answer--pending">
        <div
          v-if="isRunning"
          class="thinking-loader"
          aria-live="polite"
          aria-label="正在生成回复"
        >
          <div class="loader-status">
            <span class="loader-pulse" aria-hidden="true" />
            <strong>正在研搜</strong>
            <span class="loader-duration">已思考 {{ durationLabel }}</span>
            <span class="loader-dots" aria-hidden="true">
              <i />
              <i />
              <i />
            </span>
          </div>
          <div class="loader-track" aria-hidden="true" />
          <ul class="loader-steps" aria-hidden="true">
            <li>理解问题</li>
            <li>调度工具</li>
            <li>汇总答案</li>
          </ul>
        </div>
        <template v-else>
          任务完成后会在这里显示最终回复。
        </template>
      </div>

      <details
        class="thinking-block artifact-block"
        :open="files.length > 0"
      >
        <summary>
          <span>
            <FileSearchOutlined aria-hidden="true" />
            输出文件
          </span>
          <strong>{{ files.length }}</strong>
        </summary>

        <div v-if="files.length === 0" class="artifact-empty">
          <FileSearchOutlined aria-hidden="true" />
          暂无输出文件
        </div>

        <div v-else class="artifact-shelf">
          <div
            v-for="file in files"
            :key="file.path"
            class="artifact-card"
          >
            <span class="artifact-icon">
              <FilePdfOutlined v-if="file.name.endsWith('.pdf')" aria-hidden="true" />
              <FileMarkdownOutlined v-else-if="file.name.endsWith('.md')" aria-hidden="true" />
              <FileTextOutlined v-else aria-hidden="true" />
            </span>
            <div class="artifact-copy">
              <strong :title="file.name">{{ file.name }}</strong>
              <span>{{ formatBytes(file.size) }}</span>
            </div>
            <Tooltip title="下载">
              <Button
                :aria-label="`下载 ${file.name}`"
                class="artifact-download"
                :href="getDownloadUrl(file.path)"
                shape="circle"
              >
                <template #icon>
                  <DownloadOutlined />
                </template>
              </Button>
            </Tooltip>
          </div>
        </div>
      </details>
    </div>
  </article>
</template>
