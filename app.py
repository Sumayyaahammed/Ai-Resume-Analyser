import io
import json
from html import escape
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import List

import pymupdf as fitz
import pandas as pd
import streamlit as st
from docx import Document
from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import BaseModel, Field

MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")  # change if you prefer another Gemini model
# Tried in order if the main model is overloaded (503) or rate limited (429)
FALLBACK_MODELS = [m for m in os.getenv("GEMINI_FALLBACKS", "gemini-3.6-flash").split(",") if m]
MAX_RETRIES = 3


# ---------- Output schema (Gemini is forced to return this shape) ----------
class Experience(BaseModel):
    title: str
    company: str
    duration: str
    highlights: List[str]


class Education(BaseModel):
    degree: str
    institution: str
    year: str


class Profile(BaseModel):
    name: str
    email: str
    phone: str
    skills: List[str]
    experience: List[Experience]
    education: List[Education]
    certifications: List[str]


class ExperienceAnalysis(BaseModel):
    total_years: float
    seniority_level: str
    relevance_to_role: str
    notable_achievements: List[str]
    concerns: List[str]


class InterviewPrep(BaseModel):
    technical_questions: List[str]
    behavioral_questions: List[str]
    topics_to_revise: List[str]
    tips: List[str]


class ScoreBreakdown(BaseModel):
    skills: int = Field(description="0-100")
    experience: int = Field(description="0-100")
    education: int = Field(description="0-100")
    keywords: int = Field(description="0-100")


class Analysis(BaseModel):
    profile: Profile
    candidate_summary: str
    match_score: int = Field(description="0-100 overall fit for the job description")
    score_breakdown: ScoreBreakdown
    matching_skills: List[str]
    skills_to_develop: List[str]
    experience_analysis: ExperienceAnalysis
    improvement_suggestions: List[str]
    interview_preparation: InterviewPrep


# ---------- File parsing ----------
def extract_text(uploaded) -> str:
    name = uploaded.name.lower()
    if name.endswith(".pdf"):
        with fitz.open(stream=uploaded.read(), filetype="pdf") as doc:
            return "\n".join(page.get_text() for page in doc)
    if name.endswith(".docx"):
        return "\n".join(p.text for p in Document(uploaded).paragraphs)
    if name.endswith(".txt"):
        return uploaded.read().decode("utf-8", errors="ignore")
    raise ValueError("Unsupported file type. Use PDF, DOCX or TXT.")


# ---------- Gemini call ----------
PROMPT = """You are an expert technical recruiter and career coach.
Analyse the RESUME against the JOB DESCRIPTION and fill every field of the schema.

Scoring rubric for match_score: skills 40%, experience 30%, education 10%, keywords 20%.
Rules:
- Use only information present in the resume; do not invent facts. Use "" or [] if missing.
- Ignore name, gender, age and photo when scoring (avoid bias).
- Improvement suggestions must be specific and actionable (e.g. rewrite a bullet, add a metric).
- Interview questions should target the gaps and strengths found for this specific job.

JOB DESCRIPTION:
{jd}

RESUME:
{resume}
"""


def analyse(resume_text: str, jd: str, api_key: str) -> Analysis:
    client = genai.Client(api_key=api_key)
    config = types.GenerateContentConfig(
        response_mime_type="application/json",
        response_schema=Analysis,
    )
    contents = PROMPT.format(jd=jd, resume=resume_text)
    last_error = None

    for model in [MODEL] + [m for m in FALLBACK_MODELS if m != MODEL]:
        for attempt in range(MAX_RETRIES):
            try:
                response = client.models.generate_content(
                    model=model, contents=contents, config=config
                )
                if response.parsed is not None:
                    return response.parsed
                return Analysis.model_validate_json(response.text)
            except genai_errors.APIError as e:
                last_error = e
                if e.code in (429, 500, 503, 504):  # temporary: wait and retry
                    time.sleep(2 ** attempt * 2)  # 2s, 4s, 8s
                    continue
                if e.code == 404:  # model unavailable: try the next one
                    break
                raise
    raise last_error


