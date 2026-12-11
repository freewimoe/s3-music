/// <reference path="../pb_data/types.d.ts" />
// Erste Module. Weitere Module (Kadenz-Werkstatt, Gehörbildung …) kommen
// als eigene Migration dazu oder werden im Admin angelegt.
migrate((app) => {
  const coll = app.findCollectionByNameOrId("modules");
  const seed = [
    {
      slug: "eleanor-rigby-quiz", kind: "quiz", sort: 10,
      title: "Quiz: Eleanor Rigby",
      description: "10 Fragen zu Hintergrund, Klang und Noten von „Eleanor Rigby“.",
      url: "/modules/quiz/?set=eleanor-rigby",
    },
    {
      slug: "eleanor-rigby-factsheet", kind: "factsheet", sort: 5,
      title: "Fact Sheet: Eleanor Rigby",
      description: "Hintergrund, Entstehung, Wirkung und Entdeckungsfragen zu Noten und Aufnahme.",
      url: "https://s3-music.wir-fuer-lukas.com/songs/eleanor-rigby/de.html",
    },
  ];
  for (const m of seed) {
    const r = new Record(coll);
    r.load(m);
    app.save(r);
  }
}, (app) => {
  for (const slug of ["eleanor-rigby-quiz", "eleanor-rigby-factsheet"]) {
    try { app.delete(app.findFirstRecordByData("modules", "slug", slug)); } catch (_) {}
  }
});
