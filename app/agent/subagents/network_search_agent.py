"""
网络搜索子智能体配置模块

将 app/prompt/prompts.yml 中的 tavily 配置与 internet_search 工具组装成
DeepAgents 可识别的字典式子智能体。主智能体后续会根据 description
决定是否把公开网络信息查询任务分派给它。
"""

from app.agent.middlewares import stop_repeated_tool_errors
from app.agent.prompts import sub_agents_content
from app.tools.tavily_tool import internet_search

# 字典式子智能体“五要素”组装：
# 1. name / description / system_prompt 全部来自 YAML，调优策略不用改 Python 代码
# 2. tools 严格遵循最小权限原则，只授予 internet_search
# 3. middleware 挂载全局工具错误熔断护栏，防止外部网络接口异常时反复重试烧 Token
# 4. 未显式指定 model 字段，运行时默认继承主智能体所使用的模型
network_search_agent = {
    "name": sub_agents_content["tavily"]["name"],
    "description": sub_agents_content["tavily"]["description"],
    "system_prompt": sub_agents_content["tavily"]["system_prompt"],
    "tools": [internet_search],
    "middleware": [stop_repeated_tool_errors],
}