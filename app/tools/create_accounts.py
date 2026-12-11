#!/usr/bin/env python3
"""Schülerkonten aus einer CSV-Liste anlegen – mit zufälligen 4-stelligen PINs.

Eingabe-CSV (UTF-8, mit Kopfzeile):
    username,class
    mollerfr,S3 DE-a
    ...

    Lehrkräfte (--role teacher) brauchen keine Klasse: Spalte leer lassen.

    username = Teil vor dem @ des Teams-Logins (mollerfr@student.eursc.eu → mollerfr)

Aufruf:
    PB_URL=http://127.0.0.1:8090 PB_ADMIN=admin@… PB_PASSWORD=… \\
        python3 tools/create_accounts.py klasse.csv --year 2026/27

Ausgabe: <eingabe>-pins.csv mit username, class, pin – zum Ausdrucken und
Austeilen. Die Datei enthält Zugangsdaten: nicht ins Repo, nach dem
Austeilen löschen. Schon vorhandene Konten werden übersprungen (keine neue
PIN); mit --reset-pin bekommen sie eine neue.

Nur Python-Standardbibliothek, keine Installation nötig.
"""
import argparse, csv, json, os, secrets, sys, urllib.error, urllib.parse, urllib.request

URL = os.environ.get("PB_URL", "http://127.0.0.1:8090").rstrip("/")


def api(method, path, token=None, body=None):
    req = urllib.request.Request(URL + path, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", token)
    data = json.dumps(body).encode() if body is not None else None
    try:
        with urllib.request.urlopen(req, data) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as err:
        raise SystemExit(f"{method} {path}: HTTP {err.code} {err.read().decode()[:300]}")


def q(expr):
    return urllib.parse.quote(expr, safe="")


def find_one(token, coll, filt):
    res = api("GET", f"/api/collections/{coll}/records?perPage=1&filter={q(filt)}", token)
    return res["items"][0] if res["items"] else None


def esc(s):
    return s.replace("\\", "\\\\").replace('"', '\\"')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("csv")
    ap.add_argument("--year", required=True, help='Schuljahr, z. B. "2026/27"')
    ap.add_argument("--role", default="student", choices=["student", "teacher"])
    ap.add_argument("--reset-pin", action="store_true", help="vorhandenen Konten eine neue PIN geben")
    a = ap.parse_args()

    admin, pw = os.environ.get("PB_ADMIN"), os.environ.get("PB_PASSWORD")
    if not admin or not pw:
        sys.exit("PB_ADMIN und PB_PASSWORD (Superuser) als Umgebungsvariablen setzen.")
    token = api("POST", "/api/collections/_superusers/auth-with-password",
                body={"identity": admin, "password": pw})["token"]

    with open(a.csv, newline="", encoding="utf-8-sig") as f:
        rows = [r for r in csv.DictReader(f) if r.get("username", "").strip()]

    classes, out = {}, []
    for r in rows:
        user = r["username"].strip().lower().split("@")[0]
        cname = (r.get("class") or "").strip()
        if not cname and a.role == "student":
            sys.exit(f"{user}: Schüler brauchen eine Klasse.")
        if cname and cname not in classes:
            c = find_one(token, "classes", f'name="{esc(cname)}" && school_year="{esc(a.year)}"')
            classes[cname] = c or api("POST", "/api/collections/classes/records", token,
                                      {"name": cname, "school_year": a.year})
        pin = f"{secrets.randbelow(10000):04d}"
        existing = find_one(token, "users", f'username="{esc(user)}"')
        if existing and not a.reset_pin:
            print(f"übersprungen (existiert): {user}")
            continue
        body = {"username": user, "role": a.role, "class": classes[cname]["id"] if cname else "",
                "password": pin, "passwordConfirm": pin, "verified": True}
        if existing:
            api("PATCH", f"/api/collections/users/records/{existing['id']}", token, body)
        else:
            api("POST", "/api/collections/users/records", token, body)
        out.append({"username": user, "class": cname, "pin": pin})
        print(f"{'neue PIN' if existing else 'angelegt'}: {user} ({cname})")

    if out:
        target = os.path.splitext(a.csv)[0] + "-pins.csv"
        with open(target, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=["username", "class", "pin"])
            w.writeheader()
            w.writerows(out)
        os.chmod(target, 0o600)
        print(f"\n{len(out)} Zugangsdaten in {target} – nach dem Austeilen löschen.")


if __name__ == "__main__":
    main()
