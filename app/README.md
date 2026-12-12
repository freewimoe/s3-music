# S3 Musik – Lernbereich mit Login

Schüler melden sich mit ihrem Teams-Kürzel und einer 4-stelligen PIN an, bearbeiten freigeschaltete Module (Quiz, Werkzeuge) und sehen ihren Stand. Die Lehrkraft sieht den Stand jeder Klasse und schaltet Module pro Klasse frei.

Technik: [PocketBase](https://pocketbase.io) (ein Programm: Datenbank SQLite, REST-API, Login, Admin-Oberfläche). Keine weiteren Abhängigkeiten, keine externen Dienste, kein Tracking.

## Aufbau

```
app/
  pb_migrations/   Datenmodell und API-Regeln (versioniert, werden beim Start angewendet)
  pb_hooks/        Server-Logik in JavaScript: Kontosperre, echte IP hinter dem Proxy, Admin nur lokal
  pb_public/       Oberfläche: Login, Mein Bereich, Modul-Host, Lehrer-Übersicht
    modules/quiz/  Quiz-Engine + Fragensätze (sets/*.json)
  tools/           create_accounts.py (Konten aus CSV), test_rules.py (Regeltests)
  deploy/          install.sh, systemd-Dienst, cloudflared-setup.sh
```

### Datenmodell

| Sammlung | Inhalt | Schüler dürfen … |
| --- | --- | --- |
| `users` | Kürzel, Rolle, Klasse, PIN (gehasht) | nur sich selbst sehen |
| `classes` | z. B. „S3 DE-a“, Schuljahr | Klassen sehen |
| `modules` | Quiz, Werkzeuge, Fact Sheets | nur für ihre Klasse freigeschaltete sehen |
| `class_modules` | Freischaltung Klasse × Modul, optional ab Datum | die eigenen Freischaltungen sehen |
| `results` | wer, welches Modul, Punkte, Details | nur eigene sehen, neue anlegen; nie ändern oder löschen |

Alle Regeln stehen in `pb_migrations/1765450000_init_s3_music.js` und werden vom Server bei **jeder** Anfrage geprüft, nicht im Browser. `tools/test_rules.py` prüft sie automatisch (22 Fälle).

### Schutz der PIN

Eine 4-stellige PIN hat 10.000 Möglichkeiten. Zwei Schichten:

1. **Kontosperre** (`pb_hooks/lockout.pb.js`): nach 5 falschen PINs ist das Konto 15 Minuten gesperrt. Durchprobieren dauert so im Schnitt rund 10 Tage.
2. **IP-Rate-Limit**: absichtlich großzügig (120 Logins/Minute pro IP), weil eine ganze Klasse über dieselbe Schul-IP kommt. Hinter dem Proxy zählt die echte Besucher-IP (`pb_hooks/proxy.pb.js`).

Die PINs vergibt `create_accounts.py` zufällig. Gespeichert wird nur ein bcrypt-Hash.

## Installation auf dem n-1

```bash
git clone https://github.com/freewimoe/s3-music.git
sudo bash s3-music/app/deploy/install.sh
sudo -u s3music /opt/s3-music/pocketbase superuser upsert DEINE@MAIL 'langes-passwort' --dir /opt/s3-music/pb_data
```

Der Dienst läuft danach als `s3-music` (systemd) auf `127.0.0.1:8090` – nur lokal. Admin-Oberfläche: `http://127.0.0.1:8090/_/` (über SSH-Tunnel: `ssh -L 8090:127.0.0.1:8090 n-1`, dann im Browser `http://127.0.0.1:8090/_/`).

### Von außen erreichbar machen

**n-1 (zu Hause): vorhandener Cloudflare Tunnel `wfl-services`.** Kein zweiter Tunnel, kein offener Port. Im Cloudflare-Dashboard: *Zero Trust → Networks → Tunnels → wfl-services → Published application routes → Add*: Hostname `s3-music-app.wir-fuer-lukas.com`, Service `HTTP 127.0.0.1:8090`. Der Tunnel übernimmt die Route ohne Neustart. Adresse: **https://s3-music-app.wir-fuer-lukas.com**.

- **Nur eine Ebene unter der Domain:** Cloudflares kostenloses Zertifikat gilt für `*.wir-fuer-lukas.com`, aber nicht für tiefere Namen wie `app.s3-music.wir-fuer-lukas.com`.
- **Admin bleibt intern:** `pb_hooks/admin_guard.pb.js` beantwortet `/_/` und den Superuser-Login mit 404, sobald eine Anfrage über den Proxy kommt. Admin-Arbeit und `create_accounts.py` laufen auf dem n-1 selbst oder per `ssh -L 8090:127.0.0.1:8090 n-1`.
- **Echte Besucher-IP:** `install.sh` setzt `S3_TRUSTED_PROXY_HEADER=CF-Connecting-IP`. So zählt das Rate-Limit jede IP einzeln (`pb_hooks/proxy.pb.js`).
- Rechner ohne Tunnel: `app/deploy/cloudflared-setup.sh` legt einen an. Ist schon einer vorhanden, ändert das Skript nichts und zeigt nur die Dashboard-Schritte.

**Hetzner: Caddy als Reverse Proxy** (holt das HTTPS-Zertifikat selbst):

```
s3-music-app.wir-fuer-lukas.com {
    reverse_proxy 127.0.0.1:8090
}
```

Installation dort mit `PROXY_HEADER=X-Forwarded-For sudo -E bash app/deploy/install.sh`. DNS bei Cloudflare (Zone wir-fuer-lukas.com): `A`-Eintrag `s3-music-app` → IP des Hetzner-Servers, Proxy-Status „DNS only“ (sonst lieber den Tunnel auch dort verwenden).

## Betrieb

| Aufgabe | Befehl / Ort |
| --- | --- |
| Konten anlegen | `PB_URL=… PB_ADMIN=… PB_PASSWORD=… python3 app/tools/create_accounts.py klasse.csv --year 2026/27` |
| Modul freischalten | Admin → `class_modules` → neuer Eintrag (Klasse, Modul, optional Datum) |
| Gesperrtes Konto entsperren | Admin → `users` → `locked_until` leeren |
| PIN vergessen | `create_accounts.py … --reset-pin` mit dem Kürzel in der CSV |
| Update | `cd /opt/s3-music/repo && sudo -u s3music git pull && sudo systemctl restart s3-music` |
| Logs | `journalctl -u s3-music -f` |
| Backups | Admin → Settings → Backups: täglich, 14 behalten; zusätzlich `pb_data/backups/` auf ein anderes Gerät kopieren |

CSV für Konten (UTF-8): `username,class` – Lehrkräfte mit `--role teacher` und leerer Klasse. Die erzeugte `*-pins.csv` enthält Zugangsdaten: ausdrucken, austeilen, löschen. Nie ins Repo.

## Umzug n-1 → Hetzner

Code kommt aus Git, Daten sind ein Ordner:

```bash
# auf Hetzner
sudo bash s3-music/app/deploy/install.sh && sudo systemctl stop s3-music
# auf dem n-1
sudo systemctl stop s3-music
sudo rsync -a /opt/s3-music/pb_data/ hetzner:/opt/s3-music/pb_data/
# auf Hetzner
sudo chown -R s3music:s3music /opt/s3-music/pb_data && sudo systemctl start s3-music
```

Danach DNS umstellen.

## Testen

```bash
./pocketbase migrate up --dir /tmp/test_data --migrationsDir app/pb_migrations
./pocketbase superuser upsert admin@test.local 'test12345!' --dir /tmp/test_data
./pocketbase serve --dir /tmp/test_data --migrationsDir app/pb_migrations --hooksDir app/pb_hooks --publicDir app/pb_public
# zweites Terminal: Testkonten anlegen (2 Schüler Klasse A, 1 Schüler Klasse B, 1 Lehrkraft), dann
python3 app/tools/test_rules.py klasse-pins.csv lehrer-pins.csv
```

`test_rules.py` nur gegen eine Test-Datenbank laufen lassen: Es legt Freischaltungen an und löst absichtlich eine Kontosperre aus.

## Datenschutz

Gespeichert werden nur: Kürzel, Klasse, PIN-Hash, Ergebnisse. Keine Klarnamen, keine E-Mail-Adressen. Die Server-Logs enthalten keine IP-Adressen und werden nach 7 Tagen gelöscht (in der Migration eingestellt). Es gibt keine Cookies; das Login-Token liegt im localStorage des Browsers. Vor dem Einsatz mit echten Schülern: Abstimmung mit Schulleitung bzw. Datenschutzstelle der ESK, Löschung zum Schuljahresende festlegen.
