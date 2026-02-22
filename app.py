import io
import re

import markdown
import mammoth
import fitz  # PyMuPDF
from docx import Document
from docx.shared import Pt, RGBColor
from fastapi import FastAPI, UploadFile, File, HTTPException, Query
from fastapi.responses import HTMLResponse, Response
from weasyprint import HTML, default_url_fetcher

app = FastAPI(title="md2pdf")

MAX_UPLOAD_BYTES = 50 * 1024 * 1024  # 50 MB
ALLOWED_TARGETS = frozenset({"pdf", "docx", "md"})

CSS = """
@page {
    size: A4;
    margin: 28mm 22mm 24mm 22mm;
    @bottom-center {
        content: counter(page);
        font-family: 'Inter', 'Segoe UI', sans-serif;
        font-size: 9pt;
        color: #999;
    }
}
body {
    font-family: 'Inter', 'Segoe UI', 'Liberation Sans', 'DejaVu Sans', sans-serif;
    font-size: 10.5pt;
    line-height: 1.6;
    color: #1a1a2e;
}
h1 {
    font-size: 20pt;
    font-weight: 800;
    color: #0f172a;
    margin-top: 0;
    margin-bottom: 6pt;
    padding-bottom: 8pt;
    border-bottom: 2.5pt solid #2563eb;
}
h2 {
    font-size: 14pt;
    font-weight: 700;
    color: #1e40af;
    margin-top: 22pt;
    margin-bottom: 8pt;
    padding-bottom: 4pt;
    border-bottom: 1pt solid #dbeafe;
}
h3 {
    font-size: 11.5pt;
    font-weight: 700;
    color: #1e293b;
    margin-top: 16pt;
    margin-bottom: 6pt;
}
p { margin: 6pt 0; text-align: justify; }
strong { color: #0f172a; }
hr { border: none; border-top: 1px solid #e2e8f0; margin: 14pt 0; }
ol, ul { margin: 6pt 0; padding-left: 20pt; }
ol li, ul li { margin-bottom: 6pt; }
table {
    width: 100%;
    border-collapse: collapse;
    margin: 10pt 0;
    font-size: 9.5pt;
}
th {
    background: #1e40af;
    color: white;
    font-weight: 600;
    padding: 8pt 10pt;
    text-align: left;
}
td {
    padding: 7pt 10pt;
    border-bottom: 1px solid #e2e8f0;
    vertical-align: top;
    line-height: 1.45;
}
tr:nth-child(even) td { background: #f8fafc; }
code {
    background: #f1f5f9;
    padding: 1pt 4pt;
    border-radius: 3pt;
    font-size: 9.5pt;
}
pre {
    background: #1e293b;
    color: #e2e8f0;
    padding: 12pt;
    border-radius: 6pt;
    font-size: 9pt;
    line-height: 1.5;
    overflow-x: auto;
}
pre code { background: none; color: inherit; padding: 0; }
blockquote {
    border-left: 3pt solid #2563eb;
    margin: 10pt 0;
    padding: 8pt 14pt;
    background: #f8fafc;
    font-style: italic;
}
"""


# ── helpers ──────────────────────────────────────────────

_FLAG_BOLD = 16
_FLAG_ITALIC = 2

MEDIA_TYPES = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "md": "text/markdown; charset=utf-8",
}


def _safe_url_fetcher(url):
    """Allow only data-URIs; block external requests to prevent SSRF."""
    if url.startswith("data:"):
        return default_url_fetcher(url)
    raise ValueError("External URL fetching is disabled")


def _html_to_pdf(html_body: str) -> bytes:
    """Wrap HTML body in a styled document and render to PDF."""
    page = (
        '<!DOCTYPE html><html lang="ru"><head><meta charset="utf-8">'
        f"<style>{CSS}</style></head><body>{html_body}</body></html>"
    )
    return HTML(string=page, url_fetcher=_safe_url_fetcher).write_pdf()


