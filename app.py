
import streamlit as st
import os
import io
import tempfile

from gtts import gTTS

from src.pdf_loader import load_pdf
from src.text_splitter import split_text
from src.embeddings import get_embeddings
from src.vector_db import create_vectorstore
from src.llm import load_llm
from src.translator import translate_text

from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer
)

from reportlab.lib.styles import (
    getSampleStyleSheet,
    ParagraphStyle
)

from reportlab.lib.pagesizes import letter
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib import colors


# =====================================================
# TEXT TO SPEECH
# =====================================================

def text_to_speech(text, lang="en"):

    tts = gTTS(
        text=text,
        lang=lang,
        slow=False
    )

    temp_file = tempfile.NamedTemporaryFile(
        delete=False,
        suffix=".mp3"
    )

    tts.save(temp_file.name)

    with open(temp_file.name, "rb") as audio_file:
        audio_bytes = audio_file.read()

    return audio_bytes


# =====================================================
# PDF CREATION
# =====================================================

def create_pdf(summary_text, language_code="en"):

    # ---------------- REGISTER FONTS ----------------

    pdfmetrics.registerFont(
        TTFont(
            "EnglishFont",
            "assets/fonts/NotoSans-Regular.ttf"
        )
    )

    pdfmetrics.registerFont(
        TTFont(
            "HindiFont",
            "assets/fonts/NotoSansDevanagari-Regular.ttf"
        )
    )

    pdfmetrics.registerFont(
        TTFont(
            "BengaliFont",
            "assets/fonts/NotoSansBengali-Regular.ttf"
        )
    )

    pdfmetrics.registerFont(
        TTFont(
            "TeluguFont",
            "assets/fonts/NotoSansTelugu-Regular.ttf"
        )
    )

    pdfmetrics.registerFont(
        TTFont(
            "UrduFont",
            "assets/fonts/NotoNastaliqUrdu-Regular.ttf"
        )
    )

    # ---------------- SELECT FONT ----------------

    if language_code in ["hi", "mr"]:
        selected_font = "HindiFont"

    elif language_code == "bn":
        selected_font = "BengaliFont"

    elif language_code == "te":
        selected_font = "TeluguFont"

    elif language_code == "ur":
        selected_font = "UrduFont"

    else:
        selected_font = "EnglishFont"

    # ---------------- BUFFER ----------------

    buffer = io.BytesIO()

    # ---------------- DOCUMENT ----------------

    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=40,
        leftMargin=40,
        topMargin=50,
        bottomMargin=40
    )

    styles = getSampleStyleSheet()

    # ---------------- STYLES ----------------

    title_style = ParagraphStyle(
        "TitleStyle",
        parent=styles["Title"],
        fontName=selected_font,
        fontSize=22,
        leading=28,
        textColor=colors.darkblue,
        alignment=1,
        spaceAfter=25
    )

    heading_style = ParagraphStyle(
        "HeadingStyle",
        parent=styles["Heading1"],
        fontName=selected_font,
        fontSize=16,
        leading=22,
        textColor=colors.darkred,
        spaceAfter=12
    )

    body_style = ParagraphStyle(
        "BodyStyle",
        parent=styles["BodyText"],
        fontName=selected_font,
        fontSize=11,
        leading=18
    )

    bullet_style = ParagraphStyle(
        "BulletStyle",
        parent=styles["BodyText"],
        fontName=selected_font,
        fontSize=11,
        leading=18,
        leftIndent=20
    )

    elements = []

    # ---------------- TITLE ----------------

    title = Paragraph(
        "AI PDF Summary Report",
        title_style
    )

    elements.append(title)

    divider = Paragraph(
        "<font color='grey'>______________________________________________</font>",
        body_style
    )

    elements.append(divider)

    elements.append(Spacer(1, 20))

    # ---------------- CONTENT ----------------

    lines = summary_text.split("\n")

    for line in lines:

        line = line.strip()

        if not line:
            elements.append(Spacer(1, 8))
            continue

        if line.startswith("##"):

            text = line.replace("##", "").strip()

            p = Paragraph(
                f"<b>{text}</b>",
                heading_style
            )

        elif line.startswith("*"):

            text = line.replace("*", "•", 1)

            p = Paragraph(
                text,
                bullet_style
            )

        else:

            p = Paragraph(
                line,
                body_style
            )

        elements.append(p)

        elements.append(Spacer(1, 6))

    # ---------------- FOOTER ----------------

    def add_footer(canvas, doc):

        canvas.saveState()

        width, height = letter

        canvas.setStrokeColor(colors.grey)

        canvas.line(
            40,
            30,
            width - 40,
            30
        )

        canvas.setFont(selected_font, 9)

        canvas.drawString(
            40,
            18,
            "Generated by AI PDF Chatbot"
        )

        canvas.drawRightString(
            width - 40,
            18,
            f"Page {doc.page}"
        )

        canvas.restoreState()

    # ---------------- BUILD PDF ----------------

    doc.build(
        elements,
        onFirstPage=add_footer,
        onLaterPages=add_footer
    )

    buffer.seek(0)

    return buffer


# =====================================================
# PAGE CONFIG
# =====================================================

st.set_page_config(
    page_title="AI PDF Chatbot",
    page_icon="📘",
    layout="wide"
)

st.title("📘 AI PDF Chatbot")

st.write(
    "Upload a PDF and ask questions or generate summary."
)


# =====================================================
# SESSION STATE
# =====================================================

if "messages" not in st.session_state:
    st.session_state.messages = []

if "vectorstore" not in st.session_state:
    st.session_state.vectorstore = None

if "llm" not in st.session_state:
    st.session_state.llm = None