# ---------- PDF report ----------
PDF_CSS = """
body { font-family: sans-serif; font-size: 10pt; color: #222; }
h1 { font-size: 20pt; color: #1a3d7c; margin-bottom: 2pt; }
h2 { font-size: 13pt; color: #1a3d7c; border-bottom: 1px solid #1a3d7c; margin-top: 14pt; }
h3 { font-size: 11pt; margin-bottom: 2pt; }
p, li { line-height: 1.3; }
.score { font-size: 26pt; font-weight: bold; color: #1a3d7c; }
"""


def _ul(items) -> str:
    return "<ul>" + "".join(f"<li>{escape(str(i))}</li>" for i in items) + "</ul>" if items else "<p>None</p>"


def build_pdf(r: "Analysis") -> bytes:
    p, ea, ip = r.profile, r.experience_analysis, r.interview_preparation
    bd = r.score_breakdown
    exp_html = "".join(
        f"<p><b>{escape(e.title)}</b>, {escape(e.company)} ({escape(e.duration)})</p>{_ul(e.highlights)}"
        for e in p.experience
    )
    edu_html = _ul([f"{e.degree}, {e.institution} ({e.year})" for e in p.education])
    html = f"""
    <h1>Resume Analysis Report</h1>
    <p><b>{escape(p.name)}</b> &middot; {escape(p.email)} &middot; {escape(p.phone)}</p>
    <h2>Match Score</h2>
    <p class="score">{r.match_score}/100</p>
    <p>Skills: {bd.skills} &middot; Experience: {bd.experience} &middot;
       Education: {bd.education} &middot; Keywords: {bd.keywords}</p>
    <h2>Candidate Summary</h2><p>{escape(r.candidate_summary)}</p>
    <h2>Matching Skills</h2>{_ul(r.matching_skills)}
    <h2>Skills to Develop</h2>{_ul(r.skills_to_develop)}
    <h2>Experience Analysis</h2>
    <p><b>Total experience:</b> {ea.total_years} years &middot; <b>Level:</b> {escape(ea.seniority_level)}</p>
    <p>{escape(ea.relevance_to_role)}</p>
    <h3>Notable achievements</h3>{_ul(ea.notable_achievements)}
    <h3>Concerns</h3>{_ul(ea.concerns)}
    <h2>Improvement Suggestions</h2>{_ul(r.improvement_suggestions)}
    <h2>Interview Preparation</h2>
    <h3>Technical questions</h3>{_ul(ip.technical_questions)}
    <h3>Behavioral questions</h3>{_ul(ip.behavioral_questions)}
    <h3>Topics to revise</h3>{_ul(ip.topics_to_revise)}
    <h3>Tips</h3>{_ul(ip.tips)}
    <h2>Extracted Profile</h2>
    <p><b>Skills:</b> {escape(", ".join(p.skills))}</p>
    <p><b>Certifications:</b> {escape(", ".join(p.certifications) or "None listed")}</p>
    <h3>Experience</h3>{exp_html}
    <h3>Education</h3>{edu_html}
    """
    buf = io.BytesIO()
    writer = fitz.DocumentWriter(buf)
    story = fitz.Story(html=html, user_css=PDF_CSS)
    mediabox = fitz.paper_rect("a4")
    where = mediabox + (40, 40, -40, -40)
    more = True
    while more:
        dev = writer.begin_page(mediabox)
        more, _ = story.place(where)
        story.draw(dev)
        writer.end_page()
    writer.close()
    return buf.getvalue()


def fit_label(score: int) -> str:
    if score >= 75:
        return "Strong fit"
    if score >= 50:
        return "Moderate fit"
    return "Weak fit"


def rank_results(results: list) -> list:
    """results: list of (filename, Analysis). Highest score first; ties broken by skills score."""
    return sorted(results, key=lambda x: (x[1].match_score, x[1].score_breakdown.skills), reverse=True)


