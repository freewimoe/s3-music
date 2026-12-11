# S3 Musik – Lieder kennenlernen und verstehen

Unterrichtsmaterial für Musik in der S3 an der Europäischen Schule Karlsruhe: Songs analysieren, Hintergründe entdecken, Songwriting erleben. Alle Materialien gibt es auf Deutsch und Englisch.

Live: **https://s3-music.wir-fuer-lukas.com**

## Inhalt

| Song | Web | PDF |
| --- | --- | --- |
| The Beatles – „Eleanor Rigby“ (1966) | [Deutsch](songs/eleanor-rigby/de.html) · [English](songs/eleanor-rigby/en.html) | [DE](songs/eleanor-rigby/eleanor-rigby-factsheet-de-schueler.pdf) · [EN](songs/eleanor-rigby/eleanor-rigby-factsheet-en-student.pdf) |

Jedes Fact Sheet enthält Steckbrief, Hintergrund und Entstehung, musikalische Gestaltung, Wirkung und Entdeckungsfragen. Die Fragen verbinden das Notenblatt mit der Aufnahme: Wie findet man etwas in den Noten, wie hört man es?

## Lernbereich mit Login

Im Ordner [`app/`](app/README.md) liegt der Lernbereich: Schüler melden sich mit Teams-Kürzel und PIN an, machen Quizze und sehen ihren Stand. Module werden pro Klasse freigeschaltet, eigene Werkzeuge lassen sich über eine kleine Schnittstelle anbinden ([MODULES.md](app/MODULES.md)). Läuft mit PocketBase auf eigenem Server (zunächst n-1, später Hetzner).

## Aufbau

```
index.html                 Startseite des Portals
app/                       Lernbereich mit Login (PocketBase) – siehe app/README.md
songs/<song>/              Webseiten (de.html, en.html) und Schüler-PDFs
tools/build.py             erzeugt Webseiten und PDFs aus den Inhaltsdateien
tools/content/             Inhalte je Sprache (Python-Dictionaries)
tools/private/             Lösungen – nicht im Repo (siehe .gitignore)
teacher/                   Lehrer-PDFs mit Lösungsseite – nicht im Repo
```

## Bauen

Voraussetzung: Python 3 und Google Chrome oder Chromium (für den PDF-Druck).

```bash
python3 tools/build.py
```

Liegen die Lösungsdateien in `tools/private/`, entstehen zusätzlich die Lehrer-PDFs in `teacher/`.

## Bewusst nicht enthalten

- **Lösungen und Tests:** bleiben lokal, damit Schüler sie nicht vorab finden.
- **Notenblätter und Songtexte:** sind urheberrechtlich geschützt. Die Fragen verweisen auf Seiten und Systeme der im Unterricht ausgeteilten Klavier-Gesang-Fassung.

## Veröffentlichung

GitHub Pages (Branch `main`, Ordner `/`) mit eigener Domain über die Datei `CNAME`. Beim DNS-Anbieter von wir-fuer-lukas.com braucht es dafür einen Eintrag:

```
s3-music   CNAME   freewimoe.github.io.
```

## Lizenz

- Texte und Unterrichtsmaterial: [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/deed.de)
- Code (`tools/`): MIT

Ein Projekt von Wir für Lukas e.V.
