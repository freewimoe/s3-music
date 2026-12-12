/// <reference path="../pb_data/types.d.ts" />
// Admin-Oberfläche nur lokal.
//
// Kommt eine Anfrage über den Proxy (Cloudflare Tunnel, Caddy …), trägt sie
// den Header mit der Besucher-IP (S3_TRUSTED_PROXY_HEADER). Solche Anfragen
// bekommen für die Admin-Oberfläche und den Superuser-Login ein 404.
// Direkt auf dem Server (127.0.0.1) oder per SSH-Tunnel funktioniert alles.
//
// Die Sperre sitzt bewusst hier und nicht in der Tunnel-Konfiguration:
// So gilt sie unabhängig davon, wie der Tunnel eingerichtet ist.

routerUse((e) => {
  const header = ($os.getenv("S3_TRUSTED_PROXY_HEADER") || "CF-Connecting-IP").trim();
  const viaProxy = !!e.request.header.get(header) || !!e.request.header.get("CF-Connecting-IP")
    || !!e.request.header.get("X-Forwarded-For");
  if (viaProxy) {
    const path = e.request.url.path;
    if (path === "/_" || path.startsWith("/_/") || path.startsWith("/api/collections/_superusers/")) {
      return e.json(404, { status: 404, message: "Not found." });
    }
  }
  return e.next();
});
