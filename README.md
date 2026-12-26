# Teaching at CDE

Öffentliche Seite mit Regeln und Informationen für Lehrbeteiligte am CDE.

- `content/`: die Texte, eine Datei pro Thema (Markdown). Nur hier ändern. `==Text==` markiert offene Punkte gelb.
- `template.html`: Aussehen und Suche.
- `build.py`: erzeugt `docs/index.html` (`pip install markdown`, dann `python build.py`). Bricht ab bei IP-Adressen, Passwörtern, Matrikelnummern und Beträgen in CHF.
- `docs/`: die fertige Seite. GitHub Pages: Branch `main`, Ordner `/docs`.

Das Repository und die Seite sind öffentlich. Keine Personennamen, Zugangsdaten oder Angaben zu Studierenden aufnehmen.

## Gestaltung

Farben, Schrift und Radien folgen dem CDE Design System (hell und dunkel), die Werte stehen oben in `template.html`. Logo und Schrift Roboto (Lizenz: `assets/roboto-LICENSE.txt`) liegen in `assets/` und werden beim Bauen eingebettet. Die Icons sind Font Awesome Free (CC BY 4.0, `assets/icons/LICENSE.txt`); jede Seite nennt ihres in der Zeile `icon:`. Das Logo nie verändern und nur auf Weiss zeigen.
