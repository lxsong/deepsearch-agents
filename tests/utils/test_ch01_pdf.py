# 保存为 test_ch01_pdf.py，在项目根目录执行: uv run python test_ch01_pdf.py
from pathlib import Path
from app.utils.word_converter import convert_md_to_pdf

# 动态构造 Markdown 代码围栏，避免嵌套在文档代码块中时截断排版
FENCE = "`" * 3

sample_md = f"""# 2026 深度研搜工程测试报告

## 一、架构亮点

本项目通过 **DeepAgents 0.7.x** 实现一主三从多智能体编排，结合 `ContextVar` 与 `ReportLab` 完成端到端交付。

- 支持公开网络、MySQL 结构化库与 Chroma 本地向量库三源协同
- 支持跨平台纯 Python 中文 PDF 导出，免除 Word 与浏览器依赖

## 二、核心模块状态

| 模块名称 | 底层技术 | 跨平台支持 |
| --- | --- | --- |
| 路径清洗 | pathlib + 虚拟前缀剥离 | Windows / macOS / Linux |
| PDF 生成 | ReportLab + STSong-Light | Windows / macOS / Linux |

## 三、启动示例

{FENCE}bash
uv run uvicorn app.api.server:app --host 0.0.0.0 --port 8000 --reload
{FENCE}
"""

if __name__ == "__main__":
    out_dir = Path("../api/app/output/ch01_pdf_demo")
    out_dir.mkdir(parents=True, exist_ok=True)
    md_path = out_dir / "demo_report.md"
    pdf_path = out_dir / "demo_report.pdf"

    # 1. 写入测试用 Markdown 源文件
    md_path.write_text(sample_md, encoding="utf-8")

    # 2. 调用底层 ReportLab 引擎转换为中文 PDF
    result = convert_md_to_pdf(md_path, pdf_path)

    print("转换结果:", result)
    assert pdf_path.exists() and pdf_path.stat().st_size > 1000, "PDF 生成失败或文件异常！"
    print(f"PDF 文件路径: {pdf_path.resolve()}")
    print(f"PDF 文件大小: {pdf_path.stat().st_size} 字节，可以直接打开检查中文标题、表格与代码块排版效果！")