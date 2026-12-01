<script setup lang="ts">
import {
  CloudServerOutlined,
  DatabaseOutlined,
  FileSearchOutlined
} from "@ant-design/icons-vue";
import type { Component } from "vue";

interface AgentNode {
  icon: Component;
  name: string;
  detail: string;
}

const agents: AgentNode[] = [
  {
    icon: CloudServerOutlined,
    name: "网络搜索助手",
    detail: "公开互联网检索，适合行业背景、公开趋势、外部资料"
  },
  {
    icon: DatabaseOutlined,
    name: "数据库查询助手",
    detail: "MySQL 表结构、商品信息、库存与销售数据查询"
  },
  {
    icon: FileSearchOutlined,
    name: "知识库助手",
    detail: "Chroma 本地向量知识库检索，覆盖内部 PDF、白皮书与研报"
  }
];
</script>

<template>
  <section class="console-panel topology-panel" aria-labelledby="topology-title">
    <div class="panel-heading">
      <div>
        <span class="panel-kicker">ROUTING MAP</span>
        <h2 id="topology-title">多智能体路由</h2>
      </div>
    </div>
    <div class="agent-hub">
      <div class="main-agent-node">
        <span>MAIN</span>
        <strong>调度主智能体</strong>
      </div>
      <div class="agent-links" aria-hidden="true">
        <span />
        <span />
        <span />
      </div>
      <div class="agent-node-list">
        <div v-for="agent in agents" :key="agent.name" class="agent-node">
          <div class="agent-node-icon">
            <component :is="agent.icon" aria-hidden="true" />
          </div>
          <div>
            <strong>{{ agent.name }}</strong>
            <p>{{ agent.detail }}</p>
          </div>
        </div>
      </div>
    </div>
  </section>
</template>
