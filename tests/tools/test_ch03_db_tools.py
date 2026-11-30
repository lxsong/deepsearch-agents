# 保存为 test_ch03_db_tools.py，在项目根目录执行: uv run python test_ch03_db_tools.py
import json
from app.tools.db_tools import execute_sql_query, get_table_data, list_sql_tables


def main():
    print("===== 第 1 步：发现数据库中的所有表 =====")
    tables_res = list_sql_tables.invoke({})
    print(tables_res)
    assert "drugs" in tables_res and "sales_records" in tables_res

    print("\n===== 第 2 步：预览 drugs 表数据，并实测 CSV vs JSON 字符开销 =====")
    csv_text = get_table_data.invoke({"table_name": "drugs"})
    lines = csv_text.splitlines()
    print("表头与前 3 行预览：")
    for line in lines[:4]:
        print(" ", line[:95] + ("..." if len(line) > 95 else ""))

    # 把同样的表数据转成 JSON 对比字符数
    headers = lines[0].split(",")
    json_rows = [dict(zip(headers, row.split(","))) for row in lines[1:]]
    json_text = json.dumps(json_rows, ensure_ascii=False)
    saved_pct = (1 - len(csv_text) / len(json_text)) * 100
    print(f"\nToken 压缩直观对比 -> CSV: {len(csv_text)} 字符 | JSON: {len(json_text)} 字符 (节省约 {saved_pct:.1f}%)")

    print("\n===== 第 3 步：执行多表 JOIN 聚合 SQL，核算心血管 Top 3 标准答案 =====")
    sql = """
        SELECT d.generic_name, d.brand_name, SUM(s.total_amount) AS total_sales
        FROM drugs d
        JOIN sales_records s ON d.drug_id = s.drug_id
        WHERE d.therapeutic_area = '心血管'
        GROUP BY d.drug_id, d.generic_name, d.brand_name
        ORDER BY total_sales DESC
        LIMIT 3
    """
    agg_result = execute_sql_query.invoke({"query": sql.strip()})
    print(agg_result)
    assert "硫酸氢氯吡格雷片" in agg_result and "82200" in agg_result
    print("\n三步查库工具独立演练通过！")


if __name__ == "__main__":
    main()