def _heading_level(max_size: float, is_bold: bool) -> int:
    """Classify a PDF text line as heading (1-3) or body (0) by font metrics."""
    if max_size >= 18:
        return 1
    if max_size >= 14 and is_bold:
        return 2
    if max_size >= 12 and is_bold:
        return 3
    return 0


def _safe_filename(raw: str) -> str:
    """Sanitize a user-supplied filename for Content-Disposition."""
    name = raw.rsplit("/", 1)[-1].rsplit("\\", 1)[-1]
    name = re.sub(r'[\x00-\x1f"\\]', "", name)
    return name or "converted"


def _attachment(data: bytes, base_name: str, ext: str) -> Response:
    safe_name = _safe_filename(base_name) + "." + ext
    return Response(
        content=data,
        media_type=MEDIA_TYPES[ext],
        headers={"Content-Disposition": f'attachment; filename="{safe_name}"'},
    )


# ── conversion functions ──────────────────────────────────

def md_to_pdf_bytes(md_text: str) -> bytes:
    html_body = markdown.markdown(
        md_text,
        extensions=["tables", "fenced_code", "nl2br", "sane_lists", "smarty"],
    )
    html_body = html_body.replace("[ ]", "\u2610").replace("[x]", "\u2611")
    return _html_to_pdf(html_body)


def docx_to_pdf_bytes(docx_bytes: bytes) -> bytes:
    result = mammoth.convert_to_html(io.BytesIO(docx_bytes))
    return _html_to_pdf(result.value)


def pdf_to_docx_bytes(pdf_bytes: bytes) -> bytes:
    word_doc = Document()

    with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
        for page_num in range(len(doc)):
            page = doc[page_num]
            blocks = page.get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE)["blocks"]

            for block in blocks:
                if block["type"] != 0:
                    continue
                for line in block["lines"]:
                    spans = line["spans"]
                    if not spans:
                        continue
                    text = "".join(s["text"] for s in spans).strip()
                    if not text:
                        continue

                    max_size = max(s["size"] for s in spans)
                    is_bold = all(s["flags"] & _FLAG_BOLD for s in spans)
                    level = _heading_level(max_size, is_bold)

                    if level:
                        word_doc.add_heading(text, level=level)
                    else:
                        p = word_doc.add_paragraph()
                        for span in spans:
                            run = p.add_run(span["text"])
                            run.font.size = Pt(span["size"] * 0.75)
                            if span["flags"] & _FLAG_BOLD:
                                run.bold = True
                            if span["flags"] & _FLAG_ITALIC:
                                run.italic = True
                            color = span.get("color", 0)
                            if color:
                                r = (color >> 16) & 0xFF
                                g = (color >> 8) & 0xFF
                                b = color & 0xFF
                                if (r, g, b) != (0, 0, 0):
                                    run.font.color.rgb = RGBColor(r, g, b)

            if page_num < len(doc) - 1:
                word_doc.add_page_break()

    buf = io.BytesIO()
    word_doc.save(buf)
    return buf.getvalue()


def pdf_to_md_text(pdf_bytes: bytes) -> str:
    md_parts = []

    with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
        for page in doc:
            blocks = page.get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE)["blocks"]
            page_lines = []

            for block in blocks:
                if block["type"] != 0:
                    continue
                for line in block["lines"]:
                    spans = line["spans"]
                    if not spans:
                        continue
                    text = "".join(s["text"] for s in spans).strip()
                    if not text:
                        continue

                    max_size = max(s["size"] for s in spans)
                    is_bold = all(s["flags"] & _FLAG_BOLD for s in spans)
                    level = _heading_level(max_size, is_bold)

                    if level:
                        page_lines.append(f"{'#' * level} {text}")
                    elif is_bold:
                        page_lines.append(f"**{text}**")
                    else:
                        page_lines.append(text)

            md_parts.append("\n\n".join(page_lines))

    return "\n\n---\n\n".join(md_parts)


# ── routes ──────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
async def index():
    return FRONTEND_HTML