def ranking_dataframe(ranked: list) -> pd.DataFrame:
    rows = []
    for i, (fname, r) in enumerate(ranked, 1):
        bd = r.score_breakdown
        rows.append({
            "Rank": i,
            "Candidate": r.profile.name or fname,
            "File": fname,
            "Score": r.match_score,
            "Fit": fit_label(r.match_score),
            "Skills": bd.skills,
            "Experience": bd.experience,
            "Education": bd.education,
            "Keywords": bd.keywords,
            "Years exp.": r.experience_analysis.total_years,
            "Top matching skills": ", ".join(r.matching_skills[:5]),
            "Key gaps": ", ".join(r.skills_to_develop[:5]),
        })
    return pd.DataFrame(rows)


def build_ranking_pdf(df: pd.DataFrame, summaries: dict) -> bytes:
    rows, details = "", ""
    for _, r in df.iterrows():
        rows += (
            f"<tr><td>{r['Rank']}</td><td>{escape(str(r['Candidate']))}</td><td><b>{r['Score']}</b></td>"
            f"<td>{r['Fit']}</td><td>{r['Skills']}</td><td>{r['Years exp.']}</td></tr>"
        )
        details += (
            f"<h3>{r['Rank']}. {escape(str(r['Candidate']))} &mdash; {r['Score']}/100 ({r['Fit']})</h3>"
            f"<p><b>Matching:</b> {escape(r['Top matching skills'] or 'n/a')}<br/>"
            f"<b>Gaps:</b> {escape(r['Key gaps'] or 'n/a')}</p>"
            f"<p>{escape(summaries.get(r['File'], ''))}</p>"
        )
    html = f"""
    <h1>Candidate Ranking Report</h1>
    <table border="1" cellpadding="4" width="100%">
    <tr><th>Rank</th><th>Candidate</th><th>Score</th><th>Fit</th><th>Skills</th><th>Exp (yrs)</th></tr>
    {rows}</table>
    <h2>Details</h2>{details}
    """
    buf = io.BytesIO()
    writer = fitz.DocumentWriter(buf)
    story = fitz.Story(html=html, user_css=PDF_CSS)
    mediabox = fitz.paper_rect("a4")
    where = mediabox + (40, 40, -40, -40)
    more = True
    while more:
        dev = writer.begin_page(mediabox)
        more, _ = story.place(where)
        story.draw(dev)
        writer.end_page()
    writer.close()
    return buf.getvalue()


def process_file(uploaded_name: str, text: str, jd: str, api_key: str):
    """Runs in a worker thread: no Streamlit calls in here."""
    try:
        return uploaded_name, analyse(text, jd, api_key), None
    except Exception as e:  # noqa: BLE001
        return uploaded_name, None, str(e)


# ---------- UI ----------
def render_report(r: Analysis, key: str):
    c1, c2 = st.columns([1, 3])
    c1.metric("Match score", f"{r.match_score}/100")
    c1.progress(max(0, min(r.match_score, 100)) / 100)
    c1.caption(fit_label(r.match_score))
    with c2:
        st.subheader("Candidate summary")
        st.write(r.candidate_summary)

    st.subheader("Score breakdown")
    breakdown = r.score_breakdown.model_dump()
    bcols = st.columns(len(breakdown))
    for col, (k, v) in zip(bcols, breakdown.items()):
        col.metric(k.title(), v)

    tabs = st.tabs(["Profile", "Skills", "Experience analysis", "Improvements", "Interview prep"])

    with tabs[0]:
        p = r.profile
        st.write(f"**{p.name}** · {p.email} · {p.phone}")
        st.write("**Skills:** " + ", ".join(p.skills))
        st.write("**Certifications:** " + (", ".join(p.certifications) or "None listed"))
        st.markdown("**Experience**")
        for e in p.experience:
            st.markdown(f"- **{e.title}**, {e.company} ({e.duration})")
            for h in e.highlights:
                st.markdown(f"    - {h}")
        st.markdown("**Education**")
        for ed in p.education:
            st.markdown(f"- {ed.degree}, {ed.institution} ({ed.year})")

    with tabs[1]:
        a, b = st.columns(2)
        a.markdown("**✅ Matching skills**")
        for s in r.matching_skills:
            a.markdown(f"- {s}")
        b.markdown("**📈 Skills to develop**")
        for s in r.skills_to_develop:
            b.markdown(f"- {s}")

    with tabs[2]:
        ea = r.experience_analysis
        st.write(f"**Total experience:** {ea.total_years} years · **Level:** {ea.seniority_level}")
        st.write(ea.relevance_to_role)
        st.markdown("**Notable achievements**")
        for x in ea.notable_achievements:
            st.markdown(f"- {x}")
        st.markdown("**Concerns**")
        for x in ea.concerns:
            st.markdown(f"- {x}")

    with tabs[3]:
        for i, s in enumerate(r.improvement_suggestions, 1):
            st.markdown(f"{i}. {s}")

    with tabs[4]:
        ip = r.interview_preparation
        for title, items in [
            ("Technical questions", ip.technical_questions),
            ("Behavioral questions", ip.behavioral_questions),
            ("Topics to revise", ip.topics_to_revise),
            ("Tips", ip.tips),
        ]:
            st.markdown(f"**{title}**")
            for x in items:
                st.markdown(f"- {x}")

    d1, d2 = st.columns(2)
    d1.download_button(
        "⬇️ Download analysis (PDF)", data=build_pdf(r),
        file_name="resume_analysis.pdf", mime="application/pdf", key=f"pdf_{key}",
    )
    d2.download_button(
        "⬇️ Download analysis (JSON)",
        data=json.dumps(r.model_dump(), indent=2, ensure_ascii=False),
        file_name="resume_analysis.json", mime="application/json", key=f"json_{key}",
    )


