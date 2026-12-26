"""Baut docs/index.html aus content/*.md und template.html.  Aufruf: pip install markdown && python build.py"""
import base64, concurrent.futures, datetime, hashlib, html, json, pathlib, re, shutil, subprocess, tempfile
import markdown

ROOT = pathlib.Path(__file__).parent
FORBIDDEN = {r"\d{1,3}(\.\d{1,3}){3}": "IP-Adresse", r"(?i)\bpw\s*:|passwor[dt]\s*:": "Passwort",
             r"\b\d{2}-\d{3}-\d{3}\b": "Matrikelnummer",
             r"\bCHF\b|\bFr\.\s*\d": "Betrag"}
# Verweise wie «RSL Art. 23» werden automatisch verlinkt (englische Fassungen, rechtsgültig ist die deutsche)
LAW = {"RSL": "https://www.philnat.unibe.ch/unibe/portal/fak_naturwis/content/e17061/e148293/e874794/190612_RSL_Phil-nat18_englisch_ger.pdf",
       "study plan": "https://www.unibe.ch/e1006/e15237/e1524876/231129_SP_NachhaltigeEntwicklung_def_English_final_ger.pdf"}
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
    h = re.sub(r"(RSL|study plan) (Art\. \d+)", lambda m: f'<a href="{LAW[m[1]]}">{m[1]} {m[2]}</a>', h)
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

# Fahrplan pro Rolle: Aufgaben aus der RASCI-Tabelle, Regeln wörtlich aus den Themenseiten (Zuordnung in roadmap.json)
SITE = "https://cdeteaching.github.io/coreteam/"
plan = json.loads((ROOT / "roadmap.json").read_text(encoding="utf-8"))
by_id = {p["id"]: p["html"] for p in pages}
MEANS = {"A/R": "You are accountable and do it", "A": "You are accountable", "R": "You do it", "S": "You support", "R/S": "You do it or support",
         "S/R": "You support or do it", "(R)": "You contribute if agreed", "C": "You are consulted", "I": "You are informed", "C/I": "You are consulted or informed"}
