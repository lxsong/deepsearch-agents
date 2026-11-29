"""
请求上下文管理模块

负责在异步请求链路中保存当前任务的 thread_id 和 session_dir
工具、智能体和监控模块可以在深层调用中读取这些值，而不需要层层传参
"""

from contextvars import ContextVar, Token
from typing import Optional

# 协程级上下文变量：默认 None，避免脚本独立调试时报错
_session_dir_ctx: ContextVar[Optional[str]] = ContextVar(
    "session_dir",
    default=None,
)
_thread_id_ctx: ContextVar[Optional[str]] = ContextVar(
    "thread_id",
    default=None,
)


def set_session_context(path: str) -> Token[Optional[str]]:
    """设置当前请求链路的会话工作目录，返回用于 reset 的 Token"""
    return _session_dir_ctx.set(path)


def get_session_context() -> Optional[str]:
    """读取当前请求链路的会话工作目录；未设置时返回 None"""
    return _session_dir_ctx.get()


def set_thread_context(thread_id: str) -> Token[Optional[str]]:
    """设置当前请求链路的 thread_id（连接前端 WS、LangGraph 记忆与中间件状态）"""
    return _thread_id_ctx.set(thread_id)


def get_thread_context() -> Optional[str]:
    """读取当前请求链路的 thread_id"""
    return _thread_id_ctx.get()


def reset_session_context(
    session_token: Token[Optional[str]],
    thread_token: Optional[Token[Optional[str]]] = None,
) -> None:
    """用 Token 精确恢复上下文到 set 之前的状态，防止任务结束后残留脏数据"""
    _session_dir_ctx.reset(session_token)
    if thread_token is not None:
        _thread_id_ctx.reset(thread_token)