"""
MySQL 数据库查询工具模块（核心结构精讲）
位置：app/tools/db_tools.py
"""
import os
from dotenv import load_dotenv
from langchain_core.tools import tool
from mysql.connector import Error, connect
from app.api.monitor import monitor

load_dotenv()


def get_db_config():
    """集中读取环境变量并校验核心参数，避免三个工具各自重复解析"""
    config = {
        "host": os.getenv("MYSQL_HOST", "localhost"),
        "port": int(os.getenv("MYSQL_PORT", "3306")),
        "user": os.getenv("MYSQL_USER"),
        "password": os.getenv("MYSQL_PASSWORD"),
        "database": os.getenv("MYSQL_DATABASE"),
        "charset": os.getenv("MYSQL_CHARSET", "utf8mb4"),
        "collation": os.getenv("MYSQL_COLLATION", "utf8mb4_unicode_ci"),
        "autocommit": True,
        "sql_mode": os.getenv("MYSQL_SQL_MODE", "TRADITIONAL"),
    }
    # 过滤值为 None 的可选键，防止 mysql.connector 连接报错
    config = {k: v for k, v in config.items() if v is not None}

    missing_keys = [k for k in ("user", "password", "database") if k not in config]
    if missing_keys:
        raise ValueError(f"缺失数据库核心配置：{', '.join(missing_keys)}")
    return config


@tool
def list_sql_tables() -> str:
    """查询当前数据库中所有可用表名"""
    monitor.report_tool(tool_name="数据库表名查询工具：list_sql_tables", args={})
    config = get_db_config()
    try:
        # 双层 with 自动释放 cursor 与 conn，彻底杜绝连接泄漏
        with connect(**config) as conn:
            with conn.cursor() as cursor:
                cursor.execute("SHOW TABLES")
                tables = cursor.fetchall()
                if not tables:
                    return "没有可用的表"
                table_names = [table[0] for table in tables]
                return f"可用的表有：{', '.join(table_names)}"
    except Error as e:
        # 捕获数据库异常并转为中文软错误字符串返回给模型，不直接炸断执行链
        return f"查询出现异常：{str(e)}"


@tool
def get_table_data(table_name) -> str:
    """查询指定表的前 100 行数据，返回紧凑的 CSV 格式（首行为列名）"""
    monitor.report_tool(
        tool_name="数据库表数据查询工具：get_table_data",
        args={"table_name": table_name},
    )
    config = get_db_config()
    try:
        with connect(**config) as conn:
            with conn.cursor() as cursor:
                # 教学演示直接拼接表名；生产环境请务必按第 3 小节加白名单校验
                cursor.execute(f"SELECT * FROM {table_name} LIMIT 100")
                description = cursor.description
                if not description:
                    return f"数据表 {table_name} 暂无数据。"
                columns = [desc[0] for desc in description]
                rows = cursor.fetchall()
                results = [",".join(map(str, row)) for row in rows]
                return f"{','.join(columns)}\n" + "\n".join(results)
    except Error as e:
        return f"查询出现异常：{str(e)}"


@tool
def execute_sql_query(query) -> str:
    """执行自定义 SQL 查询（多表 JOIN、筛选、GROUP BY 聚合），返回 CSV 格式数据"""
    monitor.report_tool(
        tool_name="数据库表数据查询工具：execute_sql_query",
        args={"query": query},
    )
    config = get_db_config()
    try:
        with connect(**config) as conn:
            with conn.cursor() as cursor:
                cursor.execute(query)
                description = cursor.description
                if not description:
                    return f"执行自定义 SQL 语句没有查询结果，SQL 为：{query}"
                columns = [desc[0] for desc in description]
                rows = cursor.fetchall()
                results = [",".join(map(str, row)) for row in rows]
                return f"{','.join(columns)}\n" + "\n".join(results)
    except Error as e:
        return f"查询出现异常：{str(e)}"