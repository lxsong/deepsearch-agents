<script setup lang="ts">
import {
  PaperClipOutlined,
  PlusOutlined,
  SendOutlined,
  StopOutlined
} from "@ant-design/icons-vue";
import { Button, Tooltip, Upload } from "ant-design-vue";
import type { UploadChangeParam, UploadFile } from "ant-design-vue";
import { computed } from "vue";
import type { UploadedItem } from "../types";

const props = defineProps<{
  isCancelling: boolean;
  isRunning: boolean;
  isUploading: boolean;
  query: string;
  stagedItems: UploadedItem[];
  uploadedItems: UploadedItem[];
}>();

const emit = defineEmits<{
  (event: "new-session"): void;
  (event: "cancel"): void;
  (event: "update:query", value: string): void;
  (event: "submit"): void;
  (event: "upload", items: UploadedItem[]): void;
  (event: "update:stagedItems", items: UploadedItem[]): void;
}>();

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

function uniqueUploadedItems(items: UploadedItem[]): UploadedItem[] {
  const names = new Set<string>();
  return items.filter((item) => {
    if (names.has(item.name)) {
      return false;
    }
    names.add(item.name);
    return true;
  });
}

const hasStagedFiles = computed(() => props.stagedItems.length > 0);
const canSubmit = computed(() => props.query.trim().length > 0);

function handleAttachmentChange(info: UploadChangeParam<UploadFile>) {
  const fileList = info.fileList.length > 0 ? info.fileList : [info.file];
  const nextItems = uniqueUploadedItems(
    fileList
      .map(toUploadedItem)
      .filter((item): item is UploadedItem => Boolean(item))
  );

  if (nextItems.length === 0) {
    return;
  }

  emit("update:stagedItems", nextItems);
  emit("upload", nextItems);
}

function handleInput(event: Event) {
  const target = event.target as HTMLTextAreaElement;
  emit("update:query", target.value);
}

function handleKeyDown(event: KeyboardEvent) {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    emit("submit");
  }
}
</script>

<template>
  <section class="chat-composer" aria-label="发送研搜任务">
    <div
      v-if="uploadedItems.length > 0"
      class="attachment-strip"
      aria-label="当前会话附件"
    >
      <span
        v-for="item in uploadedItems"
        :key="`${item.uid}-${item.name}`"
        class="attachment-pill"
      >
        <PaperClipOutlined aria-hidden="true" />
        {{ item.name }}
      </span>
    </div>

    <div
      v-if="hasStagedFiles"
      class="attachment-strip"
      aria-label="待上传附件"
    >
      <span
        v-for="item in stagedItems"
        :key="item.uid"
        class="attachment-pill attachment-pill--pending"
      >
        <PaperClipOutlined aria-hidden="true" />
        {{ item.name }}
      </span>
      <span v-if="isUploading" class="attachment-uploading">附着中...</span>
    </div>

    <div class="composer-shell">
      <textarea
        aria-label="研搜任务"
        :disabled="isRunning"
        :value="query"
        placeholder="向 DeepSearch Agents 发送任务..."
        @input="handleInput"
        @keydown="handleKeyDown"
      />

      <div class="composer-toolbar">
        <div class="composer-left-actions">
          <Tooltip title="新建会话">
            <Button
              aria-label="新建会话"
              class="composer-icon-button"
              shape="circle"
              @click="emit('new-session')"
            >
              <template #icon>
                <PlusOutlined />
              </template>
            </Button>
          </Tooltip>
          <Upload
            :before-upload="() => false"
            :file-list="[]"
            multiple
            :show-upload-list="false"
            @change="handleAttachmentChange"
          >
            <Tooltip title="选择附件">
              <Button
                aria-label="选择附件"
                class="composer-icon-button"
                :disabled="isRunning || isUploading"
                shape="circle"
              >
                <template #icon>
                  <PaperClipOutlined />
                </template>
              </Button>
            </Tooltip>
          </Upload>
        </div>

        <Tooltip :title="isRunning ? '取消当前任务' : '发送任务'">
          <Button
            :aria-label="isRunning ? '取消当前任务' : '发送任务'"
            :class="isRunning ? 'send-button send-button--cancel' : 'send-button'"
            :disabled="isRunning ? isCancelling : !canSubmit"
            :loading="isCancelling"
            shape="circle"
            type="primary"
            @click="isRunning ? emit('cancel') : emit('submit')"
          >
            <template #icon>
              <StopOutlined v-if="isRunning" />
              <SendOutlined v-else />
            </template>
          </Button>
        </Tooltip>
      </div>
    </div>
  </section>
</template>