@app.post("/convert")
async def convert(file: UploadFile = File(...), to: str = Query("pdf")):
    if to not in ALLOWED_TARGETS:
        raise HTTPException(400, f"Invalid target format: {to}")

    content = await file.read()
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "File too large (max 50 MB)")

    fname = file.filename.lower()
    base_name = file.filename.rsplit(".", 1)[0]

    if fname.endswith(".md") and to == "pdf":
        try:
            md_text = content.decode("utf-8")
        except UnicodeDecodeError:
            raise HTTPException(400, "File must be UTF-8 encoded")
        return _attachment(md_to_pdf_bytes(md_text), base_name, "pdf")

    if fname.endswith(".docx") and to == "pdf":
        return _attachment(docx_to_pdf_bytes(content), base_name, "pdf")

    if fname.endswith(".pdf") and to == "docx":
        return _attachment(pdf_to_docx_bytes(content), base_name, "docx")

    if fname.endswith(".pdf") and to == "md":
        md = pdf_to_md_text(content)
        return _attachment(md.encode("utf-8"), base_name, "md")

    raise HTTPException(400, f"Unsupported conversion: .{fname.rsplit('.', 1)[-1]} \u2192 .{to}")


@app.get("/health")
async def health():
    return {"status": "ok"}


# ── inline frontend ─────────────────────────────────────

