// Kleiner Client für die PocketBase-API – ohne Bibliothek, damit jede Zeile lesbar bleibt.
//
// Ablauf beim Login:
//   1. POST /api/collections/users/auth-with-password  {identity, password}
//   2. Antwort: {token, record}. Das Token ist ein JWT, signiert vom Server.
//   3. Wir speichern Token + Datensatz im localStorage und schicken das Token
//      bei jeder Anfrage im Header "Authorization" mit. Der Server prüft
//      daran, WER fragt – und wendet die API-Regeln für genau diese Person an.

const KEY = "s3music.auth";

export const auth = {
  get() {
    try { return JSON.parse(localStorage.getItem(KEY)) || null; } catch { return null; }
  },
  set(data) {
    try { localStorage.setItem(KEY, JSON.stringify(data)); } catch {}
  },
  clear() {
    try { localStorage.removeItem(KEY); } catch {}
  },
  // Ein JWT besteht aus header.payload.signature (Base64URL). Im Payload steht
  // "exp" = Ablaufzeit in Sekunden. Lesen dürfen wir es; fälschen nicht, denn
  // die Signatur prüft der Server.
  valid() {
    const a = this.get();
    if (!a?.token) return false;
    try {
      const payload = JSON.parse(atob(a.token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/")));
      return payload.exp * 1000 > Date.now() + 30_000;
    } catch { return false; }
  },
  user() { return this.get()?.record || null; },
};

export class ApiError extends Error {
  constructor(status, body) {
    super(body?.message || `HTTP ${status}`);
    this.status = status;
    this.body = body;
  }
}

export async function api(method, path, body) {
  const headers = { "Content-Type": "application/json" };
  const a = auth.get();
  if (a?.token) headers.Authorization = a.token;
  const res = await fetch(path, { method, headers, body: body ? JSON.stringify(body) : undefined });
  const data = res.status === 204 ? {} : await res.json().catch(() => ({}));
  if (res.status === 401) { auth.clear(); }
  if (!res.ok) throw new ApiError(res.status, data);
  return data;
}

export async function login(username, pin) {
  const data = await api("POST", "/api/collections/users/auth-with-password", {
    identity: username.trim().toLowerCase().split("@")[0],
    password: pin.trim(),
  });
  auth.set({ token: data.token, record: data.record });
  return data.record;
}

export function logout() {
  auth.clear();
  location.href = "/";
}

// Liste mit Filter. PocketBase wendet zusätzlich die Regeln an:
// Schüler bekommen nur, was sie sehen dürfen – egal welcher Filter.
export async function list(collection, { filter = "", sort = "", expand = "", perPage = 200 } = {}) {
  const q = new URLSearchParams({ perPage: String(perPage) });
  if (filter) q.set("filter", filter);
  if (sort) q.set("sort", sort);
  if (expand) q.set("expand", expand);
  return (await api("GET", `/api/collections/${collection}/records?${q}`)).items;
}

export async function saveResult({ module, item = "", score, max_score, data = null }) {
  const user = auth.user();
  return api("POST", "/api/collections/results/records", { user: user.id, module, item, score, max_score, data });
}

export function requireLogin() {
  if (!auth.valid()) {
    location.href = "/?next=" + encodeURIComponent(location.pathname + location.search);
    throw new Error("not logged in");
  }
  return auth.user();
}

// Sprache: Deutsch oder Englisch, gemerkt pro Browser
export const lang = {
  get() { try { return localStorage.getItem("s3music.lang") || "de"; } catch { return "de"; } },
  set(l) { try { localStorage.setItem("s3music.lang", l); } catch {} },
};

export function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
}
