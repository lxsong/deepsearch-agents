"""
Chroma 知识库子智能体配置模块

将 app/prompt/prompts.yml 中的 chroma 配置与 Chroma 向量检索工具组装成
DeepAgents 可识别的字典式子智能体。主智能体后续会根据 description
决定是否把企业内部非结构化文档查询任务分派给它。
"""

from app.agent.middlewares import stop_repeated_tool_errors
from app.agent.prompts import sub_agents_content
from app.tools.chroma_tools import list_knowledge_bases, search_knowledge_base

# Chroma 知识库子智能体处理内部非结构化文档，与网络搜索助手、数据库查询助手形成互补
# 它遵循“先查可用知识库列表 -> 再按需执行多角度向量检索”的工作顺序
# tools 列表声明该子智能体可以发现本地知识库集合，并执行 Top-K 语义相似度召回
# middleware 挂载工具错误熔断护栏，防止模型反复传入错误知识库名导致死循环
knowledge_base_agent = {
    "name": sub_agents_content["chroma"]["name"],
    "description": sub_agents_content["chroma"]["description"],
    "system_prompt": sub_agents_content["chroma"]["system_prompt"],
    "tools": [list_knowledge_bases, search_knowledge_base],
    "middleware": [stop_repeated_tool_errors],
}