st.set_page_config(page_title="AI Resume Analyser", page_icon="📄", layout="wide")

# Keep the job description alive while its text box is hidden (e.g. on the results page)
if "jd" in st.session_state:
    st.session_state["jd"] = st.session_state["jd"]

api_key = os.getenv("GEMINI_API_KEY") or st.sidebar.text_input("Gemini API key", type="password")
st.sidebar.caption(f"Model: {MODEL}")

mode = st.session_state.get("mode", "Single resume")
MAX_FILES = 20
if "nonce" not in st.session_state:
    st.session_state["nonce"] = 0


def clear_results():
    for k in ("result", "ranked", "failed"):
        st.session_state.pop(k, None)


def new_analysis():
    """Start completely fresh: results, job description and uploaded files."""
    clear_results()
    st.session_state["jd"] = ""
    st.session_state["nonce"] += 1  # new key => empty file uploader


has_results = ("result" in st.session_state) if mode == "Single resume" else ("ranked" in st.session_state)

st.markdown(
    """
    <style>
    .app-title { text-align:center; margin:0; padding:0; font-size:2rem; font-weight:700; }
    .app-subtitle { text-align:center; color:#6b7280; margin:0; font-size:0.95rem; }
    </style>
    """,
    unsafe_allow_html=True,
)

left, center, right = st.columns([1.3, 5, 1.7], vertical_alignment="center")
with left:
    if has_results:
        st.button("← Back", on_click=clear_results, key="back_top", use_container_width=True,
                  help="Go back to the upload form (job description is kept)")
with center:
    st.markdown('<h1 class="app-title">📄 AI Resume Analyser</h1>', unsafe_allow_html=True)
    st.markdown(
        '<p class="app-subtitle">Match resumes to a job description and rank candidates</p>',
        unsafe_allow_html=True,
    )
with right:
    st.button("➕ New analysis", on_click=new_analysis, key="new_top", type="primary",
              use_container_width=True, help="Clear everything: new job description and new resumes")

st.divider()
st.radio("Mode", ["Single resume", "Rank multiple resumes"], horizontal=True, key="mode")
mode = st.session_state["mode"]


# ============ SINGLE ============
if mode == "Single resume":
    result = st.session_state.get("result")
    if result:
        st.divider()
        render_report(result, key="single")
    else:
        col1, col2 = st.columns(2)
        with col1:
            resume_file = st.file_uploader(
                "Upload resume", type=["pdf", "docx", "txt"], key=f"up_single_{st.session_state['nonce']}"
            )
        with col2:
            jd = st.text_area("Paste job description", height=220, key="jd")

        if st.button("Analyse", type="primary"):
            if not api_key:
                st.error("Add your Gemini API key.")
            elif not resume_file or not jd.strip():
                st.error("Upload a resume and paste a job description.")
            else:
                try:
                    text = extract_text(resume_file)
                    if len(text.strip()) < 50:
                        st.error("Couldn't read text from this file (it may be a scanned image).")
                        st.stop()
                    with st.spinner("Analysing..."):
                        st.session_state["result"] = analyse(text, jd, api_key)
                    st.rerun()
                except Exception as e:
                    st.error(f"Something went wrong: {e}")

