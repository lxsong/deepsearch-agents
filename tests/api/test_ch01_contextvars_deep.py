# 保存为 test_ch01_contextvars_deep.py，在项目根目录执行: uv run python test_ch01_contextvars_deep.py
import asyncio
import threading

from app.api.context import (
    get_session_context,
    get_thread_context,
    reset_session_context,
    set_session_context,
    set_thread_context,
)

# 两种反面教材：普通全局变量 & 线程局部变量
GLOBAL_TID = None
THREAD_LOCAL = threading.local()


def sync_tool_in_thread_pool() -> tuple[str, str | None]:
    """模拟 MySQL / Tavily 这类同步 @tool，在后台工作线程中读取 ContextVar"""
    return threading.current_thread().name, get_thread_context()


async def simulate_user(user_name: str, tid: str, delay: float):
    global GLOBAL_TID

    # 同时写入三种存储方式
    GLOBAL_TID = tid
    THREAD_LOCAL.tid = tid
    s_token = set_session_context(f"app/output/session_{tid}")
    t_token = set_thread_context(tid)

    try:
        # 模拟等待大模型 I/O，此时同一主线程会切换去运行另一个用户的协程
        await asyncio.sleep(delay)

        # 1. 恢复执行后，对比三种方式的读取结果
        print(
            f"[{user_name}] 主协程恢复 | "
            f"Global={GLOBAL_TID:<8} | "
            f"threading.local={THREAD_LOCAL.tid:<8} | "
            f"ContextVar={get_thread_context():<8} | "
            f"dir={get_session_context()}"
        )
        assert get_thread_context() == tid, "ContextVar 不应发生串台！"

        # 2. 验证同步工具被切到后台工作线程时，ContextVar 快照是否自动带过去
        worker_name, tid_in_worker = await asyncio.to_thread(sync_tool_in_thread_pool)
        print(f"[{user_name}] 后台线程池 ({worker_name}) 内读到 ContextVar={tid_in_worker}")
        assert tid_in_worker == tid, "跨线程池读取 ContextVar 失败！"
    finally:
        # 3. 用 Token 精确复位，防止脏上下文残留
        reset_session_context(s_token, t_token)


async def main():
    print(f"当前 FastAPI 模拟主线程: {threading.current_thread().name}\n")
    # 用户 A 等待 0.25s，期间用户 B 在同一线程里插队写入并先结束，也就是"把 A 和 B 同时丢进事件循环并发跑，等两个都结束再继续
    # simulate_user(...) 调用这个协程函数，返回一个协程对象（注意：此时还没开始执行）
    # asyncio.gather(...) 把两个协程对象打包，一起丢进事件循环并发运行
    # await # 挂起 main，等这两个协程全部结束才继续往下走
    await asyncio.gather(
        simulate_user("用户A", "sess_A", delay=0.25),
        simulate_user("用户B", "sess_B", delay=0.05),
    )

    assert get_thread_context() is None and get_session_context() is None
    print("\n结论：用户 A 醒来时 Global 与 threading.local 全部被 B 污染成 sess_B；")
    print("只有 ContextVar 在主协程与后台工作线程中全程零串台，并在 finally 中干净复位！")


if __name__ == "__main__":
    asyncio.run(main())