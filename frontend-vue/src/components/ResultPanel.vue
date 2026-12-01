<script setup lang="ts">
import { CheckCircleOutlined, CopyOutlined } from "@ant-design/icons-vue";
import { Button, Empty, Tooltip } from "ant-design-vue";

defineProps<{
  result: string;
}>();

const emit = defineEmits<{
  (event: "copy"): void;
}>();

const simpleImage = Empty.PRESENTED_IMAGE_SIMPLE;
</script>

<template>
  <section class="console-panel result-panel" aria-labelledby="result-title">
    <div class="panel-heading">
      <div>
        <span class="panel-kicker">FINAL ANSWER</span>
        <h2 id="result-title">最终回复</h2>
      </div>
      <Tooltip v-if="result" title="复制最终回复">
        <Button
          aria-label="复制最终回复"
          class="icon-button"
          shape="circle"
          @click="emit('copy')"
        >
          <template #icon>
            <CopyOutlined />
          </template>
        </Button>
      </Tooltip>
      <CheckCircleOutlined v-else class="panel-heading-icon" aria-hidden="true" />
    </div>

    <pre v-if="result" class="result-console">{{ result }}</pre>
    <div v-else class="compact-empty">
      <Empty
        description="任务完成后会在这里显示最终回答"
        :image="simpleImage"
      />
    </div>
  </section>
</template>