FRONTEND_HTML = r"""<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>md2pdf — конвертер файлов</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;600&family=Outfit:wght@300;500;700&display=swap" rel="stylesheet">
<style>
*,*::before,*::after{box-sizing:border-box;margin:0;padding:0}

:root {
  --bg: #0c0c0f;
  --surface: #16161a;
  --surface2: #1e1e24;
  --border: #2a2a32;
  --text: #e8e6e3;
  --text2: #94929d;
  --accent: #6c63ff;
  --accent-glow: rgba(108,99,255,.15);
  --green: #34d399;
  --red: #f87171;
  --radius: 14px;
}

body {
  font-family: 'Outfit', sans-serif;
  background: var(--bg);
  color: var(--text);
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
  overflow: hidden;
}

/* ambient glow */
body::before {
  content: '';
  position: fixed;
  top: -40%; left: -20%;
  width: 80vw; height: 80vw;
  background: radial-gradient(circle, rgba(108,99,255,.06) 0%, transparent 70%);
  pointer-events: none;
  z-index: 0;
}

.card {
  position: relative;
  z-index: 1;
  width: 100%;
  max-width: 520px;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 40px;
}

/* header */
.logo {
  font-family: 'JetBrains Mono', monospace;
  font-size: 13px;
  font-weight: 600;
  letter-spacing: 2px;
  text-transform: uppercase;
  color: var(--accent);
  margin-bottom: 8px;
}
.title {
  font-size: 28px;
  font-weight: 700;
  line-height: 1.2;
  margin-bottom: 6px;
}
.subtitle {
  color: var(--text2);
  font-size: 15px;
  font-weight: 300;
  margin-bottom: 24px;
}

/* mode selector */
.modes {
  display: flex;
  gap: 6px;
  margin-bottom: 24px;
  flex-wrap: wrap;
}
.mode {
  flex: 1;
  min-width: 0;
  padding: 10px 6px;
  border: 1px solid var(--border);
  border-radius: 8px;
  background: var(--bg);
  color: var(--text2);
  font-family: 'JetBrains Mono', monospace;
  font-size: 11px;
  font-weight: 400;
  cursor: pointer;
  transition: all .2s;
  text-align: center;
  white-space: nowrap;
}
.mode:hover {
  border-color: var(--accent);
  color: var(--text);
}
.mode.active {
  background: var(--accent-glow);
  border-color: var(--accent);
  color: var(--accent);
  font-weight: 600;
}

/* drop zone */
.dropzone {
  border: 2px dashed var(--border);
  border-radius: var(--radius);
  padding: 48px 24px;
  text-align: center;
  cursor: pointer;
  transition: all .2s;
  background: var(--bg);
  position: relative;
}
.dropzone:hover, .dropzone.drag {
  border-color: var(--accent);
  background: var(--accent-glow);
}
.dropzone input { display: none; }

.dz-icon {
  width: 48px; height: 48px;
  margin: 0 auto 16px;
  border-radius: 12px;
  background: var(--surface2);
  display: flex;
  align-items: center;
  justify-content: center;
}
.dz-icon svg { width: 24px; height: 24px; color: var(--accent); }
.dz-text { font-size: 15px; color: var(--text2); font-weight: 300; }
.dz-text strong { color: var(--accent); font-weight: 500; }
.dz-hint { font-size: 12px; color: var(--text2); margin-top: 8px; opacity: .6; }

/* file list */
.files { margin-top: 20px; display: flex; flex-direction: column; gap: 8px; }
.file-row {
  display: flex;
  align-items: center;
  gap: 12px;
  background: var(--bg);
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 12px 16px;
  font-family: 'JetBrains Mono', monospace;
  font-size: 13px;
  animation: slideIn .25s ease;
}
@keyframes slideIn { from { opacity:0; transform:translateY(8px) } }

.file-row .name { flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.file-row .size { color: var(--text2); font-size: 11px; flex-shrink: 0; }
.file-row .remove {
  background: none; border: none; color: var(--text2); cursor: pointer;
  padding: 2px; display: flex; transition: color .15s;
}
.file-row .remove:hover { color: var(--red); }

/* button */
.btn {
  margin-top: 24px;
  width: 100%;
  padding: 14px;
  border: none;
  border-radius: 10px;
  background: var(--accent);
  color: #fff;
  font-family: 'Outfit', sans-serif;
  font-size: 15px;
  font-weight: 600;
  cursor: pointer;
  transition: all .2s;
  letter-spacing: .3px;
}
.btn:hover { filter: brightness(1.12); transform: translateY(-1px); }
.btn:active { transform: translateY(0); }
.btn:disabled {
  opacity: .35;
  cursor: not-allowed;
  transform: none;
  filter: none;
}

/* status */
.status {
  margin-top: 16px;
  text-align: center;
  font-size: 13px;
  min-height: 20px;
}
.status.ok { color: var(--green); }
.status.err { color: var(--red); }
.status.loading { color: var(--text2); }

/* spinner */
.spinner {
  display: inline-block;
  width: 14px; height: 14px;
  border: 2px solid var(--border);
  border-top-color: var(--accent);
  border-radius: 50%;
  animation: spin .6s linear infinite;
  vertical-align: middle;
  margin-right: 6px;
}
@keyframes spin { to { transform: rotate(360deg) } }

.footer {
  margin-top: 28px;
  text-align: center;
  font-size: 11px;
  color: var(--text2);
  opacity: .5;
}
</style>
</head>
<body>
<div class="card">
  <div class="logo">md2pdf</div>
  <div class="title">Конвертер файлов</div>
  <div class="subtitle">MD, Word, PDF — конвертируйте между форматами</div>

  <div class="modes">
    <button class="mode active" data-mode="md-pdf">MD → PDF</button>
    <button class="mode" data-mode="docx-pdf">DOCX → PDF</button>
    <button class="mode" data-mode="pdf-docx">PDF → DOCX</button>
    <button class="mode" data-mode="pdf-md">PDF → MD</button>
  </div>

  <div class="dropzone" id="dropzone">
    <input type="file" id="fileInput" accept=".md" multiple>
    <div class="dz-icon">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
        <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>
        <polyline points="17 8 12 3 7 8"/>
        <line x1="12" y1="3" x2="12" y2="15"/>
      </svg>
    </div>
    <div class="dz-text"><strong>Нажмите</strong> или перетащите файлы</div>
    <div class="dz-hint">.md · UTF-8 · несколько файлов</div>
  </div>

  <div class="files" id="fileList"></div>

  <button class="btn" id="convertBtn" disabled>Конвертировать</button>
  <div class="status" id="status"></div>
  <div class="footer">weasyprint · PyMuPDF · mammoth · self-hosted</div>
</div>

<script>
const dropzone = document.getElementById('dropzone');
const fileInput = document.getElementById('fileInput');
const fileList = document.getElementById('fileList');
const convertBtn = document.getElementById('convertBtn');
const status = document.getElementById('status');
const dzHint = document.querySelector('.dz-hint');
const modeButtons = document.querySelectorAll('.mode');

let files = [];

const MODES = {
  'md-pdf':   { accept: '.md',   to: 'pdf',  ext: '.pdf',  hint: '.md · UTF-8 · несколько файлов' },
  'docx-pdf': { accept: '.docx', to: 'pdf',  ext: '.pdf',  hint: '.docx · несколько файлов' },
  'pdf-docx': { accept: '.pdf',  to: 'docx', ext: '.docx', hint: '.pdf · несколько файлов' },
  'pdf-md':   { accept: '.pdf',  to: 'md',   ext: '.md',   hint: '.pdf · несколько файлов' },
};

let currentMode = MODES['md-pdf'];

modeButtons.forEach(btn => {
  btn.addEventListener('click', () => {
    modeButtons.forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    currentMode = MODES[btn.dataset.mode];
    fileInput.accept = currentMode.accept;
    dzHint.textContent = currentMode.hint;
    files = [];
    render();
    status.textContent = '';
    status.className = 'status';
  });
});

function esc(s) {
  return s.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}

function formatSize(b) {
  if (b < 1024) return b + ' B';
  if (b < 1024 * 1024) return (b / 1024).toFixed(1) + ' KB';
  return (b / (1024 * 1024)).toFixed(1) + ' MB';
}

function render() {
  fileList.innerHTML = '';
  files.forEach((f, i) => {
    const row = document.createElement('div');
    row.className = 'file-row';
    row.innerHTML = `
      <span class="name">${esc(f.name)}</span>
      <span class="size">${formatSize(f.size)}</span>
      <button class="remove" data-i="${i}" title="Удалить">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
      </button>`;
    fileList.appendChild(row);
  });
  convertBtn.disabled = files.length === 0;
}

function addFiles(list) {
  const ext = currentMode.accept;
  for (const f of list) {
    if (f.name.toLowerCase().endsWith(ext) && !files.some(x => x.name === f.name)) {
      files.push(f);
    }
  }
  render();
}

fileList.addEventListener('click', e => {
  const btn = e.target.closest('.remove');
  if (btn) { files.splice(+btn.dataset.i, 1); render(); }
});

dropzone.addEventListener('click', () => fileInput.click());
fileInput.addEventListener('change', () => { addFiles(fileInput.files); fileInput.value = ''; });

dropzone.addEventListener('dragover', e => { e.preventDefault(); dropzone.classList.add('drag'); });
dropzone.addEventListener('dragleave', () => dropzone.classList.remove('drag'));
dropzone.addEventListener('drop', e => {
  e.preventDefault();
  dropzone.classList.remove('drag');
  addFiles(e.dataTransfer.files);
});

convertBtn.addEventListener('click', async () => {
  if (!files.length) return;
  convertBtn.disabled = true;
  status.className = 'status loading';
  status.innerHTML = `<span class="spinner"></span>Конвертирую ${files.length} файл(ов)…`;

  let ok = 0, fail = 0;

  for (const f of files) {
    try {
      const fd = new FormData();
      fd.append('file', f);
      const res = await fetch(`/convert?to=${currentMode.to}`, { method: 'POST', body: fd });
      if (!res.ok) throw new Error(await res.text());
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = f.name.replace(/\.[^.]+$/i, currentMode.ext);
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      ok++;
    } catch (e) {
      fail++;
      console.error(f.name, e);
    }
  }

  if (fail === 0) {
    status.className = 'status ok';
    status.textContent = `✓ Готово — ${ok} файл(ов) скачано`;
  } else {
    status.className = 'status err';
    status.textContent = `${ok} скачано, ${fail} с ошибкой`;
  }

  files = [];
  render();
  setTimeout(() => { convertBtn.disabled = false; }, 500);
});
</script>
</body>
</html>
"""
