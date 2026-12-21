# 📄 AI Resume Analyser

An AI-powered web app that analyses a resume against a job description and produces a detailed, downloadable report. Built with **Streamlit** and the **Google Gemini API**.

**Live demo:** _add your Streamlit link here_

## Features

- Upload a resume in **PDF, DOCX or TXT** format
- Paste any job description
- Structured extraction of name, contact details, skills, experience, education and certifications
- **Match score (0–100)** with a breakdown by skills, experience, education and keywords
- Candidate summary
- Matching skills and skills to develop
- Experience analysis (total years, seniority, achievements, concerns)
- Actionable improvement suggestions
- Interview preparation (technical and behavioral questions, topics to revise, tips)
- Download the full analysis as **PDF** or **JSON**
- Automatic retries and fallback models when the Gemini API is busy

## Tech Stack

- Python
- Streamlit (UI)
- Google Gemini API via `google-genai` (analysis, structured JSON output)
- PyMuPDF (PDF reading and PDF report generation)
- python-docx (Word file reading)
- Pydantic (output schema validation)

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
| `GEMINI_FALLBACKS` | Comma-separated backup models | `gemini-3.5-flash` |

Model names change over time. Check Google AI Studio for the current list.

## Deploy on Streamlit Community Cloud

1. Push this repository to GitHub.
2. Go to [share.streamlit.io](https://share.streamlit.io) and click **Create app**.
3. Select the repository, branch `main` and main file `app.py`.
4. In **Advanced settings → Secrets**, add:
   ```toml
   GEMINI_API_KEY = "your-key"
   ```
5. Click **Deploy**.

## Project Structure

```
├── app.py             # Streamlit app, Gemini call, PDF report builder
├── requirements.txt   # Python dependencies
└── README.md
```

## Privacy

Resumes are processed in memory and are not stored by this app. The resume text is sent to the Google Gemini API for analysis. Only upload resumes you have permission to use.

## Limitations

- Scanned (image-only) PDFs are not supported because they contain no extractable text.
- AI-generated scores and advice are guidance, not a final hiring decision. A human should review results.

## Future Improvements

- OCR support for scanned resumes
- Batch ranking of multiple resumes
- ATS-friendliness check
- Resume rewriting suggestions

## License

MIT