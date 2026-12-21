# 📄 AI Resume Analyser

An AI-powered web app that analyses resumes against a job description. It works on a single resume or ranks many candidates at once, and produces detailed, downloadable reports. Built with **Streamlit** and the **Google Gemini API**.

**Live demo:** _add your Streamlit link here_

## Features

### Single resume mode
- Upload a resume in **PDF, DOCX or TXT** format and paste a job description
- Structured extraction of name, contact details, skills, experience, education and certifications
- **Match score (0–100)** with a breakdown by skills, experience, education and keywords
- Candidate summary
- Matching skills and skills to develop
- Experience analysis (total years, seniority, achievements, concerns)
- Actionable improvement suggestions
- Interview preparation (technical and behavioral questions, topics to revise, tips)
- Download the report as **PDF** or **JSON**

### Rank multiple resumes mode
- Upload up to 20 resumes and score them all against one job description
- Candidates ranked by match score (ties broken by skills score)
- Fit labels: **Strong** (75+), **Moderate** (50–74), **Weak** (below 50)
- Ranking table with sub-scores, years of experience, top matching skills and key gaps
- Full expandable report for every candidate
- Download the ranking as **CSV** or **PDF**, and all analyses as **JSON**
- Files that cannot be read (for example scanned PDFs) are listed separately and do not stop the batch

### General
- **← Back** button after an analysis returns to the upload form and keeps your job description, so you can test more resumes against the same role
- **➕ New analysis** button at the top clears everything (results, job description and uploaded files) to start fresh
- Automatic retries and fallback models when the Gemini API is busy

## Tech Stack

- Python
- Streamlit (UI)
- Google Gemini API via `google-genai` (analysis with structured JSON output)
- PyMuPDF (PDF reading and PDF report generation)
- python-docx (Word file reading)
- Pydantic (output schema validation)
- Pandas (ranking table and CSV export)

## Getting Started

### 1. Clone the repository

```bash
git clone https://github.com/Sumayyaahammed/Ai-Resume-Analyser.git
cd Ai-Resume-Analyser
```

### 2. Create a virtual environment

Mac/Linux:
```bash
python3 -m venv venv
source venv/bin/activate
```

Windows (PowerShell):
```powershell
python -m venv venv
venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Add your Gemini API key

Get a free key from [Google AI Studio](https://aistudio.google.com). Then set it:

Mac/Linux:
```bash
export GEMINI_API_KEY="your-key"
```

Windows (PowerShell):
```powershell
$env:GEMINI_API_KEY="your-key"
```

You can also paste the key into the app's sidebar.

### 5. Run the app

```bash
streamlit run app.py
```

Open `http://localhost:8501` in your browser.

## Configuration

| Variable | Purpose | Default |
|----------|---------|---------|
| `GEMINI_API_KEY` | Your Gemini API key | none (enter in sidebar) |
| `GEMINI_MODEL` | Main model to use | `gemini-3.5-flash-lite` |
| `GEMINI_FALLBACKS` | Comma-separated backup models | `gemini-3.6-flash` |

Model names change over time. Check the [Gemini models page](https://ai.google.dev/gemini-api/docs/models) for the current list.

## Deploy on Streamlit Community Cloud

1. Push this repository to GitHub.
2. Go to [share.streamlit.io](https://share.streamlit.io) and click **Create app**.
3. Select the repository, branch `main` and main file `app.py`.
4. In **Advanced settings → Secrets**, add:
   ```toml
   GEMINI_API_KEY = "your-key"
   ```
5. Click **Deploy**.

Every `git push` to `main` redeploys the app automatically.

## Project Structure

```
├── app.py             # Streamlit app, Gemini calls, ranking, PDF report builders
├── requirements.txt   # Python dependencies
└── README.md
```

## Privacy

Resumes are processed in memory and are not stored by this app. The resume text is sent to the Google Gemini API for analysis. Only upload resumes you have permission to use.

## Limitations

- Scanned (image-only) PDFs are not supported because they contain no extractable text.
- Each resume is scored in a separate API call, so scores can vary slightly between runs. Treat close scores as ties.
- Large batches can be slow or hit free-tier rate limits. The app retries automatically.
- AI-generated scores and rankings are guidance, not a hiring decision. A human should review results before acting on them.

## Future Improvements

- OCR support for scanned resumes
- Minimum-score filter and side-by-side candidate comparison
- ATS-friendliness check
- Resume rewriting suggestions

## License

MIT