if "chunks" not in st.session_state:
    st.session_state.chunks = None

if "summary" not in st.session_state:
    st.session_state.summary = None

if "latest_voice_text" not in st.session_state:
    st.session_state.latest_voice_text = ""


# =====================================================
# LANGUAGE SELECTOR
# =====================================================

language = st.selectbox(
    "Select Answer Language",
    options=[
        ("English", "en"),
        ("Hindi", "hi"),
        ("Bengali", "bn"),
        ("Telugu", "te"),
        ("Marathi", "mr"),
        ("Urdu", "ur")
    ],
    format_func=lambda x: x[0]
)


# =====================================================
# FILE UPLOADER
# =====================================================

uploaded_file = st.file_uploader(
    "Upload PDF File",
    type=["pdf"]
)


# =====================================================
# PROCESS PDF
# =====================================================

if uploaded_file:

    os.makedirs(
        "data/raw_pdfs",
        exist_ok=True
    )

    pdf_path = os.path.join(
        "data/raw_pdfs",
        uploaded_file.name
    )

    with open(pdf_path, "wb") as f:
        f.write(uploaded_file.getbuffer())

    if st.session_state.vectorstore is None:

        with st.spinner("Processing PDF..."):

            docs = load_pdf(pdf_path)

            st.session_state.chunks = split_text(docs)

            st.info(
                f"Total Chunks: {len(st.session_state.chunks)}"
            )

            embeddings = get_embeddings()

            st.session_state.vectorstore = create_vectorstore(
                st.session_state.chunks,
                embeddings
            )

            st.session_state.llm = load_llm()

        st.success("✅ PDF Processed Successfully")


# =====================================================
# PDF SUMMARY
# =====================================================

if st.session_state.llm and st.session_state.chunks:

    if st.button("📄 Summarize PDF"):

        with st.spinner("Generating summary..."):

            text = "\n".join(
                [c.page_content for c in st.session_state.chunks]
            )

            summary_prompt = f"""
You are a professional AI assistant.

Create a clean and professional summary.

Rules:
- Use headings
- Use bullet points
- Keep summary concise
- Use markdown formatting

Format Example:

## Summary of Document

* **Topic**: ...
* **Objective**: ...
* **Methodology**: ...
* **Technologies Used**: ...
* **Results**: ...
* **Conclusion**: ...

Document:
{text}

Summary:
"""

            response = st.session_state.llm.invoke(
                summary_prompt
            )

            summary = response.content

            try:

                translated_summary = translate_text(
                    summary,
                    language[1]
                )

            except:

                translated_summary = summary

            st.session_state.summary = translated_summary

            st.session_state.latest_voice_text = (
                translated_summary
            )


# =====================================================
# DOWNLOAD SUMMARY
# =====================================================

if st.session_state.summary:

    pdf_buffer = create_pdf(
        st.session_state.summary,
        language[1]
    )

    st.download_button(
        label="📥 Download Summary as PDF",
        data=pdf_buffer,
        file_name="pdf_summary.pdf",
        mime="application/pdf"
    )


# =====================================================
# SHOW SUMMARY
# =====================================================

if st.session_state.summary:

    st.subheader("📄 PDF Summary")

    st.markdown(
        st.session_state.summary,
        unsafe_allow_html=True
    )


# =====================================================
# CHAT HISTORY
# =====================================================

for message in st.session_state.messages:

    with st.chat_message(message["role"]):

        st.write(message["content"])


# =====================================================
# CHAT INPUT
# =====================================================

query = st.chat_input("Ask question from PDF")

if query and st.session_state.vectorstore:

    st.session_state.messages.append(
        {
            "role": "user",
            "content": query
        }
    )

    with st.chat_message("user"):

        st.write(query)

    # ---------------- RETRIEVAL ----------------

    relevant_docs = st.session_state.vectorstore.similarity_search(
        query,
        k=5
    )

    context = "\n\n".join(
        [doc.page_content for doc in relevant_docs]
    )

    # ---------------- DEBUG ----------------

    with st.expander("🔍 Retrieved Chunks"):

        for i, doc in enumerate(relevant_docs):

            st.markdown(f"### Chunk {i+1}")

            st.write(doc.page_content)

    # ---------------- PROMPT ----------------

    prompt = f"""
You are a helpful AI assistant.

Return answers in clean markdown format.

Rules:
- Use headings
- Use bullet points
- Keep spacing clean
- Keep answers concise

If answer not found:
"I could not find the answer in the document."

Context:
{context}

Question:
{query}

Answer:
"""

    # ---------------- GENERATE ANSWER ----------------

    with st.chat_message("assistant"):

        with st.spinner("Thinking..."):

            response = st.session_state.llm.invoke(prompt)

            answer = response.content

            try:

                translated_answer = translate_text(
                    answer,
                    language[1]
                )

            except:

                translated_answer = answer

            st.markdown(translated_answer)

            st.session_state.latest_voice_text = (
                translated_answer
            )

    st.session_state.messages.append(
        {
            "role": "assistant",
            "content": translated_answer
        }
    )

elif query:

    st.warning(
        "⚠️ Please upload and process a PDF first."
    )


# =====================================================
# VOICE ASSISTANT
# =====================================================

if st.session_state.latest_voice_text:

    st.divider()

    st.subheader("🔊 Voice Assistant")

    if st.button("▶️ Read Latest Response"):

        try:

            audio_bytes = text_to_speech(
                st.session_state.latest_voice_text,
                language[1]
            )

            st.audio(
                audio_bytes,
                format="audio/mp3"
            )

        except Exception as e:

            st.error(
                f"Voice generation failed: {e}"
            )