import streamlit as st
import pdfplumber
import docx
from openai import OpenAI
import io

# ========== 初始化 session_state 用于保存历史记录 ==========
if 'history' not in st.session_state:
    st.session_state.history = []  # 每个元素: {"jd_preview": str, "result": str}

# ========== 读取 API Key ==========
DEEPSEEK_API_KEY = st.secrets["DEEPSEEK_API_KEY"]
DEEPSEEK_BASE_URL = "https://api.deepseek.com/v1"

client = OpenAI(api_key=DEEPSEEK_API_KEY, base_url=DEEPSEEK_BASE_URL)

# ========== 文本提取函数 ==========
def extract_text_from_pdf(uploaded_file):
    text = ""
    with pdfplumber.open(uploaded_file) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text()
            if page_text:
                text += page_text + "\n"
    return text

def extract_text_from_docx(uploaded_file):
    doc = docx.Document(io.BytesIO(uploaded_file.getvalue()))
    text = "\n".join([para.text for para in doc.paragraphs])
    return text

def extract_text_from_txt(uploaded_file):
    return uploaded_file.read().decode("utf-8")

# ========== 匹配度分析函数 ==========
def analyze_match(resume_text: str, jd_text: str) -> str:
    prompt = f"""
你是一位招聘专家。请分析以下简历与岗位JD的匹配情况。

【简历】
{resume_text}

【JD】
{jd_text}

请输出以下格式（不要输出多余内容）：
匹配度分数：[0-100的数字]
缺失的关键词：[列出JD中重要但简历中未出现的关键词，最多5个，用逗号分隔]
简要建议：[一两句话说明如何改进]
"""
    response = client.chat.completions.create(
        model="deepseek-chat",
        messages=[
            {"role": "system", "content": "你是一个客观的简历匹配分析助手，只输出要求的格式。"},
            {"role": "user", "content": prompt}
        ],
        temperature=0.2,
        max_tokens=500
    )
    return response.choices[0].message.content

