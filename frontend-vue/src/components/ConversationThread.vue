<script setup lang="ts">
import {
  CloudServerOutlined,
  DatabaseOutlined,
  FileMarkdownOutlined,
  FileSearchOutlined,
  FileTextOutlined
} from "@ant-design/icons-vue";
import type { Component } from "vue";
import type { ChatTurn } from "../types";
import AssistantMessage from "./AssistantMessage.vue";

defineProps<{
  turns: ChatTurn[];
}>();

const emit = defineEmits<{
  (event: "use-example", prompt: string): void;
}>();

interface TaskExample {
  tool: string;
  title: string;
  prompt: string;
  icon: Component;
}

const TASK_EXAMPLES: TaskExample[] = [
  {
    tool: "网络搜索工具",
    title: "联网趋势研判",
    prompt:
      "请使用网络搜索工具，检索 2026 年跨境电商 AI 客服趋势，列出 5 条关键变化，并附上来源链接。",
    icon: CloudServerOutlined
  },
  {
    tool: "数据库查询工具",
    title: "药品库存排查",
    prompt:
      "请使用数据库查询工具，查询库存大于 100 的药品，按库存量升序列出药品名称、批次号、仓库位置和过期日期。",
    icon: DatabaseOutlined
  },
  {
    tool: "Chroma 知识库",
    title: "内部文档检索",
    prompt:
      "请使用知识库助手，查询公司内部白皮书中关于数字人电商直播与品类策略的内容，并整理成三条可执行建议。",
    icon: FileSearchOutlined
  },
  {
    tool: "文件读取工具",
    title: "上传文件分析",
    prompt:
      "请使用文件读取工具，读取我上传的文件，提炼核心观点、风险点和待补充信息，并给出下一步分析计划。",
    icon: FileTextOutlined
  },
  {
    tool: "Markdown/PDF 工具",
    title: "生成交付报告",
    prompt:
      "请使用 Markdown 文档生成工具和 Markdown 转 PDF 工具，基于本次调研结果生成一份 Markdown 报告，并转换成 PDF 保存到当前工作目录。",
    icon: FileMarkdownOutlined
  }
];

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
</script>

<template>
  <div v-if="turns.length === 0" class="conversation-empty">
    <div class="empty-examples">
      <div class="empty-examples-copy">
        <span class="panel-kicker">TASK EXAMPLES</span>
        <h3>选择一个工具任务开始</h3>
        <p>
          每个示例会触发不同工具路径，执行轨迹和输出文件会直接出现在对话里。
        </p>
      </div>

      <div class="example-grid" aria-label="研搜任务示例">
        <button
          v-for="example in TASK_EXAMPLES"
          :key="example.tool"
          class="example-card"
          type="button"
          @click="emit('use-example', example.prompt)"
        >
          <span class="example-icon">
            <component :is="example.icon" aria-hidden="true" />
          </span>
          <span class="example-copy">
            <span>{{ example.tool }}</span>
            <strong>{{ example.title }}</strong>
            <small>{{ example.prompt }}</small>
          </span>
        </button>
      </div>
    </div>
  </div>

  <div v-else class="conversation-thread" aria-label="聊天消息流">
    <div v-for="turn in turns" :key="turn.id" class="conversation-turn">
      <article class="chat-message chat-message--user">
        <div class="message-bubble">
          <div class="message-meta">
            <span>你</span>
            <time :datetime="turn.timestamp">
              {{ formatTime(turn.timestamp) }}
            </time>
          </div>
          <p>{{ turn.content }}</p>
        </div>
      </article>
      <AssistantMessage
        :events="turn.events"
        :files="turn.files"
        :is-running="turn.isRunning"
        :result="turn.result"
        :timestamp="turn.timestamp"
      />
    </div>
  </div>
</template>
