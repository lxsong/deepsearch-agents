<script setup lang="ts">
import { InboxOutlined, UploadOutlined } from "@ant-design/icons-vue";
import { Button, UploadDragger } from "ant-design-vue";
import type { UploadChangeParam, UploadFile } from "ant-design-vue";
import { ref } from "vue";
import type { UploadedItem } from "../types";

defineProps<{
  isUploading: boolean;
  uploadedItems: UploadedItem[];
}>();

const emit = defineEmits<{
  (event: "upload", items: UploadedItem[]): void;
}>();

const stagedItems = ref<UploadedItem[]>([]);

function toUploadedItem(file: UploadFile): UploadedItem | null {
  if (!file.originFileObj) {
    return null;
  }

  return {
    uid: file.uid,
    name: file.name,
    size: file.size || 0,
    raw: file.originFileObj as File
  };
}

function handleChange(info: UploadChangeParam<UploadFile>) {
  stagedItems.value = info.fileList
    .map(toUploadedItem)
    .filter((item): item is UploadedItem => Boolean(item));
}
</script>

<template>
  <section class="console-panel upload-panel" aria-labelledby="upload-title">
    <div class="panel-heading">
      <div>
        <span class="panel-kicker">SESSION INPUT</span>
        <h2 id="upload-title">上传附件</h2>
      </div>
    </div>

    <UploadDragger
      multiple
      :before-upload="() => false"
      class="upload-dropzone"
      @change="handleChange"
    >
      <p class="ant-upload-drag-icon">
        <InboxOutlined />
      </p>
      <p class="ant-upload-text">拖拽文件到会话输入区</p>
      <p class="ant-upload-hint">支持 PDF、DOCX、Markdown、文本等后端可解析文件</p>
    </UploadDragger>

    <Button
      block
      class="secondary-action"
      :loading="isUploading"
      @click="emit('upload', stagedItems)"
    >
      <template #icon>
        <UploadOutlined />
      </template>
      上传到当前会话
    </Button>

    <ul
      v-if="uploadedItems.length > 0"
      class="uploaded-list"
      aria-label="已上传文件"
    >
      <li v-for="item in uploadedItems" :key="`${item.uid}-${item.name}`">
        {{ item.name }}
      </li>
    </ul>
  </section>
</template>