# ========== 简历润色函数（优化后的Prompt） ==========
def optimize_resume(resume_text: str, jd_text: str) -> str:
    prompt = f"""
你是一位资深技术简历顾问，请根据以下岗位描述（JD），对我的简历进行针对性优化，**仅对原文进行措辞优化和结构微调，绝对禁止添加任何原文不存在的工作经历、项目、技能或成果**。

【我的原始简历】
{resume_text}

【目标岗位 JD】
{jd_text}

【强制约束】
1. 不得新增任何经历、项目、技能、证书、奖项。
2. 不得修改公司名称、职位、起止时间、地点等事实信息。
3. 可以调整语序、替换同义词、拆分或合并句子。
4. 可以量化成果的前提是：原文已有模糊数字（如“大幅提升”可改为“提升30%”？**不可以**，除非原文有具体数字。只能将原文中的“很多”、“大量”等模糊词删除或保留，不能自创数字。
5. 可以从 JD 中提取关键词，但只能**添加到技能清单中**，且必须**明确标注为“熟悉/了解”级别**，不得谎称“精通”或“深入”。

【优化要求】
1. 将 JD 中的核心关键词（技术栈、业务术语）自然融入简历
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

# ========== Streamlit UI ==========
st.set_page_config(page_title="AI简历优化助手", layout="wide")
st.title("📄 AI简历优化助手 — 根据JD优化简历")

# 侧边栏：基础简历
with st.sidebar:
    st.header("📌 基础简历")
    resume_source = st.radio("简历来源", ["粘贴文本", "上传文件（.md/.txt/.docx/.pdf）"])
    resume_text = ""
    if resume_source == "粘贴文本":
        resume_text = st.text_area("请输入你的基础简历（Markdown格式）", height=300)
    else:
        resume_file = st.file_uploader("上传简历文件", type=["md", "txt", "docx", "pdf"])
        if resume_file:
            file_type = resume_file.name.split(".")[-1].lower()
            if file_type == "pdf":
                resume_text = extract_text_from_pdf(resume_file)
            elif file_type == "docx":
                resume_text = extract_text_from_docx(resume_file)
            else:
                resume_text = extract_text_from_txt(resume_file)
            st.success(f"已加载简历，共 {len(resume_text)} 字符")
    st.caption("提示：简历内容越完整，优化效果越好。")

# 主区域：输入JD
st.header("🎯 输入目标岗位信息")
jd_source = st.radio("JD来源", ["直接粘贴文字", "上传PDF文件", "上传Word文件"])
jd_raw_text = ""
if jd_source == "直接粘贴文字":
    jd_raw_text = st.text_area("请粘贴JD文本内容", height=300)
elif jd_source == "上传PDF文件":
    pdf_file = st.file_uploader("上传JD的PDF文件", type=["pdf"], key="jd_pdf")
    if pdf_file:
        with st.spinner("📖 正在提取PDF文字..."):
            jd_raw_text = extract_text_from_pdf(pdf_file)
        st.text_area("提取出的JD文本（可手动修正）", jd_raw_text, height=200)
else:
    docx_file = st.file_uploader("上传JD的Word文件", type=["docx"], key="jd_docx")
    if docx_file:
        with st.spinner("📖 正在提取Word文字..."):
            jd_raw_text = extract_text_from_docx(docx_file)
        st.text_area("提取出的JD文本（可手动修正）", jd_raw_text, height=200)

col1, col2 = st.columns(2)
with col1:
    optimize_btn = st.button("✨ 根据以上JD优化我的简历", type="primary", use_container_width=True)
with col2:
    analyze_btn = st.button("🔍 分析匹配度", use_container_width=True)

# 优化或分析逻辑
if optimize_btn:
    if not resume_text.strip():
        st.error("❌ 请在侧边栏填写或上传基础简历")
    elif not jd_raw_text.strip():
        st.error("❌ 请提供JD内容（粘贴文字或上传文件）")
    else:
        with st.spinner("🤖 AI正在优化简历，请稍候（约10-20秒）..."):
            try:
                optimized = optimize_resume(resume_text, jd_raw_text)
                # 保存到历史记录
                st.session_state.history.append({
                    "jd_preview": jd_raw_text[:50] + ("..." if len(jd_raw_text)>50 else ""),
                    "result": optimized
                })
                # 只保留最近5条
                if len(st.session_state.history) > 5:
                    st.session_state.history.pop(0)
                
                # 左右对照显示
                st.success("✅ 优化完成！")
                col_left, col_right = st.columns(2)
                with col_left:
                    st.subheader("📄 原始简历（供参考）")
                    st.markdown(resume_text[:3000])  # 限制长度避免页面过长
                with col_right:
                    st.subheader("✨ 优化后简历")
                    st.markdown(optimized)
                # 下载按钮放在下方
                st.download_button(
                    label="⬇️ 下载优化后的简历 (Markdown)",
                    data=optimized,
                    file_name="optimized_resume.md",
                    mime="text/markdown"
                )
            except Exception as e:
                st.error(f"调用API失败：{e}")

if analyze_btn:
    if not resume_text.strip():
        st.error("❌ 请先在侧边栏填写或上传基础简历")
    elif not jd_raw_text.strip():
        st.error("❌ 请提供JD内容")
    else:
        with st.spinner("🔍 正在分析匹配度..."):
            try:
                analysis = analyze_match(resume_text, jd_raw_text)
                st.subheader("📊 匹配度分析结果")
                st.markdown(analysis)
            except Exception as e:
                st.error(f"分析失败：{e}")

# 显示历史记录（优化6）
if st.session_state.history:
    with st.sidebar.expander("📚 最近优化记录", expanded=False):
        for idx, record in enumerate(reversed(st.session_state.history)):
            st.markdown(f"**{record['jd_preview']}**")
            if st.button(f"查看结果 {idx+1}", key=f"history_{idx}"):
                # 在右侧主区域展示选中的历史结果（简单起见，用弹出框或临时显示）
                st.info("历史记录结果已复制到剪贴板？由于UI限制，建议直接下载。你可以点击下方按钮重新应用。")
                st.download_button(
                    label=f"下载第{idx+1}次优化结果",
                    data=record["result"],
                    file_name=f"optimized_{idx+1}.md",
                    mime="text/markdown"
                )
            st.markdown("---")

st.markdown("---")
st.markdown("""
### 💡 使用说明
1. 在左侧侧边栏填写或上传你的**基础简历**（支持txt/md/docx/pdf）
2. 在右侧提供**岗位JD**（可粘贴文字、上传PDF或Word）
3. 点击「优化简历」按钮，AI将生成针对性优化的简历，左右对比显示
4. 点击「分析匹配度」可查看分数和缺失关键词
5. 历史记录自动保存最近5次优化结果，可在侧边栏查看下载
""")
