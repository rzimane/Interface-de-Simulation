// Loads static/app.js in a sandbox with a fake browser (DOM, fetch, storage, timers),
// so its functions can be tested with Node's built-in test runner — no browser, no npm packages.
import fs from "node:fs";
import path from "node:path";
import vm from "node:vm";
import { fileURLToPath } from "node:url";

const APP_JS = path.join(path.dirname(fileURLToPath(import.meta.url)), "..", "..", "static", "app.js");
const SOURCE = fs.readFileSync(APP_JS, "utf8");

function fakeElement(id) {
  const attrs = {};
  const classes = new Set();
  return {
    id, innerHTML: "", value: "", href: "", download: "",
    classList: { add: c => classes.add(c), remove: c => classes.delete(c), contains: c => classes.has(c) },
    setAttribute: (k, v) => { attrs[k] = String(v); },
    getAttribute: k => (k in attrs ? attrs[k] : null),
    addEventListener() {}, click() {}, remove() {},
  };
}

function fakeStorage(initial = {}) {
  const data = new Map(Object.entries(initial));
  return {
    getItem: k => (data.has(k) ? data.get(k) : null),
    setItem: (k, v) => data.set(k, String(v)),
    removeItem: k => data.delete(k),
    dump: () => Object.fromEntries(data),
  };
}

/** Response-like object for the fake fetch. */
export function json(body, status = 200) {
  return { ok: status >= 200 && status < 300, status, json: async () => body, blob: async () => ({}) };
}

const DEFAULT_ROUTES = {
  "/api/simulations": () => json({ success: true, simulations: [] }),
  "/api/simulations/excel-files": () => json({ success: true, ids: [] }),
  "/api/today": () => json({ success: true, today: "2026-12-03" }),
  "/api/me": () => json({ success: true, user: "user@example.com" }),
};

/**
 * Starts the app in a fresh sandbox.
 *  routes:  { "/api/...": (url, options) => response | Promise<response> }  (overrides the defaults)
 *  session: initial sessionStorage content
 * Returns helpers: get(expr) evaluates `expr` inside the app (e.g. "S.view" or "validateDates()"),
 * set(stmt) runs a statement, settle() lets pending async work finish, plus the fake DOM and logs.
 */
export function loadApp({ routes = {}, session = {} } = {}) {
  const elements = {};
  const listeners = {};
  const calls = [];
  const allRoutes = { ...DEFAULT_ROUTES, ...routes };

  // Only the fixed elements of templates/index.html exist. Form inputs are not simulated: getElementById
  // returns null for them, so syncCreateForm() keeps the form state (S) the test has set.
  const PAGE_IDS = new Set(["app", "scount", "toast", "modal-root", "theme-toggle"]);
  const document = {
    getElementById: id => (PAGE_IDS.has(id) ? (elements[id] ||= fakeElement(id)) : null),
    querySelectorAll: () => [],
    createElement: tag => fakeElement(tag),
    addEventListener: (type, fn) => { (listeners[type] ||= []).push(fn); },
    documentElement: fakeElement("html"),
    body: { appendChild() {} },
  };

  const context = {
    document,
    console,
    URL: { createObjectURL: () => "blob:x", revokeObjectURL() {} },
    localStorage: fakeStorage(),
    sessionStorage: fakeStorage(session),
    // Timers fire on the next turn of the event loop: the 10 s polling of trackJob runs instantly.
    setTimeout: fn => { setImmediate(fn); return 0; },
    clearTimeout() {},
    scrollTo() {},
    matchMedia: () => ({ matches: false }),
    location: { href: "/" },          // the 401 handling sends the tab to /auth/login
    fetch: async (url, options = {}) => {
      calls.push({ url, method: options.method || "GET", body: options.body });
      const route = Object.keys(allRoutes)
        .filter(r => url === r || url.startsWith(r + "/") || url.startsWith(r + "?"))
        .sort((a, b) => b.length - a.length)[0];
      if (!route) throw new Error("No fake route for " + url);
      return allRoutes[route](url, options);
    },
  };
  context.window = context;
  vm.createContext(context);
  vm.runInContext(SOURCE, context, { filename: APP_JS });

  const app = {
    context, elements, calls,
    get: expr => vm.runInContext(expr, context),
    // Objects from the sandbox have their own prototypes: copy them as plain data before deepStrictEqual.
    val: expr => JSON.parse(JSON.stringify(vm.runInContext(expr, context)) ?? "null"),
    set: stmt => vm.runInContext(stmt, context),
    /** Waits until the app's pending promises and timers have run. */
    settle: async (rounds = 50) => { for (let i = 0; i < rounds; i++) await new Promise(r => setImmediate(r)); },
    /** Simulates a click on an element carrying data-act / data-* attributes. */
    click: attrs => {
      const target = { closest: () => ({ getAttribute: k => attrs[k.replace(/^data-/, "")] ?? null }) };
      for (const fn of listeners.click || []) fn({ target });
    },
    toast: () => elements.toast ? elements.toast.innerHTML : "",
    html: id => (elements[id] ? elements[id].innerHTML : ""),
  };
  return app;
}
