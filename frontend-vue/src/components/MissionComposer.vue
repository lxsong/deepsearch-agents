<script setup lang="ts">
import { PlayCircleOutlined, ThunderboltOutlined } from "@ant-design/icons-vue";
import { Button, Textarea } from "ant-design-vue";

defineProps<{
  query: string;
  isRunning: boolean;
}>();

const emit = defineEmits<{
  (event: "update:query", value: string): void;
  (event: "submit"): void;
}>();

const presets = [
  "从网络搜索助手中查询机器人信息，然后生成 Markdown 和 PDF 文件。",
  "结合内部知识库和公开资料，整理 2026 年金融电商 AI 应用分析报告，并生成 Markdown。",
  "查询数据库中的商品销售与库存信息，分析重点商品机会，并输出研究结论。"
];
</script>

<template>
  <section class="console-panel composer-panel" aria-labelledby="composer-title">
    <div class="panel-heading">
      <div>
        <span class="panel-kicker">MISSION INPUT</span>
        <h2 id="composer-title">发起研搜任务</h2>
      </div>
      <ThunderboltOutlined class="panel-heading-icon" aria-hidden="true" />
    </div>

    <Textarea
      aria-label="研搜任务"
      class="mission-textarea"
      :value="query"
      placeholder="输入要交给 DeepAgents 的任务，例如：查询机器人信息，并生成 Markdown 和 PDF 文件。"
      :auto-size="{ minRows: 7, maxRows: 12 }"
      :disabled="isRunning"
      @update:value="(value: string) => emit('update:query', value)"
    />

    <div class="preset-grid" aria-label="任务模板">
      <button
        v-for="preset in presets"
        :key="preset"
        class="preset-chip"
        type="button"
        :disabled="isRunning"
        @click="emit('update:query', preset)"
      >
        {{ preset }}
      </button>
    </div>

    <Button
      block
      class="launch-button"
      :disabled="isRunning"
      :loading="isRunning"
      size="large"
      type="primary"
      @click="emit('submit')"
    >
      <template #icon>
        <PlayCircleOutlined />
      </template>
      {{ isRunning ? "任务执行中" : "启动主智能体" }}
    </Button>
  </section>
</template>
