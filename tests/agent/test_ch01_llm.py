# 可保存为 test_ch01_llm.py 并执行: uv run python test_ch01_llm.py
from app.agent.llm import MODEL_NAMES, complex_model, fast_model, model, standard_model

print("当前解析出的三档模型映射:", MODEL_NAMES)
assert model is complex_model, "默认导出的 model 应指向 complex_model"

# 调试连通性优先用最便宜、最快的 fast_model，省 Token
reply = fast_model.invoke("请只回复六个字：分层模型就绪。")
print(f"fast_model ({MODEL_NAMES['fast']}) 实测回复 -> {reply.content.strip()}")