import streamlit as st
import pdfplumber
from openai import OpenAI

# 从 streamlit secrets 中读取 API Key（安全）
DEEPSEEK_API_KEY = st.secrets["DEEPSEEK_API_KEY"]
DEEPSEEK_BASE_URL = "https://api.deepseek.com/v1"

client = OpenAI(api_key=DEEPSEEK_API_KEY, base_url=DEEPSEEK_BASE_URL)

# 从 PDF 提取文字
def extract_text_from_pdf(uploaded_file):
    text = ""
    with pdfplumber.open(uploaded_file) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text()
            if page_text:
                text += page_text + "\n"
    return text

# 调用 DeepSeek 优化简历
def optimize_resume(resume_text, jd_text):
    prompt = f"""
你是一位资深技术简历顾问，请根据以下岗位描述（JD），对我的简历进行针对性优化。

【我的原始简历】
{resume_text}

【目标岗位 JD】
{jd_text}

【优化要求】
1. 将 JD 中的核心关键词自然融入简历
2. 突出与 JD 最匹配的经历，弱化不相关内容
3. 尽量量化成果（数据、增长率、效率提升等）
4. **不编造任何经历**，只在真实经历基础上润色表述
5. 保持原有简历结构（联系方式、教育、工作经历、项目、技能）
6. 输出格式为 Markdown

请直接输出优化后的完整简历，不要附加任何解释。
"""
    response = client.chat.completions.create(
        model="deepseek-chat",
        messages=[
            {"role": "system", "content": "你是专业的简历优化助手，输出精准、真实、结构清晰。"},
            {"role": "user", "content": prompt}
        ],
        temperature=0.4,
        max_tokens=4096
    )
    return response.choices[0].message.content

# Streamlit UI
st.set_page_config(page_title="AI简历优化助手", layout="wide")
st.title("📄 AI简历优化助手 — 根据JD优化简历")

with st.sidebar:
    st.header("📌 基础简历")
    resume_source = st.radio("简历来源", ["粘贴文本", "上传文件（.md/.txt）"])
    resume_text = ""
    if resume_source == "粘贴文本":
        resume_text = st.text_area("请输入你的基础简历（Markdown格式）", height=300)
    else:
        resume_file = st.file_uploader("上传简历文件", type=["md", "txt"])
        if resume_file:
            resume_text = resume_file.read().decode("utf-8")
            st.success("简历已加载")

st.header("🎯 输入目标岗位信息")
jd_source = st.radio("JD来源", ["直接粘贴文字", "上传PDF文件"])
jd_raw_text = ""
if jd_source == "直接粘贴文字":
    jd_raw_text = st.text_area("请粘贴JD文本内容", height=300)
else:
    pdf_file = st.file_uploader("上传JD的PDF文件", type=["pdf"])
    if pdf_file:
        with st.spinner("📖 正在提取PDF文字..."):
            jd_raw_text = extract_text_from_pdf(pdf_file)
        st.text_area("提取出的JD文本（可手动修正）", jd_raw_text, height=200)

if st.button("✨ 根据以上JD优化我的简历", type="primary"):
    if not resume_text.strip():
        st.error("❌ 请在侧边栏填写或上传基础简历")
    elif not jd_raw_text.strip():
        st.error("❌ 请提供JD内容（粘贴文字或上传PDF）")
    else:
        with st.spinner("🤖 AI正在优化，请稍候..."):
            try:
                optimized = optimize_resume(resume_text, jd_raw_text)
                st.success("✅ 优化完成！")
                st.subheader("📎 优化后的简历（Markdown格式）")
                st.markdown(optimized)
                st.download_button(
                    label="⬇️ 下载为Markdown文件",
                    data=optimized,
                    file_name="optimized_resume.md",
                    mime="text/markdown"
                )
            except Exception as e:
                st.error(f"调用API失败：{e}")

st.markdown("---")
st.markdown("""
### 💡 使用说明
1. 在左侧边栏填写或上传你的**基础简历**
2. 在右侧粘贴**岗位JD的文字**，或上传PDF文件
3. 点击按钮，AI将生成针对该岗位的优化简历
4. 下载Markdown文件后可用Typora等工具导出为PDF
""")