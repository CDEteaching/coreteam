# Teaching at CDE

Öffentliche Seite mit Regeln und Informationen für Lehrbeteiligte am CDE.

Die Texte stehen im Obsidian-Vault «CDEteaching» (OneDrive des Lehreteams), eine Notiz pro Thema. Nur dort ändern.

- `build.py`: `pip install markdown pyyaml`, dann
  - `python build.py public <Vault>`: erzeugt `docs/index.html`, liest nur `public-coreteam`
  - `python build.py students <Vault>`: erzeugt `dist/students/index.html`, die Seite für Studierende, liest nur `public-students`
  - `python build.py internal <Vault>`: erzeugt `dist/CDE-Teaching-intern.html`, eine einzige Datei mit allen Ordnern. Sie gehört in den Vault, nie in dieses Repository.
- Serverpfade ab `\education\` sind in der internen Datei anklickbar. Die Serveradresse steht nur im Vault (`internal/_Server.md`), nie hier.
- Bricht ab bei Passwörtern und Matrikelnummern, in den `public`-Ordnern auch bei IP-Adressen und Beträgen in CHF, und bei Links auf Notizen, die in der Fassung fehlen.
- `template.html`: Aussehen und Suche. Teile zwischen `<!--internal-->` oder `<!--public-->` gelten nur für diese Fassung.
- `docs/`: die fertige Seite. GitHub Pages: Branch `main`, Ordner `/docs`.

Das Repository und die Seite sind öffentlich. Keine Personennamen, Zugangsdaten oder Angaben zu Studierenden aufnehmen.

## Gestaltung

Farben, Schrift und Radien folgen dem CDE Design System (hell und dunkel), die Werte stehen oben in `template.html`. Logo und Schrift Roboto (Lizenz: `assets/roboto-LICENSE.txt`) liegen in `assets/` und werden beim Bauen eingebettet. Die Icons sind Font Awesome Free (CC BY 4.0, `assets/icons/LICENSE.txt`); jede Seite nennt ihres in der Zeile `icon:`. Das Logo nie verändern und nur auf Weiss zeigen.

## Fahrplan pro Rolle

Das Fenster und die PDFs in `docs/roadmaps/` entstehen beim Bauen. Die Aufgaben kommen aus der Tabelle in der Notiz «10 Who does what (RASCI)», die Regeln wörtlich aus den Themenseiten, die Zuordnung steht in `roadmap.json`. Wird eine Regel oder Aufgabe umbenannt, bricht `build.py` mit einem Hinweis ab. Für die PDFs braucht es Chrome oder Chromium.

## Fehlermeldungen

Der Link am Fuss jeder Seite öffnet das Formular in `.github/ISSUE_TEMPLATE/report.yml` (öffentlich, braucht ein GitHub-Konto) oder eine E-Mail an die Studienleitung. Korrekturen gehen erst nach Freigabe durch die Studienleitung online. `Fixes #Nummer` im Commit schliesst die Meldung.
