import streamlit as st
import subprocess
import sys
from pathlib import Path
import tempfile
from datetime import datetime

# ---------------------------
# Page config (NO sidebar)
# ---------------------------
st.set_page_config(
    page_title="CodeAtlas",
    page_icon="🔵",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ---------------------------
# CSS: App builder UI
# ---------------------------
CSS = """
<style>
:root {
  --bg: #0b0f1a;
  --bg-soft: #121826;
  --card: #ffffff;
  --muted: #9aa4b2;
  --text: #0f172a;
  --accent: #ff7a59;
  --accent-strong: #ff5c2b;
  --accent-soft: rgba(255, 122, 89, 0.18);
  --shadow: 0 24px 50px rgba(6, 12, 24, 0.35);
  --radius: 18px;
}

html, body, [class*="css"] {
  background: var(--bg) !important;
  color: #eef2ff !important;
  font-family: "Space Grotesk", "Fira Sans", "Trebuchet MS", sans-serif;
}

/* Hide sidebar completely */
section[data-testid="stSidebar"] {
  display: none !important;
}

/* Main container */
.block-container {
  padding-top: 2.5rem !important;
  max-width: 1200px;
}

/* Top brand */
.brand {
  text-align: center;
  font-size: 44px;
  font-weight: 700;
  letter-spacing: -0.8px;
  margin-bottom: 10px;
}

.brand span {
  color: var(--accent);
}

.subtitle {
  text-align: center;
  font-size: 16px;
  color: #b4bfd1;
  margin-bottom: 28px;
}

.pill-row {
  display: flex;
  justify-content: center;
  gap: 10px;
  flex-wrap: wrap;
  margin-bottom: 36px;
}

.pill {
  background: rgba(255, 255, 255, 0.08);
  border: 1px solid rgba(255, 255, 255, 0.08);
  padding: 6px 12px;
  border-radius: 999px;
  color: #cbd5f5;
  font-size: 12px;
}

/* Search card */
.search-card {
  background: var(--card);
  border-radius: var(--radius);
  box-shadow: var(--shadow);
  padding: 24px;
  border: 1px solid rgba(255, 255, 255, 0.05);
}

/* Prompt box */
textarea {
  background: #f8fafc !important;
  color: var(--text) !important;
  border-radius: 14px !important;
  border: 1px solid #d1d5db !important;
  font-size: 15px !important;
  padding: 14px !important;
}

/* Buttons */
.stButton > button {
  background: linear-gradient(140deg, var(--accent), var(--accent-strong)) !important;
  color: #1b0f0b !important;
  border-radius: 14px !important;
  border: none !important;
  font-weight: 700 !important;
  padding: 0.75rem 1.4rem !important;
  box-shadow: 0 16px 30px rgba(255, 92, 43, 0.25);
}

.stButton > button:hover {
  transform: translateY(-1px);
}

/* Result cards */
.result-card {
  background: var(--card);
  color: var(--text);
  border-radius: var(--radius);
  box-shadow: var(--shadow);
  padding: 20px;
  margin-top: 18px;
}

.muted {
  color: #6b7280;
  font-size: 13px;
}

hr {
  border: none;
  border-top: 1px solid rgba(255,255,255,0.15);
  margin: 28px 0;
}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)

# ---------------------------
# Helpers
# ---------------------------
GEN_DIR = Path("generated_project")

def run_coder_buddy(prompt_text: str) -> int:
    with tempfile.NamedTemporaryFile(mode="w", delete=False) as f:
        f.write(prompt_text)
        p = f.name

    try:
        proc = subprocess.run(
            [sys.executable, "main.py"],
            input=Path(p).read_text(),
            text=True,
            check=False,  # errors go to VS Code terminal
        )
        return proc.returncode
    finally:
        Path(p).unlink(missing_ok=True)

def list_files():
    if not GEN_DIR.exists():
        return []
    return sorted(str(p.relative_to(GEN_DIR)) for p in GEN_DIR.rglob("*") if p.is_file())

# ---------------------------
# Header
# ---------------------------
st.markdown(
    """
<div class="brand">Code<span>Atlas</span></div>
<div class="subtitle">
An AI app builder that turns prompts into full projects
</div>
<div class="pill-row">
  <span class="pill">Frontend</span>
  <span class="pill">Backend</span>
  <span class="pill">Full‑stack</span>
  <span class="pill">Docs & README</span>
</div>
""",
    unsafe_allow_html=True,
)

# ---------------------------
# Search box
# ---------------------------
st.markdown('<div class="search-card">', unsafe_allow_html=True)

col1, col2 = st.columns([4.5, 1.2])

default_prompt = """Create a modern weather web app with:
- A clean landing layout
- City search input
- Current weather card + 5-day forecast
- Light/dark toggle
- Helpful empty state

Use HTML, CSS, and JavaScript only. Keep files minimal and well-structured.
"""

prompt = col1.text_area(
    "",
    value=default_prompt,
    height=160,
    label_visibility="collapsed",
)

run = col2.button("Build App")

st.markdown(
    "<div class='muted'>Tip: Be specific about tech stack, pages, and features. Logs appear in the terminal.</div>",
    unsafe_allow_html=True,
)

st.markdown("</div>", unsafe_allow_html=True)

# ---------------------------
# Results
# ---------------------------
st.markdown("<hr/>", unsafe_allow_html=True)

if run:
    with st.spinner("Generating…"):
        code = run_coder_buddy(prompt)

    if code == 0:
        st.success("Build complete")
    else:
        st.error("Error")
        st.caption("Check the VS Code terminal for details.")

    files = list_files()

    st.markdown(
        f"""
<div class="result-card">
<b>Generated Project</b><br/>
<span class="muted">
Files detected: {len(files)}<br/>
Generated at: {datetime.now().strftime("%I:%M %p")}
</span>
</div>
""",
        unsafe_allow_html=True,
    )

    if files:
        st.code("\n".join(files), language="text")