# ============ MULTIPLE / RANKING ============
else:
    ranked = st.session_state.get("ranked")
    failed = st.session_state.get("failed", [])

    if ranked:
        st.divider()
        st.subheader(f"🏆 Ranking ({len(ranked)} candidates)")
        df = ranking_dataframe(ranked)
        top = df.iloc[0]
        st.success(f"Top match: **{top['Candidate']}** with a score of **{top['Score']}/100** ({top['Fit']}).")

        st.dataframe(
            df,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Score": st.column_config.ProgressColumn("Score", min_value=0, max_value=100, format="%d"),
            },
        )

        summaries = {fname: r.candidate_summary for fname, r in ranked}
        d1, d2, d3 = st.columns(3)
        d1.download_button(
            "⬇️ Ranking (CSV)", data=df.to_csv(index=False).encode("utf-8"),
            file_name="candidate_ranking.csv", mime="text/csv", key="rank_csv",
        )
        d2.download_button(
            "⬇️ Ranking report (PDF)", data=build_ranking_pdf(df, summaries),
            file_name="candidate_ranking.pdf", mime="application/pdf", key="rank_pdf",
        )
        d3.download_button(
            "⬇️ All analyses (JSON)",
            data=json.dumps(
                [{"rank": i, "file": f, **r.model_dump()} for i, (f, r) in enumerate(ranked, 1)],
                indent=2, ensure_ascii=False,
            ),
            file_name="all_analyses.json", mime="application/json", key="rank_json",
        )

        st.subheader("Detailed reports")
        for i, (fname, r) in enumerate(ranked, 1):
            with st.expander(f"#{i} · {r.profile.name or fname} · {r.match_score}/100 · {fit_label(r.match_score)}"):
                render_report(r, key=f"c{i}")

    if failed:
        st.warning("Some files could not be analysed:")
        for name, err in failed:
            st.write(f"- **{name}**: {err}")

    if ranked is None:  # input form
        col1, col2 = st.columns(2)
        with col1:
            files = st.file_uploader(
                f"Upload resumes (up to {MAX_FILES})", type=["pdf", "docx", "txt"], accept_multiple_files=True,
                key=f"up_multi_{st.session_state['nonce']}",
            )
        with col2:
            jd = st.text_area("Paste job description", height=220, key="jd")

        if st.button("Rank candidates", type="primary"):
            if not api_key:
                st.error("Add your Gemini API key.")
            elif not files or not jd.strip():
                st.error("Upload at least one resume and paste a job description.")
            elif len(files) > MAX_FILES:
                st.error(f"Please upload at most {MAX_FILES} resumes at a time.")
            else:
                jobs, failed_now = [], []
                for f in files:  # read files in the main thread
                    try:
                        text = extract_text(f)
                        if len(text.strip()) < 50:
                            failed_now.append((f.name, "No readable text (maybe a scanned image)."))
                        else:
                            jobs.append((f.name, text))
                    except Exception as e:  # noqa: BLE001
                        failed_now.append((f.name, str(e)))

                results = []
                bar = st.progress(0.0, text="Analysing resumes...")
                with ThreadPoolExecutor(max_workers=3) as pool:
                    futures = [pool.submit(process_file, n, t, jd, api_key) for n, t in jobs]
                    for done, fut in enumerate(as_completed(futures), 1):
                        name, res, err = fut.result()
                        if err:
                            failed_now.append((name, err))
                        else:
                            results.append((name, res))
                        bar.progress(done / max(len(futures), 1), text=f"Analysed {done}/{len(futures)}")
                bar.empty()
                st.session_state["ranked"] = rank_results(results)
                st.session_state["failed"] = failed_now
                st.rerun()