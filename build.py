"""Baut aus den Notizen im Vault «CDEteaching» die öffentliche Seite des Lehrteams (docs/index.html),
die Seite für Studierende (dist/students/index.html) oder die interne Datei (dist/).
Aufruf: pip install markdown pyyaml && python build.py public|students|internal <Ordner des Vaults>"""
import base64, concurrent.futures, datetime, hashlib, html, json, pathlib, re, shutil, subprocess, sys, tempfile, urllib.parse
import markdown, yaml

ROOT = pathlib.Path(__file__).parent
if len(sys.argv) != 3 or sys.argv[1] not in ("public", "students", "internal"):
    raise SystemExit("Aufruf: python build.py public|students|internal <Ordner des Vaults>")
MODE, VAULT = sys.argv[1], pathlib.Path(sys.argv[2])
INTERNAL, STAFF = MODE == "internal", MODE != "students"
# Die beiden öffentlichen Seiten lesen nur ihren eigenen Ordner. Die interne Datei enthält alle.
FOLDERS = {"public": ["public-coreteam"], "students": ["public-students"], "internal": ["public-coreteam", "public-students", "internal"]}[MODE]
SECTIONS = {"public-coreteam": ["Topics", "Programmes and roles"], "public-students": ["Your studies", "Good to know"]}  # Reihenfolge auf der Startseite
FORBIDDEN = {r"(?i)\bpw\s*:|passwor[dt]\s*:": "Passwort", r"\b\d{2}-\d{3}-\d{3}\b": "Matrikelnummer"}
FORBIDDEN_PUBLIC = {r"\d{1,3}(\.\d{1,3}){3}": "IP-Adresse", r"\bCHF\b|\bFr\.\s*\d": "Betrag"}
# Verweise wie «RSL Art. 23» werden automatisch verlinkt (englische Fassungen, rechtsgültig ist die deutsche)
LAW = {"RSL": "https://www.philnat.unibe.ch/unibe/portal/fak_naturwis/content/e17061/e148293/e874794/190612_RSL_Phil-nat18_englisch_ger.pdf",
       "study plan": "https://www.unibe.ch/e1006/e15237/e1524876/231129_SP_NachhaltigeEntwicklung_def_English_final_ger.pdf"}
title_of = lambda stem: re.sub(r"^\d+\s+", "", stem)  # «01 Planning a course» -> «Planning a course»
MIME = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".svg": "image/svg+xml", ".gif": "image/gif", ".webp": "image/webp"}

