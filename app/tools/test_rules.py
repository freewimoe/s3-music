#!/usr/bin/env python3
"""Prüft die Zugriffsregeln gegen einen laufenden Testserver.

NUR gegen eine Test-Datenbank laufen lassen: das Skript legt Freischaltungen
und Ergebnisse an und löst absichtlich eine Kontosperre aus.

    PB_URL=… PB_ADMIN=… PB_PASSWORD=… python3 tools/test_rules.py pins.csv lehrer-pins.csv

pins.csv: mind. zwei Schüler in Klasse A und einer in Klasse B (Ausgabe von create_accounts.py).
"""
import csv, json, os, sys, urllib.error, urllib.parse, urllib.request

URL = os.environ.get("PB_URL", "http://127.0.0.1:8090").rstrip("/")
ok_count = fail_count = 0


def call(method, path, token=None, body=None):
    req = urllib.request.Request(URL + path, method=method, headers={"Content-Type": "application/json"})
    if token:
        req.add_header("Authorization", token)
    try:
        with urllib.request.urlopen(req, json.dumps(body).encode() if body is not None else None) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def check(name, cond):
    global ok_count, fail_count
    print(("  ok   " if cond else "  FAIL ") + name)
    ok_count, fail_count = ok_count + bool(cond), fail_count + (not cond)


def login(user, pin):
    return call("POST", "/api/collections/users/auth-with-password", body={"identity": user, "password": pin})


def main():
    pins = list(csv.DictReader(open(sys.argv[1], encoding="utf-8")))
    teacher = next(csv.DictReader(open(sys.argv[2], encoding="utf-8")))
    cls = sorted({p["class"] for p in pins})
    a1, a2 = [p for p in pins if p["class"] == cls[0]][:2]
    b1 = next(p for p in pins if p["class"] == cls[1])

    st, su = call("POST", "/api/collections/_superusers/auth-with-password",
                  body={"identity": os.environ["PB_ADMIN"], "password": os.environ["PB_PASSWORD"]})
    adm = su["token"]
    mods = {m["slug"]: m for m in call("GET", "/api/collections/modules/records", adm)[1]["items"]}
    quiz = mods["eleanor-rigby-quiz"]
    tok = {}
    for p in (a1, a2, b1):
        tok[p["username"]] = login(p["username"], p["pin"])[1]
    rec_a1 = tok[a1["username"]]["record"]
    rec_b1 = tok[b1["username"]]["record"]
    ta1, ta2, tb1 = tok[a1["username"]]["token"], tok[a2["username"]]["token"], tok[b1["username"]]["token"]
    tt = login(teacher["username"], teacher["pin"])[1]["token"]

    print("Login")
    check("Schüler-Login mit Kürzel + PIN", bool(ta1))
    check("Antwort enthält keine Sperrfelder", "failed_logins" not in rec_a1 and "locked_until" not in rec_a1)

    print("Module vor Freischaltung")
    check("Schüler sieht kein Modul", call("GET", "/api/collections/modules/records", ta1)[1]["totalItems"] == 0)
    check("Lehrkraft sieht alle Module", call("GET", "/api/collections/modules/records", tt)[1]["totalItems"] == len(mods))
    st, _ = call("POST", "/api/collections/results/records", ta1,
                 {"user": rec_a1["id"], "module": quiz["id"], "score": 1, "max_score": 1})
    check("Ergebnis für gesperrtes Modul abgelehnt", st >= 400)

    print("Freischaltung für Klasse A")
    call("POST", "/api/collections/class_modules/records", adm, {"class": rec_a1["class"], "module": quiz["id"]})
    check("Klasse A sieht das Quiz",
          [m["slug"] for m in call("GET", "/api/collections/modules/records", ta1)[1]["items"]] == ["eleanor-rigby-quiz"])
    check("Klasse B sieht weiterhin nichts", call("GET", "/api/collections/modules/records", tb1)[1]["totalItems"] == 0)
    st, _ = call("POST", "/api/collections/class_modules/records", ta1, {"class": rec_b1["class"], "module": quiz["id"]})
    check("Schüler kann nichts freischalten", st >= 400)

    print("Ergebnisse")
    st, _ = call("POST", "/api/collections/results/records", ta1,
                 {"user": rec_a1["id"], "module": quiz["id"], "item": "gesamt", "score": 7, "max_score": 10})
    check("eigenes Ergebnis speichern", st == 200)
    st, _ = call("POST", "/api/collections/results/records", ta2,
                 {"user": rec_a1["id"], "module": quiz["id"], "score": 0, "max_score": 10})
    check("Ergebnis für fremdes Konto abgelehnt", st >= 400)
    st, _ = call("POST", "/api/collections/results/records", ta1,
                 {"user": rec_a1["id"], "module": quiz["id"], "score": 99, "max_score": 10})
    check("Punktzahl über Maximum abgelehnt", st >= 400)
    st, _ = call("POST", "/api/collections/results/records", tb1,
                 {"user": rec_b1["id"], "module": quiz["id"], "score": 1, "max_score": 10})
    check("Klasse B kann für gesperrtes Modul nichts melden", st >= 400)
    check("Mitschüler sieht fremde Ergebnisse nicht",
          call("GET", "/api/collections/results/records", ta2)[1]["totalItems"] == 0)
    check("Lehrkraft sieht das Ergebnis", call("GET", "/api/collections/results/records", tt)[1]["totalItems"] >= 1)
    rid = call("GET", "/api/collections/results/records", ta1)[1]["items"][0]["id"]
    st, _ = call("PATCH", f"/api/collections/results/records/{rid}", ta1, {"score": 10})
    check("Ergebnis nachträglich ändern abgelehnt", st >= 400)

    print("Konten")
    check("Schüler sieht nur sich selbst", call("GET", "/api/collections/users/records", ta1)[1]["totalItems"] == 1)
    st, _ = call("PATCH", f"/api/collections/users/records/{rec_a1['id']}", ta1, {"role": "teacher"})
    check("Schüler kann sich nicht zur Lehrkraft machen", st >= 400)

    print("Freischaltung mit Datum in der Zukunft")
    fs = mods["eleanor-rigby-factsheet"]
    call("POST", "/api/collections/class_modules/records", adm,
         {"class": rec_a1["class"], "module": fs["id"], "unlocked_at": "2099-01-01 08:00:00.000Z"})
    check("noch nicht sichtbar",
          [m["slug"] for m in call("GET", "/api/collections/modules/records", ta1)[1]["items"]] == ["eleanor-rigby-quiz"])
    st, _ = call("POST", "/api/collections/results/records", ta1,
                 {"user": rec_a1["id"], "module": fs["id"], "score": 1, "max_score": 1})
    check("noch keine Ergebnisse möglich", st >= 400)

    print("Kontosperre")
    codes = [login(a2["username"], "0000" if a2["pin"] != "0000" else "1111")[0] for _ in range(5)]
    check("5 falsche PINs werden abgelehnt", all(c == 400 for c in codes))
    st, _ = login(a2["username"], a2["pin"])
    check("danach ist auch die richtige PIN gesperrt (429)", st == 429)
    st, _ = login(a1["username"], a1["pin"])
    check("andere Konten bleiben nutzbar", st == 200)

    print(f"\n{ok_count} ok, {fail_count} fehlgeschlagen")
    sys.exit(1 if fail_count else 0)


if __name__ == "__main__":
    main()
