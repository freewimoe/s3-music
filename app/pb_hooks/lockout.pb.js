/// <reference path="../pb_data/types.d.ts" />
// Kontosperre gegen PIN-Raten.
//
// Eine 4-stellige PIN hat nur 10.000 Möglichkeiten. Das IP-Rate-Limit muss
// großzügig sein (eine ganze Klasse teilt sich die Schul-IP), deshalb zählt
// dieser Hook die Fehlversuche PRO KONTO:
//   nach MAX_FAILS falschen PINs ist das Konto LOCK_MINUTES gesperrt.
// Wer alle 10.000 PINs durchprobieren will, braucht so im Schnitt
// 5.000 / 5 × 15 min ≈ 10 Tage – und die Lehrkraft sieht es im Admin.

onRecordAuthWithPasswordRequest((e) => {
  const MAX_FAILS = 5;
  const LOCK_MINUTES = 15;

  const rec = e.record; // per username gefunden, Passwort noch nicht geprüft
  if (!rec) {
    return e.next(); // unbekannter Name: Standardfehler, nichts zu zählen
  }

  const lockedUntil = rec.getDateTime("locked_until");
  if (!lockedUntil.isZero() && lockedUntil.unix() > new DateTime().unix()) {
    throw new TooManyRequestsError(
      "Zu viele falsche PINs. Bitte in ein paar Minuten erneut versuchen oder die Lehrkraft fragen.",
    );
  }

  try {
    e.next(); // prüft die PIN und erzeugt bei Erfolg das Token
  } catch (err) {
    const fails = (rec.getInt("failed_logins") || 0) + 1;
    if (fails >= MAX_FAILS) {
      const until = new DateTime().add(LOCK_MINUTES * 60 * 1e9); // Nanosekunden
      rec.set("locked_until", until);
      rec.set("failed_logins", 0);
    } else {
      rec.set("failed_logins", fails);
    }
    e.app.unsafeWithoutHooks().save(rec);
    throw err;
  }

  if (rec.getInt("failed_logins") > 0 || !rec.getDateTime("locked_until").isZero()) {
    rec.set("failed_logins", 0);
    rec.set("locked_until", "");
    e.app.unsafeWithoutHooks().save(rec);
  }
}, "users");
