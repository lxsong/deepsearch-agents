<script setup lang="ts">
import {
  DownloadOutlined,
  FileMarkdownOutlined,
  FilePdfOutlined,
  FileTextOutlined,
  ReloadOutlined
} from "@ant-design/icons-vue";
import { Button, Empty, Tooltip } from "ant-design-vue";
import { getDownloadUrl } from "../lib/api";
import type { OutputFile } from "../types";

defineProps<{
  files: OutputFile[];
  sessionPath: string;
}>();

const emit = defineEmits<{
  (event: "refresh"): void;
}>();

const simpleImage = Empty.PRESENTED_IMAGE_SIMPLE;

function formatBytes(value: number): string {
  if (value < 1024) {
    return `${value} B`;
  }
  if (value < 1024 * 1024) {
    return `${(value / 1024).toFixed(1)} KB`;
  }
  return `${(value / 1024 / 1024).toFixed(1)} MB`;
}

function formatMtime(value: number): string {
  const date = new Date(value * 1000);
  if (Number.isNaN(date.getTime())) {
    return "未知时间";
  }
  return date.toLocaleString("zh-CN", {
    hour12: false,
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit"
  });
}
</script>

<template>
  <section class="console-panel file-panel" aria-labelledby="file-title">
    <div class="panel-heading">
      <div>
        <span class="panel-kicker">ARTIFACTS</span>
        <h2 id="file-title">输出文件</h2>
      </div>
      <Tooltip title="刷新文件列表">
        <Button
          aria-label="刷新文件列表"
          class="icon-button"
          shape="circle"
          @click="emit('refresh')"
        >
          <template #icon>
            <ReloadOutlined />
          </template>
        </Button>
      </Tooltip>
    </div>

    <p v-if="sessionPath" class="path-readout">{{ sessionPath }}</p>

    <div v-if="files.length === 0" class="compact-empty">
      <Empty description="暂无输出产物" :image="simpleImage" />
    </div>

    <ul v-else class="file-list">
      <li v-for="file in files" :key="file.path" class="file-item">
        <div class="file-icon">
          <FilePdfOutlined v-if="file.name.endsWith('.pdf')" aria-hidden="true" />
          <FileMarkdownOutlined v-else-if="file.name.endsWith('.md')" aria-hidden="true" />
          <FileTextOutlined v-else aria-hidden="true" />
        </div>
        <div class="file-copy">
          <strong :title="file.name">{{ file.name }}</strong>
          <span>
            {{ formatBytes(file.size) }} · {{ formatMtime(file.mtime) }}
          </span>
        </div>
        <Tooltip title="下载">
          <Button
            :aria-label="`下载 ${file.name}`"
            class="icon-button"
            :href="getDownloadUrl(file.path)"
            shape="circle"
          >
            <template #icon>
              <DownloadOutlined />
            </template>
          </Button>
        </Tooltip>
      </li>
    </ul>
  </section>
</template>