plain = lambda s: html.unescape(re.sub(r"<[^>]+>", "", s)).strip()
table = [[plain(c) for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", tr, flags=re.S)] for tr in re.findall(r"<tr>(.*?)</tr>", by_id["rasci"], flags=re.S)]


def rule(ref):
    page, label = ref.split("/", 1)
    l = re.escape(label)
    m = re.search(rf"<dt>{l}</dt><dd>(.*?)</dd>", by_id[page], flags=re.S) or re.search(rf"<h2>{l}</h2>\s*<p>(.*?)</p>", by_id[page], flags=re.S)
    if not m:
        raise SystemExit(f"roadmap.json: Regel «{ref}» gibt es nicht.")
    return m[1].replace(" (see below)", ' (see <a href="#preparing">Preparing the semester</a>)')


WHO = ["lead lecturer", "involved lecturers", "teaching assistant", "student assistant", "study administration", "study coordination"]
join = lambda names: " and ".join(filter(None, [", ".join(names[:-1]), names[-1]]))


def responsible(row, col):
    """Kurzer Hinweis für alle, die eine Aufgabe nicht selbst ausführen: wer verantwortlich ist und wer sie ausführt."""
    if "R" in row[col]:
        return ""
    lead = [w for w, x in zip(WHO, row[1:]) if "A" in x]
    if "A" in row[col]:
        return "carried out by " + join([w for w, x in zip(WHO, row[1:]) if "R" in x and x != "(R)"])
    doing = [w for w, x in zip(WHO, row[1:]) if "R" in x and "A" not in x and x != "(R)"]
    both = any("A" in x and "R" in x for x in row[1:])
    return f"Responsible: {join(lead)}" + (f"{', together with' if both else '. Carried out by:'} {join(doing)}" if doing else "") + "."


used = set()


def roadmap(rid, column, name):
    col, out = table[0].index(column), []
    for ph in plan["phases"]:
        items = ""
        for it in ph["items"]:
            if "row" in it:
                hit = [r for r in table if r[0].startswith(it["row"])]
                if len(hit) != 1:
                    raise SystemExit(f"roadmap.json: Zeile «{it['row']}» passt auf {len(hit)} Zeilen der RASCI-Tabelle.")
                used.add(hit[0][0])
                letter = hit[0][col]
                if not letter:
                    continue
                note, who = MEANS[letter], responsible(hit[0], col)
                if letter == "A":
                    note, who = f"{note}, {who}", ""
            elif rid in it["roles"]:
                letter, note, who = "R", "", ""
            else:
                continue
            passive = set(letter) <= set("CI/")
            if passive and "what" not in it:
                raise SystemExit(f"roadmap.json: «{it['task']}» braucht «what» (was gemacht wird).")
            who = f'<p class="who">{who}{" " + html.escape(it["what"]) if passive else ""}</p>' if who else ""
            rules = "" if passive else "".join(f"<p>{'<b>' + x.split('/', 1)[1] + ':</b> ' if len(it['rules']) > 1 else ''}{rule(x)}</p>" for x in it["rules"])
            items += f'<li{" class=passive" if passive else ""}><strong>{html.escape(it["task"])}</strong>{f"<em>{note}</em>" if note else ""}{who}{rules}</li>'
        if items:
            out.append(f'<h3>{ph["title"]}</h3><p class="when">{ph["when"]}</p><ul class="steps">{items}</ul>')
    intro = re.search(rf"<summary>{re.escape(name)}</summary>\s*<p>(.*?)</p>", by_id["rasci"], flags=re.S)[1]
    return f"<p>{intro}</p>" + "".join(out)


roadmaps = {rid: (name, roadmap(rid, column, name)) for rid, column, name in plan["roles"]}
missing = [r[0] for r in table[1:] if r[0] not in used and r[0] not in {"Term planning (start early enough)", "Term preparation", "Teaching delivery", "Student supervision"}]
if missing:
    raise SystemExit(f"roadmap.json: diese RASCI-Aufgaben fehlen: {missing}")
templates = "\n".join(f'<template id="rm-{rid}" data-name="{html.escape(name)}">{body}</template>' for rid, (name, body) in roadmaps.items())

e = html.escape
sections = "\n".join(
    f'<article id="{p["id"]}" data-k="{e(p["keywords"])}" hidden><a class="back" href="#home">All topics</a><h1 tabindex="-1">{e(p["title"])}</h1>{p["html"]}</article>'
    for p in pages)
icon = lambda n: re.sub(r'<!--.*?-->', '', (ROOT / 'assets/icons' / f'{n}.svg').read_text(encoding='utf-8'), flags=re.S).replace('<svg ', '<svg aria-hidden="true" fill="currentColor" ', 1)
card = lambda p: f'<li><a href="#{p["id"]}">{icon(p["icon"])}<strong>{e(p["title"])}</strong><span>{e(p["summary"])}</span></a></li>'
t = (ROOT / "template.html").read_text(encoding="utf-8")
out = (t.replace("{{situations}}", "".join(map(card, pages[:8]))).replace("{{reference}}", "".join(map(card, pages[8:])))
        .replace("{{articles}}", sections).replace("{{roadmaps}}", templates))
# Logo und Schrift direkt einbetten, damit die Seite nichts von fremden Servern lädt
for key, name, mime in [("logo", "cde-logo-en.png", "image/png"), ("roboto-400", "roboto-latin-400-normal.woff2", "font/woff2"),
                        ("roboto-700", "roboto-latin-700-normal.woff2", "font/woff2")]:
    out = out.replace("{{%s}}" % key, f"data:{mime};base64," + base64.b64encode((ROOT / "assets" / name).read_bytes()).decode())
(ROOT / "docs").mkdir(exist_ok=True)
(ROOT / "docs/index.html").write_text(out, encoding="utf-8")
(ROOT / "docs/.nojekyll").touch()

# PDF pro Rolle, nur neu gedruckt, wenn sich der Inhalt geändert hat (braucht Chrome oder Chromium)
pdf_dir = ROOT / "docs/roadmaps"
pdf_dir.mkdir(exist_ok=True)
css = (ROOT / "roadmap-pdf.css").read_text(encoding="utf-8")
uri = lambda n, m: f"data:{m};base64," + base64.b64encode((ROOT / "assets" / n).read_bytes()).decode()
css = css.replace("{{roboto-400}}", uri("roboto-latin-400-normal.woff2", "font/woff2")).replace("{{roboto-700}}", uri("roboto-latin-700-normal.woff2", "font/woff2"))
digest = hashlib.sha256((css + json.dumps(roadmaps)).encode()).hexdigest()
stamp = pdf_dir / "source.sha256"
chrome = next(filter(None, map(shutil.which, ["google-chrome", "chromium", "chrome"])), None)
if not stamp.exists() or stamp.read_text().strip() != digest:
    if not chrome:
        raise SystemExit("Der Fahrplan hat sich geändert, für die PDFs fehlt Chrome oder Chromium.")
    today = datetime.date.today().strftime("%d %B %Y").lstrip("0")

    def pdf(rid):
        name, body = roadmaps[rid]
        body = body.replace('href="#', f'href="{SITE}#')
        with tempfile.TemporaryDirectory() as tmp:
            src = pathlib.Path(tmp) / "r.html"
            src.write_text(f'<!DOCTYPE html><html lang="en"><meta charset="utf-8"><title>Course roadmap: {html.escape(name)}</title><style>{css}</style>'
                           f'<img src="{uri("cde-logo-en.png", "image/png")}" alt="University of Bern, CDE"><h1>Course roadmap</h1><h2>{html.escape(name)}</h2>{body}'
                           f'<footer>As of {today}. Current version: <a href="{SITE}">{SITE}</a>. The study regulations and the study plan take precedence. Questions: studienleitungne.cde@unibe.ch</footer>', encoding="utf-8")
            subprocess.run([chrome, "--headless", "--no-sandbox", "--disable-gpu", f"--user-data-dir={tmp}/p", "--no-pdf-header-footer",
                            f"--print-to-pdf={pdf_dir / f'course-roadmap-{rid}.pdf'}", src.as_uri()], check=True, capture_output=True, timeout=60)

    with concurrent.futures.ThreadPoolExecutor(3) as ex:
        list(ex.map(pdf, roadmaps))
    stamp.write_text(digest + "\n")
print(f"{len(pages)} Seiten, {len(out)//1024} KB")
