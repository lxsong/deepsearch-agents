"""
第 5 章端到端综合验收脚本（极省 Token 版）：
完整验证：上传附件迁移 -> ModelRouterMiddleware 切 qwen-max -> read_file_content 读提纲 ->
调度数据库助手查真值 -> generate_markdown 写简报 -> convert_md_to_pdf 转中文 PDF！

前置条件：Docker MySQL 容器已启动，.env 中已配置阿里云百炼 API Key。
运行命令：uv run python verify_ch05_main_agent_e2e.py
"""
import asyncio
from app.agent.main_agent import project_root_path, run_deep_agent


async def main():
    session_id = "ch05_e2e_demo"

    # 1. 模拟前端 POST /api/upload：放置一份极简提纲（明确声明非长研报，把输出压在 120 字内）
    upload_dir = project_root_path / "updated" / f"session_{session_id}"
    upload_dir.mkdir(parents=True, exist_ok=True)
    brief_file = upload_dir / "调研提纲.txt"
    brief_file.write_text(
        "【极简测试快报要求（非正式长研报，总字数严格控制在 120 字以内）】\n"
        "1. 标题必须为《药品库基础盘点快报》；\n"
        "2. 正文只需用 2 条简短要点列出业务表名称和药品总数；\n"
        "3. 末尾必须附上一句固定落款：'——深度研搜多智能体系统自动生成'。\n",
        encoding="utf-8",
    )
    print(f"[模拟上传完成] 测试附件路径 -> {brief_file}\n")

    # 2. 调用真实异步主入口 run_deep_agent()：
    #    - 仅单表极简查询，避免拉取 100 行大表预览
    #    - 要求完成后只用 1 句话汇报文件名，禁止复述正文省输出 Token
    query = (
        "请先读取我上传的 `调研提纲.txt`，然后只调度数据库查询助手查一下数据库有哪些业务表、"
        "以及 drugs 表共有多少种药品；严格按提纲要求生成一份不超过 120 字的极简 Markdown 文件 "
        "`drug_brief.md`，再转换为 PDF `drug_brief.pdf`。"
        "全部完成后只用 1 句话告知已生成的文件名即可，不要复述文档正文。"
    )
    await run_deep_agent(query, session_id)

    # 3. 核验 app/output/session_ch05_e2e_demo/ 下的全部产物与内容准确性
    out_dir = project_root_path / "output" / f"session_{session_id}"
    generated_files = sorted(f.name for f in out_dir.iterdir() if f.is_file())
    print("\n" + "=" * 70)
    print(f"[工作区产物验收] 目录: {out_dir}")
    print(f"发现的文件列表: {generated_files}")

    md_files = list(out_dir.glob("*.md"))
    pdf_files = list(out_dir.glob("*.pdf"))
    assert (out_dir / "调研提纲.txt").exists(), "上传附件未成功迁移至 output 工作区！"
    assert md_files, "主智能体未成功生成 Markdown 文件！"
    assert pdf_files and pdf_files[0].stat().st_size > 1000, "主智能体未成功转换生成有效 PDF！"

    md_text = md_files[0].read_text(encoding="utf-8")
    assert "50" in md_text, "Markdown 内容中未包含数据库真实药品总数 (50)！"
    assert "深度研搜多智能体系统自动生成" in md_text, "主智能体未遵循上传附件中的落款要求！"

    print(f"  - Markdown 快报 ({md_files[0].name}): {len(md_text)} 字（已核对真值 50 与提纲落款）")
    print(f"  - 中文 PDF 产物 ({pdf_files[0].name}): {pdf_files[0].stat().st_size} 字节")
    print("=" * 70)
    print("第 5 章主智能体总装、中间件治理与文件交付闭环验收全部通过！")


if __name__ == "__main__":
    asyncio.run(main())