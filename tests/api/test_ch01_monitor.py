# 保存为 test_ch01_monitor.py，在项目根目录执行: uv run python test_ch01_monitor.py
import asyncio
from app.api.context import reset_session_context, set_session_context, set_thread_context
from app.api.monitor import ConnectionManager, monitor


class FakeWebSocket:
    """内存版模拟 WebSocket，用于记录推送过来的监控事件"""

    def __init__(self, label: str):
        self.label = label
        self.received = []

    async def accept(self):
        pass

    async def send_json(self, payload):
        self.received.append(payload)


def sync_tool_in_worker_thread():
    """模拟 MySQL / Tavily 这类同步 @tool，在后台工作线程中上报进度"""
    monitor.report_tool("internet_search", {"query": "DeepAgents 0.7 中间件"})


async def main():
    # 1. 模拟 FastAPI lifespan：绑定当前主循环，自动挂载到全局 monitor 单例
    test_manager = ConnectionManager()
    test_manager.set_loop(asyncio.get_running_loop())

    tid = "demo-ws-01"
    ws_old = FakeWebSocket("旧连接")
    ws_new = FakeWebSocket("新连接")

    # 2. 模拟前端重连场景：旧连接先连，新连接顶替后，旧连接才延迟触发 disconnect
    await test_manager.connect(ws_old, tid)
    await test_manager.connect(ws_new, tid)
    test_manager.disconnect(ws_old, tid)
    assert test_manager.active_connections.get(tid) is ws_new, "旧连接断开不应误删新连接！"

    s_token = set_session_context("./app/output/session_demo")
    t_token = set_thread_context(tid)
    try:
        # 路径 A：主事件循环协程内上报（走 create_task）
        monitor.report_assistant("网络搜索助手", {"description": "检索最新特性"})

        # 路径 B：后台工作线程内上报（走 run_coroutine_threadsafe）
        await asyncio.to_thread(sync_tool_in_worker_thread)

        # 给事件循环一个微小时间片完成 send_json 调度
        await asyncio.sleep(0.05)

        print(f"\n新连接共收到 {len(ws_new.received)} 条监控事件：")
        for idx, item in enumerate(ws_new.received, start=1):
            print(f"  {idx}. [{item['event']}] {item['message']} -> data={item['data']}")

        assert [e["event"] for e in ws_new.received] == ["assistant_call", "tool_start"]
        assert len(ws_old.received) == 0
        print("\nMonitor 跨线程安全投递 + 陈旧连接防误删验证全部通过！")
    finally:
        reset_session_context(s_token, t_token)
        # 还原全局 monitor 绑定，避免影响后续测试脚本
        monitor.set_websocket_manager(None)


if __name__ == "__main__":
    asyncio.run(main())