# 保存为 test_ch05_file_tools.py，在项目根目录执行: uv run python test_ch05_file_tools.py
import tempfile
from pathlib import Path

from app.api.context import reset_session_context, set_session_context, set_thread_context
from app.tools.markdown_tools import generate_markdown
from app.tools.pdf_tools import convert_md_to_pdf
from app.tools.upload_file_read_tool import read_file_content


def main():
    with tempfile.TemporaryDirectory() as tmp:
        session_dir = str((Path(tmp) / "output" / "session_ch05_tools").resolve())
        st = set_session_context(session_dir)
        tt = set_thread_context("ch05_tools_test")

        try:
            # 1. 故意带大模型常见的 /workspace 幻觉路径，验证 generate_markdown 自动清洗并落盘
            md_res = generate_markdown.invoke(
                {
                    "content": "# 季度销售简报\n\n- 核心结论：心血管品类稳居第一。\n",
                    "filename": "sales_summary",  # 故意省去 .md 后缀测试自动补全
                    "path": "/workspace",
                }
            )
            print("1. Markdown 生成结果:", md_res)
            assert (Path(session_dir) / "sales_summary.md").exists()

            # 2. 将刚刚生成的 Markdown 转换为中文 PDF
            pdf_res = convert_md_to_pdf.invoke({"md_filename": "sales_summary.md"})
            print("2. PDF 转换结果     :", pdf_res)
            pdf_file = Path(session_dir) / "sales_summary.pdf"
            assert pdf_file.exists() and pdf_file.stat().st_size > 1000

            # 3. 用 read_file_content 反向读回生成的 Markdown 与 PDF，验证读写同源
            md_back = read_file_content.invoke({"filename": "sales_summary.md"})
            pdf_back = read_file_content.invoke({"filename": "sales_summary.pdf"})
            print("3. 读回 Markdown    :", md_back.strip().replace("\n", " | "))
            print("4. 读回 PDF 字节数  :", pdf_file.stat().st_size, "| 提取预览:", pdf_back.strip()[:40])
            assert "心血管品类" in md_back
            print("\n三大文件交付工具全链路串测通过！")
        finally:
            reset_session_context(st, tt)


if __name__ == "__main__":
    main()