/// <reference path="../pb_data/types.d.ts" />
// Echte Besucher-IP hinter einem Proxy.
//
// Hinter Cloudflare Tunnel oder Caddy kommen alle Anfragen scheinbar von
// 127.0.0.1. Dann würde das IP-Rate-Limit alle Schüler zusammen zählen.
// Der Proxy schreibt die echte IP in einen Header; welchen, hängt vom
// Server ab – deshalb kommt er aus der Umgebungsvariable (systemd):
//
//   n-1 mit Cloudflare Tunnel:  S3_TRUSTED_PROXY_HEADER=CF-Connecting-IP
//   Hetzner mit Caddy:          S3_TRUSTED_PROXY_HEADER=X-Forwarded-For
//
// Sicher ist das nur, weil PocketBase ausschließlich auf 127.0.0.1 lauscht:
// Den Header kann so nur der Proxy setzen, nicht ein Besucher direkt.

onBootstrap((e) => {
  e.next();
  const header = ($os.getenv("S3_TRUSTED_PROXY_HEADER") || "").trim();
  const settings = e.app.settings();
  const current = settings.trustedProxy.headers || [];
  const wanted = header ? [header] : [];
  if (JSON.stringify(current) === JSON.stringify(wanted)) return;
  settings.trustedProxy.headers = wanted;
  settings.trustedProxy.useLeftmostIP = header.toLowerCase() === "x-forwarded-for";
  e.app.save(settings);
  console.log("trustedProxy.headers =", JSON.stringify(wanted));
});
