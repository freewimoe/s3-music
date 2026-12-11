/// <reference path="../pb_data/types.d.ts" />
// S3 Musik – Datenmodell
//
//   users          Schüler und Lehrkräfte (Login: username + PIN)
//   classes        Klassen, z. B. "S3 DE-a"
//   modules        Lernmodule: Quiz, Werkzeuge, Fact Sheets
//   class_modules  Freischaltung: welches Modul für welche Klasse ab wann
//   results        Ergebnisse, die Module melden (wer – was – wie viele Punkte)
//
// Grundregel: Schüler sehen nur sich selbst, ihre Klasse, die für ihre Klasse
// freigeschalteten Module und ihre eigenen Ergebnisse. Ändern dürfen sie nichts
// außer neue Ergebnisse anlegen. Alles andere macht die Lehrkraft bzw. der Admin.

migrate((app) => {
  const AUTH = '@request.auth.id != ""';
  const TEACHER = '@request.auth.role = "teacher"';

  // ---- classes ---------------------------------------------------------
  const classes = new Collection({
    type: "base",
    name: "classes",
    listRule: AUTH,
    viewRule: AUTH,
    createRule: null, updateRule: null, deleteRule: null,
    fields: [
      { type: "text", name: "name", required: true, max: 40 },
      { type: "text", name: "school_year", max: 9 },            // "2026/27"
      { type: "autodate", name: "created", onCreate: true },
    ],
    indexes: ["CREATE UNIQUE INDEX idx_classes_name ON classes (name, school_year)"],
  });
  app.save(classes);

  // ---- users (vorhandene Auth-Collection anpassen) ----------------------
  const users = app.findCollectionByNameOrId("users");

  users.fields.add(new TextField({
    name: "username", required: true, min: 3, max: 32,
    pattern: "^[a-z0-9._-]+$",                                   // Teams-Kürzel, z. B. mollerfr
  }));
  users.fields.add(new SelectField({
    name: "role", required: true, maxSelect: 1, values: ["student", "teacher"],
  }));
  users.fields.add(new RelationField({
    name: "class", collectionId: classes.id, maxSelect: 1, cascadeDelete: false,
  }));
  // Login-Schutz (siehe pb_hooks/lockout.pb.js) – für die API unsichtbar
  users.fields.add(new NumberField({ name: "failed_logins", hidden: true, onlyInt: true, min: 0 }));
  users.fields.add(new DateField({ name: "locked_until", hidden: true }));

  // E-Mail wird nicht gebraucht (Datensparsamkeit)
  const email = users.fields.getByName("email");
  email.required = false;

  // PIN statt Passwort: mindestens 4 Zeichen. Die 4-stellige Zufalls-PIN
  // erzeugt das Konten-Skript; Lehrkräfte können längere Passwörter haben.
  const pw = users.fields.getByName("password");
  pw.min = 4;

  users.passwordAuth.enabled = true;
  users.passwordAuth.identityFields = ["username"];
  users.oauth2.enabled = false;
  users.otp.enabled = false;
  users.mfa.enabled = false;

  users.listRule = "id = @request.auth.id || " + TEACHER;
  users.viewRule = "id = @request.auth.id || " + TEACHER;
  users.createRule = null;   // Konten legt nur das Skript / der Admin an
  users.updateRule = null;
  users.deleteRule = null;
  users.indexes.push("CREATE UNIQUE INDEX idx_users_username ON users (username)");
  app.save(users);

  // ---- modules -----------------------------------------------------------
  const modules = new Collection({
    type: "base",
    name: "modules",
    fields: [
      { type: "text", name: "slug", required: true, pattern: "^[a-z0-9-]+$", max: 60 },
      { type: "text", name: "title", required: true, max: 120 },
      { type: "text", name: "description", max: 500 },
      { type: "select", name: "kind", required: true, maxSelect: 1, values: ["quiz", "tool", "factsheet"] },
      { type: "text", name: "url", required: true, max: 300 },   // relativ, z. B. /modules/quiz/?set=eleanor-rigby
      { type: "number", name: "sort", onlyInt: true },
      { type: "autodate", name: "created", onCreate: true },
    ],
    indexes: ["CREATE UNIQUE INDEX idx_modules_slug ON modules (slug)"],
  });
  app.save(modules);

  // ---- class_modules (Freischaltung) -----------------------------------
  const classModules = new Collection({
    type: "base",
    name: "class_modules",
    fields: [
      { type: "relation", name: "class", required: true, collectionId: classes.id, maxSelect: 1, cascadeDelete: true },
      { type: "relation", name: "module", required: true, collectionId: modules.id, maxSelect: 1, cascadeDelete: true },
      { type: "date", name: "unlocked_at" },                    // leer = sofort
      { type: "autodate", name: "created", onCreate: true },
    ],
    indexes: ["CREATE UNIQUE INDEX idx_class_modules ON class_modules (class, module)"],
  });
  // freigeschaltet = gehört zur eigenen Klasse und Datum erreicht
  const UNLOCKED_ROW = '(unlocked_at = "" || unlocked_at <= @now)';
  classModules.listRule = TEACHER + " || (class = @request.auth.class && " + UNLOCKED_ROW + ")";
  classModules.viewRule = classModules.listRule;
  app.save(classModules);

  // Module sehen Schüler nur, wenn es für ihre Klasse eine passende Freischaltung gibt.
  // Alle Bedingungen auf @collection.class_modules beziehen sich auf DENSELBEN Datensatz.
  const MODULE_UNLOCKED =
    "@collection.class_modules.module ?= id && " +
    "@collection.class_modules.class ?= @request.auth.class && " +
    '(@collection.class_modules.unlocked_at ?= "" || @collection.class_modules.unlocked_at ?<= @now)';
  modules.listRule = TEACHER + " || (" + AUTH + " && " + MODULE_UNLOCKED + ")";
  modules.viewRule = modules.listRule;
  app.save(modules);

  // ---- results -----------------------------------------------------------
  const results = new Collection({
    type: "base",
    name: "results",
    fields: [
      { type: "relation", name: "user", required: true, collectionId: users.id, maxSelect: 1, cascadeDelete: true },
      { type: "relation", name: "module", required: true, collectionId: modules.id, maxSelect: 1, cascadeDelete: true },
      { type: "text", name: "item", max: 80 },                  // z. B. Frage- oder Aufgaben-ID
      { type: "number", name: "score", min: 0 },
      { type: "number", name: "max_score", min: 0 },
      { type: "json", name: "data", maxSize: 4000 },            // optionale Details
      { type: "autodate", name: "created", onCreate: true },
    ],
    indexes: ["CREATE INDEX idx_results_user ON results (user, module)"],
  });
  results.listRule = "user = @request.auth.id || " + TEACHER;
  results.viewRule = results.listRule;
  // Ergebnisse nur für sich selbst und nur für freigeschaltete Module
  results.createRule =
    AUTH + " && @request.body.user = @request.auth.id && " +
    "@collection.class_modules.module ?= @request.body.module && " +
    "@collection.class_modules.class ?= @request.auth.class && " +
    '(@collection.class_modules.unlocked_at ?= "" || @collection.class_modules.unlocked_at ?<= @now) && ' +
    "(@request.body.max_score = 0 || @request.body.score <= @request.body.max_score)";
  results.updateRule = null;
  results.deleteRule = null;
  app.save(results);

  // ---- Rate Limit pro IP: großzügig, weil eine ganze Klasse über dieselbe
  // Schul-IP kommt. Den eigentlichen Schutz gegen PIN-Raten macht die
  // Kontosperre im Hook.
  const settings = app.settings();
  settings.rateLimits.enabled = true;
  settings.rateLimits.rules = [
    { label: "*:auth", audience: "", duration: 60, maxRequests: 120 },
    { label: "*:create", audience: "", duration: 10, maxRequests: 60 },
    { label: "/api/", audience: "", duration: 10, maxRequests: 600 },
  ];
  // Datensparsamkeit: Request-Logs ohne IP-Adressen, nach 7 Tagen gelöscht
  settings.logs.logIP = false;
  settings.logs.maxDays = 7;
  settings.meta.appName = "S3 Musik";
  app.save(settings);
}, (app) => {
  for (const name of ["results", "class_modules", "modules"]) {
    try { app.delete(app.findCollectionByNameOrId(name)); } catch (_) {}
  }
  const users = app.findCollectionByNameOrId("users");
  for (const f of ["username", "role", "class", "failed_logins", "locked_until"]) users.fields.removeByName(f);
  users.indexes = users.indexes.filter((i) => !i.includes("idx_users_username"));
  users.passwordAuth.identityFields = ["email"];
  app.save(users);
  try { app.delete(app.findCollectionByNameOrId("classes")); } catch (_) {}
});
