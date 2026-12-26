"""Baut docs/index.html aus content/*.md und template.html.  Aufruf: pip install markdown && python build.py"""
import base64, html, pathlib, re
import markdown

ROOT = pathlib.Path(__file__).parent
FORBIDDEN = {r"\d{1,3}(\.\d{1,3}){3}": "IP-Adresse", r"(?i)\bpw\s*:|passwor[dt]\s*:": "Passwort",
             r"\b\d{2}-\d{3}-\d{3}\b": "Matrikelnummer",
             r"\bCHF\b|\bFr\.\s*\d": "Betrag"}
pages = []
for f in sorted((ROOT / "content").glob("*.md")):
    raw = f.read_text(encoding="utf-8")
    for pat, name in FORBIDDEN.items():
        if re.search(pat, raw):
            raise SystemExit(f"{f.name}: {name} gehört nicht auf eine öffentliche Seite.")
    head, body = raw.split("\n---\n", 1)
    meta = dict(line.split(": ", 1) for line in head.splitlines())
    h = markdown.markdown(body, extensions=["tables", "sane_lists"])
    h = re.sub(r"==(.+?)==", r"<mark>\1</mark>", h)
    h = h.replace("<table>", '<div class="scroll"><table>').replace("</table>", "</table></div>")
    # Absätze mit EN:/DE: werden zu Textblöcken mit Kopierknopf
    h = re.sub(r"<p><em>(EN|DE):</em> (.*?)</p>", lambda m:
        f'<div class="copy" lang="{m[1].lower()}"><div><b>{"English" if m[1]=="EN" else "Deutsch"}</b>'
        f'<button type="button" class="cp">{"Copy text" if m[1]=="EN" else "Text kopieren"}</button></div><p>{m[2]}</p></div>', h, flags=re.S)
    # Listen aus «Stichwort: Text» werden zu Zeilen ohne Aufzählungszeichen, der Block nach «Required» wird hervorgehoben
    def rows(m):
        items = re.findall(r"<li>(.*?)</li>", m[1], flags=re.S)
        parts = [re.match(r"\s*(?:<p>)?<strong>(.*?):</strong>\s*(.*?)(?:</p>)?\s*$", i, flags=re.S) for i in items]
        if not all(parts):
            return m[0]
        return '<dl class="rows">' + "".join(f"<div><dt>{p[1]}</dt><dd>{p[2]}</dd></div>" for p in parts) + "</dl>"
    h = re.sub(r"<ul>(.*?)</ul>", rows, h, flags=re.S)
    h = re.sub(r'(<h2>Required</h2>\s*<dl.*?</dl>)', r'<section class="req">\1</section>', h, flags=re.S)
    if f.stem.endswith("rasci"):  # Rollenbeschreibungen einklappen
        h = re.sub(r"<h3>(.*?)</h3>(.*?)(?=<h[23]>|$)", r"<details><summary>\1</summary>\2</details>", h, flags=re.S)
    pages.append({"id": f.stem.split("-", 1)[1], "html": h, **meta})

e = html.escape
sections = "\n".join(
    f'<article id="{p["id"]}" data-k="{e(p["keywords"])}" hidden><a class="back" href="#home">All topics</a><h1 tabindex="-1">{e(p["title"])}</h1>{p["html"]}</article>'
    for p in pages)
icon = lambda n: re.sub(r'<!--.*?-->', '', (ROOT / 'assets/icons' / f'{n}.svg').read_text(encoding='utf-8'), flags=re.S).replace('<svg ', '<svg aria-hidden="true" fill="currentColor" ', 1)
card = lambda p: f'<li><a href="#{p["id"]}">{icon(p["icon"])}<strong>{e(p["title"])}</strong><span>{e(p["summary"])}</span></a></li>'
t = (ROOT / "template.html").read_text(encoding="utf-8")
out = (t.replace("{{situations}}", "".join(map(card, pages[:8]))).replace("{{reference}}", "".join(map(card, pages[8:])))
        .replace("{{articles}}", sections))
# Logo und Schrift direkt einbetten, damit die Seite nichts von fremden Servern lädt
for key, name, mime in [("logo", "cde-logo-en.png", "image/png"), ("roboto-400", "roboto-latin-400-normal.woff2", "font/woff2"),
                        ("roboto-700", "roboto-latin-700-normal.woff2", "font/woff2")]:
    out = out.replace("{{%s}}" % key, f"data:{mime};base64," + base64.b64encode((ROOT / "assets" / name).read_bytes()).decode())
(ROOT / "docs").mkdir(exist_ok=True)
(ROOT / "docs/index.html").write_text(out, encoding="utf-8")
(ROOT / "docs/.nojekyll").touch()
print(f"{len(pages)} Seiten, {len(out)//1024} KB")
