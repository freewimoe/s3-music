# Eigene Module anbinden

Ein Modul ist eine Webseite, z. B. die Kadenz-Werkstatt oder die Gehörbildung. Der Lernbereich bettet sie in einen `iframe` ein (`module.html`). Das Modul braucht **keinen** Login-Code und keine Datenbank. Es schickt seine Ergebnisse per `postMessage` an die umgebende Seite.

## Schnittstelle

```
Modul → Host   { type: "s3music:ready" }
Host  → Modul  { type: "s3music:hello", lang: "de" | "en", username: "mollerfr" }
Modul → Host   { type: "s3music:result", item: "kadenz-3", score: 4, max: 5, data: { … } }
Host  → Modul  { type: "s3music:saved", item: "kadenz-3" }
```

- `item`: frei wählbare ID der Aufgabe (max. 80 Zeichen). Für eine Gesamtwertung z. B. `"gesamt"`.
- `score` / `max`: Punkte. Der Server lehnt `score > max` ab.
- `data`: optionale Details als JSON (max. 4 KB), z. B. welche Akkorde gewählt wurden.
- Die Sprache kommt zusätzlich als `?lang=de|en` an die URL.

## Minimalbeispiel

```html
<script>
  const inHost = window.parent !== window;
  const send = (msg) => inHost && window.parent.postMessage(msg, location.origin);

  window.addEventListener("message", (ev) => {
    if (ev.source !== window.parent || ev.origin !== location.origin) return;
    if (ev.data?.type === "s3music:hello") console.log("Hallo", ev.data.username);
  });
  send({ type: "s3music:ready" });

  // … wenn eine Aufgabe fertig ist:
  send({ type: "s3music:result", item: "aufgabe-1", score: 3, max: 4 });
</script>
```

Ohne Host (direkt geöffnet) läuft das Modul einfach weiter, nur ohne Speichern.

## Modul registrieren

1. Dateien nach `app/pb_public/modules/<name>/` legen. Das Modul hat dann denselben Ursprung wie der Lernbereich, und die Prüfung von `origin` funktioniert ohne Ausnahmen.
2. Im Admin → `modules` einen Eintrag anlegen: `slug`, `title`, `description`, `kind` (`quiz` | `tool` | `factsheet`), `url` = `/modules/<name>/`.
   Dauerhaft und versioniert geht das als neue Migration, siehe `pb_migrations/1765450100_seed_modules.js`.
3. Im Admin → `class_modules` für die gewünschten Klassen freischalten.

Module mit externer URL (`https://…`) werden in „Mein Bereich“ als normaler Link in einem neuen Tab geöffnet, ohne Ergebnis-Speicherung.

## Warum so?

Das Prinzip heißt **lose Kopplung**: Module und Lernbereich kennen nur dieses kleine Nachrichtenformat. Jedes Werkzeug bleibt eigenständig nutzbar und testbar. Der Lernbereich lässt sich austauschen, etwa später mit Microsoft-Login statt PIN, ohne ein Modul anzufassen. Vertrauen muss man dem Modul nicht: Der Host schickt nur, was die Server-Regeln ohnehin erlauben (eigenes Konto, freigeschaltetes Modul, gültige Punkte).

## Neuer Quiz-Fragensatz

Datei `app/pb_public/modules/quiz/sets/<name>.json` nach dem Muster von `eleanor-rigby.json` anlegen (die erste Option ist jeweils richtig, die Engine mischt). Dann ein Modul mit `url` = `/modules/quiz/?set=<name>` registrieren.
