import os
import tempfile
import markdown
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from weasyprint import HTML

app = FastAPI(title="md2pdf")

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


def md_to_pdf_bytes(md_text: str) -> bytes:
    html_body = markdown.markdown(
        md_text,
        extensions=["tables", "fenced_code", "nl2br", "sane_lists", "smarty"],
    )
    html_body = html_body.replace("[ ]", "☐").replace("[x]", "☑")

    full = f"""<!DOCTYPE html>
<html lang="ru">
<head><meta charset="utf-8"><style>{CSS}</style></head>
<body>{html_body}</body></html>"""

    return HTML(string=full).write_pdf()


# ── routes ──────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
async def index():
    return FRONTEND_HTML


@app.post("/convert")
async def convert(file: UploadFile = File(...)):
    if not file.filename.lower().endswith(".md"):
        raise HTTPException(400, "Only .md files are accepted")

    content = await file.read()
    try:
        md_text = content.decode("utf-8")
    except UnicodeDecodeError:
        raise HTTPException(400, "File must be UTF-8 encoded")

    pdf_bytes = md_to_pdf_bytes(md_text)
    out_name = file.filename.rsplit(".", 1)[0] + ".pdf"

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{out_name}"'},
    )


@app.get("/health")
async def health():
    return {"status": "ok"}


# ── inline frontend ─────────────────────────────────────

FRONTEND_HTML = r"""<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>md → pdf</title>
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
  margin-bottom: 32px;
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
  <div class="title">Markdown → PDF</div>
  <div class="subtitle">Загрузите .md файлы — получите красивые PDF</div>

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
  <div class="footer">weasyprint · self-hosted</div>
</div>

<script>
const dropzone = document.getElementById('dropzone');
const fileInput = document.getElementById('fileInput');
const fileList = document.getElementById('fileList');
const convertBtn = document.getElementById('convertBtn');
const status = document.getElementById('status');

let files = [];

function formatSize(b) {
  if (b < 1024) return b + ' B';
  return (b / 1024).toFixed(1) + ' KB';
}

function render() {
  fileList.innerHTML = '';
  files.forEach((f, i) => {
    const row = document.createElement('div');
    row.className = 'file-row';
    row.innerHTML = `
      <span class="name">${f.name}</span>
      <span class="size">${formatSize(f.size)}</span>
      <button class="remove" data-i="${i}" title="Удалить">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
      </button>`;
    fileList.appendChild(row);
  });
  convertBtn.disabled = files.length === 0;
}

function addFiles(list) {
  for (const f of list) {
    if (f.name.toLowerCase().endsWith('.md') && !files.some(x => x.name === f.name)) {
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
      const res = await fetch('/convert', { method: 'POST', body: fd });
      if (!res.ok) throw new Error(await res.text());
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = f.name.replace(/\.md$/i, '.pdf');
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
    status.textContent = `✓ Готово — ${ok} PDF скачано`;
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