# Notizen einlesen. Dateien, deren Name mit _ beginnt, sind Hinweise zum Vault und erscheinen nirgends.
notes = {}
for folder in FOLDERS:
    for f in sorted((VAULT / folder).rglob("*.md")):
        if f.name.startswith("_"):
            continue
        raw = f.read_text(encoding="utf-8-sig").replace("\r\n", "\n")
        for pat, name in (FORBIDDEN if folder == "internal" else FORBIDDEN | FORBIDDEN_PUBLIC).items():
            if re.search(pat, raw):
                raise SystemExit(f"{folder}/{f.name}: {name} gehört nicht hierher.")
        m = re.match(r"---\n(.*?)\n---\n?(.*)", raw, flags=re.S)
        meta, body = (yaml.safe_load(m[1]) or {}, m[2]) if m else ({}, raw)
        title = title_of(f.stem)
        page = {"id": re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-"), "section": SECTIONS.get(folder, [""])[0], "icon": "clipboard-list", "summary": "", "keywords": ""}
        page |= {k: str(v) for k, v in meta.items() if v} | {"title": title, "folder": folder, "body": body}
        if f.stem in notes or page["id"] in [n["id"] for n in notes.values()]:
            raise SystemExit(f"{folder}/{f.name}: Name oder id gibt es schon.")
        notes[f.stem] = page


def obsidian(body, where, folder):
    """Übersetzt die Schreibweisen von Obsidian in gewöhnliches Markdown."""
    def embed(m):
        name = re.split(r"\\?\|", m[1])[0].split("/")[-1]
        hit = [p for d in FOLDERS for p in (VAULT / d).rglob(name)]
        if len(hit) != 1 or hit[0].suffix.lower() not in MIME:
            raise SystemExit(f"{where}: Bild «{name}» fehlt in {', '.join(FOLDERS)} oder ist kein Bild.")
        return f'<img src="data:{MIME[hit[0].suffix.lower()]};base64,{base64.b64encode(hit[0].read_bytes()).decode()}" alt="{html.escape(hit[0].stem)}">'

    def link(m):
        target, _, alias = m[1].replace("\\|", "|").partition("|")
        stem = target.split("#")[0].split("/")[-1]
        if stem not in notes:
            raise SystemExit(f"{where}: Der Link auf «{target}» führt zu keiner Notiz in {', '.join(FOLDERS)}.")
        return f"[{alias or notes[stem]['title']}](#{notes[stem]['id']})"

    body = re.sub(r"%%.*?%%", "", body, flags=re.S)  # Kommentare in Obsidian bleiben im Vault
    body = re.sub(r"!\[\[(.+?)\]\]", embed, body)
    body = re.sub(r"\[\[(.+?)\]\]", link, body)
    body = re.sub(r"^> \[!\w+\][+-]? *(.*)$", lambda m: f"> **{m[1]}**  " if m[1] else ">", body, flags=re.M)
    body = re.sub(r"(?<![\w(<\"'\[=/])(https?://[^\s<>|)]*[^\s<>|).,;:])", r"<\1>", body)
    # Obsidian braucht vor einer Liste keine Leerzeile, Markdown schon
    return re.sub(r"^(?!\s*(?:[-*+]|\d+\.) |\s*$|\s+)(.+)\n(?=(?:[-*+]|1\.) )", r"\1\n\n", body, flags=re.M)


pages = []
for stem, page in notes.items():
    body = obsidian(page.pop("body"), f"{page['folder']}/{stem}", page["folder"])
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
    h = re.sub(r"<ul>((?:(?!<ul>).)*?)</ul>", rows, h, flags=re.S)
    h = re.sub(r'(<h2>Required</h2>\s*<dl.*?</dl>)', r'<section class="req">\1</section>', h, flags=re.S)
    if page["id"] in ("rasci", "modules"):  # Rollen- und Modulbeschreibungen einklappen
        h = re.sub(r"<h3>(.*?)</h3>(.*?)(?=<h[23]>|$)", r"<details><summary>\1</summary>\2</details>", h, flags=re.S)
    pages.append({**page, "html": h})

# Fahrplan pro Rolle: Aufgaben aus der RASCI-Tabelle, Regeln wörtlich aus den Themenseiten (Zuordnung in roadmap.json)
SITE = "https://cdeteaching.github.io/coreteam/"
plan = json.loads((ROOT / "roadmap.json").read_text(encoding="utf-8"))
by_id = {p["id"]: p["html"] for p in pages}
MEANS = {"A/R": "You are accountable and do it", "A": "You are accountable", "R": "You do it", "S": "You support", "R/S": "You do it or support",
         "S/R": "You support or do it", "(R)": "You contribute if agreed", "C": "You are consulted", "I": "You are informed", "C/I": "You are consulted or informed"}
plain = lambda s: html.unescape(re.sub(r"<[^>]+>", "", s)).strip()
table = [] if not STAFF else [[plain(c) for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", tr, flags=re.S)] for tr in re.findall(r"<tr>(.*?)</tr>", by_id["rasci"], flags=re.S)]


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


roadmaps = {rid: (name, roadmap(rid, column, name)) for rid, column, name in plan["roles"]} if STAFF else {}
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
cards = lambda folder, section=None: "".join(card(p) for p in pages if p["folder"] == folder and section in (None, p["section"]))
for p in pages:
    if p["folder"] in SECTIONS and p["section"] not in SECTIONS[p["folder"]]:
        raise SystemExit(f"{p['title']}: section «{p['section']}» gibt es nicht. Möglich sind {SECTIONS[p['folder']]}.")
extra = "".join(f'<h2>{name}</h2><ul class="tiles">{cards(folder)}</ul>' for folder, name in [("internal", "Only in this internal version"), ("public-students", "For students")] if cards(folder))
MAIN = "public-coreteam" if STAFF else "public-students"
today = datetime.date.today().strftime("%d %B %Y").lstrip("0")
t = (ROOT / "template.html").read_text(encoding="utf-8")
# Teile zwischen <!--public-->, <!--students--> oder <!--internal--> und dem Schlusszeichen kommen nur in die jeweilige Fassung,
# Teile zwischen <!--staff--> in die öffentliche Seite des Lehrteams und in die interne Datei
for part, keep in {"staff": STAFF, "public": MODE == "public", "students": MODE == "students", "internal": INTERNAL}.items():
    t = re.sub(rf"<!--{part}-->(.*?)<!--/{part}-->", r"\1" if keep else "", t, flags=re.S)
out = (t.replace("{{situations}}", cards(MAIN, SECTIONS[MAIN][0])).replace("{{reference}}", cards(MAIN, SECTIONS[MAIN][1]))
        .replace("{{extra}}", extra).replace("{{today}}", today).replace("{{articles}}", sections).replace("{{roadmaps}}", templates))
# Logo und Schrift direkt einbetten, damit die Seite nichts von fremden Servern lädt
for key, name, mime in [("logo", "cde-logo-en.png", "image/png"), ("roboto-400", "roboto-latin-400-normal.woff2", "font/woff2"),
                        ("roboto-700", "roboto-latin-700-normal.woff2", "font/woff2")]:
    out = out.replace("{{%s}}" % key, f"data:{mime};base64," + base64.b64encode((ROOT / "assets" / name).read_bytes()).decode())

def no_server(text, where):
    """Letzte Sperre vor dem Schreiben: keine IP-Adresse und kein Serverlink in dem, was öffentlich wird."""
    text = re.sub(r'<svg.*?</svg>|base64,[A-Za-z0-9+/=]+', "", text, flags=re.S)
    if hit := re.search(r"(?<![\d.])\d{1,3}(?:\.\d{1,3}){3}(?![\d.])|file:/{2,}|\\\\[\w.-]+\\", text):
        raise SystemExit(f"{where}: «{hit[0]}» sieht nach einer Serveradresse aus. Nichts geschrieben.")


no_server("".join(body for _, body in roadmaps.values()), "Fahrplan-PDFs")  # die PDFs sind immer öffentlich
if not INTERNAL:
    no_server(out, "Seite")

# PDF pro Rolle, nur neu gedruckt, wenn sich der Inhalt geändert hat (braucht Chrome oder Chromium)
pdf_dir = ROOT / "docs/roadmaps"
pdf_dir.mkdir(exist_ok=True)
css = (ROOT / "roadmap-pdf.css").read_text(encoding="utf-8")
uri = lambda n, m: f"data:{m};base64," + base64.b64encode((ROOT / "assets" / n).read_bytes()).decode()
css = css.replace("{{roboto-400}}", uri("roboto-latin-400-normal.woff2", "font/woff2")).replace("{{roboto-700}}", uri("roboto-latin-700-normal.woff2", "font/woff2"))
digest = hashlib.sha256((css + json.dumps(roadmaps)).encode()).hexdigest()
stamp = pdf_dir / "source.sha256"
chrome = next(filter(None, map(shutil.which, ["google-chrome", "chromium", "chrome"])), None)
if STAFF and (not stamp.exists() or stamp.read_text().strip() != digest):
    if not chrome:
        raise SystemExit("Der Fahrplan hat sich geändert, für die PDFs fehlt Chrome oder Chromium.")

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
if INTERNAL:  # alles in einer Datei: die PDFs stecken als Daten darin
    pdfs = {rid: "data:application/pdf;base64," + base64.b64encode((pdf_dir / f"course-roadmap-{rid}.pdf").read_bytes()).decode() for rid in roadmaps}
    out = out.replace("{{pdfs}}", json.dumps(pdfs))
    # Serverpfade werden zu Links. Die Adresse steht nur im Vault, nie in diesem öffentlichen Repository.
    server_note = VAULT / "internal/_Server.md"
    server = re.search(r"\\\\([\w.-]+)", server_note.read_text(encoding="utf-8-sig")) if server_note.exists() else None
    if server:
        def server_link(m):
            path = html.unescape(m[1])
            url = f"file://{server[1]}" + urllib.parse.quote(path.replace("\\", "/"))
            return (f'<a href="{url}" target="_blank">{m[0]}</a> <button type="button" class="cpp" title="Copy path" aria-label="Copy path" '
                    f'data-p="{html.escape(chr(92) * 2 + server[1] + path)}">{icon("copy")}</button>')
        out = re.sub(r"<code>(\\education\\[^<]*)</code>", server_link, out)
    # Meldeknopf: der Link zum Formular steht nur im Vault. THEMA darin wird durch den Titel der Seite ersetzt.
    form_note = VAULT / "internal/_Meldeformular.md"
    form = re.search(r"https://forms\.[^\s<>`]+", form_note.read_text(encoding="utf-8-sig")) if form_note.exists() else None
    if form and form[0].count("THEMA") != 1:
        raise SystemExit("internal/_Meldeformular.md: Im Link muss THEMA genau einmal vorkommen.")
    out = out.replace("{{form}}", json.dumps(form[0] if form else ""))
    target = ROOT / "dist/CDE-Teaching-intern.html"
elif MODE == "students":
    target = ROOT / "dist/students/index.html"
else:
    target = ROOT / "docs/index.html"
    (ROOT / "docs/.nojekyll").touch()
target.parent.mkdir(parents=True, exist_ok=True)
target.write_text(out, encoding="utf-8")
print(f"{target}: {len(pages)} Seiten, {len(out)//1024} KB")
