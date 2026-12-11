"""Build the Eleanor Rigby fact sheet for the web and as PDFs.

Usage:  python3 tools/build.py

Produces (from the repo root):
  songs/eleanor-rigby/de.html, en.html          web pages (screen layout)
  songs/eleanor-rigby/*-schueler.pdf / -student  student PDFs, 3 pages, no answers
  teacher/  (git-ignored)                        teacher PDFs incl. answer page,
                                                 only if tools/private/ exists

PDFs are printed with headless Chrome/Chromium.
"""
import html, re, shutil, subprocess, sys, tempfile, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
OUT = ROOT / "songs" / "eleanor-rigby"
TEACHER = ROOT / "teacher"

BASE_CSS = """
body { font-family: 'DejaVu Sans', 'Segoe UI', Arial, sans-serif; font-size: 10.5pt; line-height: 1.42; color: #1d1d1d; }
h1 { font-size: 19pt; margin: 0 0 2mm; color: #2b2b52; }
.sub { color: #666; font-size: 9.5pt; margin-bottom: 4mm; border-bottom: 2px solid #2b2b52; padding-bottom: 2mm; }
.lead { font-size: 11pt; font-style: italic; margin: 3mm 0 4mm; }
h2 { font-size: 13pt; color: #2b2b52; margin: 5mm 0 2mm; border-left: 4px solid #c9a227; padding-left: 2mm; break-after: avoid; }
p { margin: 0 0 2mm; }
table { border-collapse: collapse; width: 100%; margin: 1mm 0 3mm; font-size: 9.6pt; }
td, th { border: 1px solid #bbb; padding: 1.2mm 2mm; vertical-align: top; text-align: left; }
th { background: #ecebf4; }
tr { break-inside: avoid; }
td.k { background: #f5f5f9; font-weight: bold; width: 32%; }
ol.q { padding-left: 6mm; margin: 0; }
ol.q > li { margin-bottom: 2.5mm; break-inside: avoid; }
ol.q ul { margin: 0.6mm 0 0; padding-left: 5mm; list-style: none; }
.lab { font-weight: bold; color: #2b2b52; }
.ans { border-bottom: 1px dotted #999; height: 6mm; }
ul.w li { margin-bottom: 1.2mm; }
.src { font-size: 8.5pt; color: #666; }
.solutions { break-before: page; }
.note { background: #fbf6e3; border: 1px solid #e3d59c; padding: 2mm 3mm; font-size: 9.6pt; }
"""
PRINT_CSS = "@page { size: A4; margin: 16mm 16mm 18mm 16mm; }"
WEB_CSS = """
body { max-width: 46rem; margin: 0 auto; padding: 1.5rem 1.2rem 4rem; font-size: 17px; }
nav.top { font-size: 15px; margin-bottom: 1.2rem; display: flex; gap: 1rem; flex-wrap: wrap; }
nav.top a { color: #2b2b52; }
.ans { height: 1.6rem; }
h1 { font-size: 1.9rem; } h2 { font-size: 1.35rem; }
.sub { font-size: 14px; } .lead { font-size: 18px; }
table { font-size: 15px; } td, th { padding: .45rem .6rem; }
.src { font-size: 13px; }
"""

def esc(s):
    s = html.escape(s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    return re.sub(r"\*(.+?)\*", r"<i>\1</i>", s)

def render(c, sol=None, web=None):
    css = BASE_CSS + (WEB_CSS if web else PRINT_CSS)
    o = [f"<!DOCTYPE html><html lang='{c['lang']}'><head><meta charset='utf-8'>"
         f"<meta name='viewport' content='width=device-width, initial-scale=1'>"
         f"<title>{esc(c['title'])}</title><style>{css}</style></head><body>"]
    if web:
        o.append(f"<nav class='top'>{web}</nav>")
    o.append(f"<h1>{esc(c['title'])}</h1><div class='sub'>{esc(c['sub'])}</div>")
    o.append(f"<p class='lead'>{esc(c['lead'])}</p>")
    o.append(f"<h2>{esc(c['h_facts'])}</h2><table>")
    o += [f"<tr><td class='k'>{esc(k)}</td><td>{esc(v)}</td></tr>" for k, v in c["facts"]]
    o.append(f"</table><h2>{esc(c['h_bg'])}</h2>")
    o += [f"<p><b>{esc(l)}</b> {esc(t)}</p>" for l, t in c["bg"]]
    o.append(f"<h2>{esc(c['h_music'])}</h2>")
    o += [f"<p><b>{esc(l)}</b> {esc(t)}</p>" for l, t in c["music"]]
    o.append(f"<h2>{esc(c['h_impact'])}</h2><ul class='w'>")
    o += [f"<li><b>{esc(l)}</b> {esc(t)}</li>" for l, t in c["impact"]]
    o.append(f"</ul><p class='src'>{esc(c['source'])}: Wikipedia, “Eleanor Rigby” "
             f"(<a href='https://en.wikipedia.org/wiki/Eleanor_Rigby'>en.wikipedia.org/wiki/Eleanor_Rigby</a>)</p>")
    o.append(f"<h2>{esc(c['h_q'])}</h2><p>{esc(c['q_intro'])}</p><ol class='q'>")
    for title, notes, rec in c["questions"]:
        o.append(f"<li><b>{esc(title)}</b><ul>"
                 f"<li><span class='lab'>{esc(c['lab_score'])}</span> {esc(notes)}<div class='ans'></div></li>"
                 f"<li><span class='lab'>{esc(c['lab_rec'])}</span> {esc(rec)}<div class='ans'></div></li></ul></li>")
    o.append("</ol>")
    if sol:
        o.append(f"<div class='solutions'><h2>{esc(sol['h_sol'])}</h2><p>{esc(sol['sol_intro'])}</p><table><tr>")
        o.append("".join(f"<th>{esc(h)}</th>" for h in sol["sol_head"]) + "</tr>")
        o += [f"<tr><td>{i}</td><td>{esc(a)}</td><td>{esc(b)}</td></tr>" for i, (a, b) in enumerate(sol["solutions"], 1)]
        o.append(f"</table><p class='note'><b>{esc(sol['note_lab'])}</b> {esc(sol['note'])}</p></div>")
    o.append("</body></html>")
    return "\n".join(o)

def load(path, name):
    ns = {}
    exec(path.read_text(encoding="utf-8"), ns)
    return ns[name]

def chrome():
    for exe in ("google-chrome", "chromium", "chromium-browser"):
        if shutil.which(exe):
            return exe
    sys.exit("Chrome/Chromium nicht gefunden – PDFs können nicht erzeugt werden.")

def to_pdf(html_text, pdf_path):
    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as f:
        f.write(html_text)
    subprocess.run([chrome(), "--headless=new", "--no-sandbox", "--disable-gpu", "--no-pdf-header-footer",
                    f"--print-to-pdf={pdf_path}", f.name], check=True, capture_output=True)

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    langs = {
        "de": ("Deutsch", "schueler", "lehrkraft"),
        "en": ("English", "student", "teacher"),
    }
    for lang, (label, stud, teach) in langs.items():
        c = load(TOOLS / "content" / f"content_{lang}.py", lang.upper())
        other = "en" if lang == "de" else "de"
        back = "← S3 Musik" if lang == "de" else "← S3 Music"
        pdf_label = "PDF zum Ausdrucken" if lang == "de" else "Printable PDF"
        nav = (f"<a href='../../'>{back}</a><a href='{other}.html'>{langs[other][0]}</a>"
               f"<a href='eleanor-rigby-factsheet-{lang}-{stud}.pdf'>{pdf_label}</a>")
        (OUT / f"{lang}.html").write_text(render(c, web=nav), encoding="utf-8")
        to_pdf(render(c), OUT / f"eleanor-rigby-factsheet-{lang}-{stud}.pdf")
        priv = TOOLS / "private" / f"solutions_{lang}.py"
        if priv.exists():
            TEACHER.mkdir(exist_ok=True)
            to_pdf(render(c, sol=load(priv, "SOL")), TEACHER / f"eleanor-rigby-factsheet-{lang}-{teach}.pdf")
        print("built", lang)

if __name__ == "__main__":
    main()
