// Local component fragment. The files share a render scope in views.py.
const root = parentElement.querySelector("#desk"),
  $ = (s) => root.querySelector(s);
const esc = (v) =>
  String(v ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
const selectable = !d.account || d.access === "Administrator";
const roles = selectable ? ["Coordinator", "Supervisor", "Finance"] : [d.access];
const rows = d.rows || [],
  audit = d.audit || [],
  counts = d.counts || {};
const s =
  root.state?.epoch === d.epoch
    ? root.state
    : {
        epoch: d.epoch,
        role: d.role,
        page: d.screen,
        filter: "All",
        search: "",
        property: "",
        notes: {},
        user: "",
        sheet: 0,
      };
root.state = s;

const properties = [...new Set(rows.map((x) => (x.a || x.h).hotel))].sort();
const hotelTitle = (h) => h || "Hotel return";
const eventName = esc(d.cfg?.event || "Rooming list");
const monetary = (x) =>
  x.money.issues.length > 0 || x.issues.some((i) => i.includes("charges"));
const isDate = (x) => x.issues.some((i) => /Arrival|checkout|Duration/.test(i));
const isRoom = (x) => x.issues.some((i) => /room|allocation/i.test(i));
const filters = {
  All: () => true,
  "Strong suggestions": (x) => x.bucket === "Pending" && Boolean(x.ev?.strong),
  "Open issues": (x) => x.open,
  "Higher totals": (x) => x.money.delta > 0,
  "Lower totals": (x) => x.money.delta < 0,
  "Extra charges": (x) => x.money.extra_delta > 0,
  "Needs review": (x) => x.open || x.bucket === "Pending",
  "Date differences": isDate,
  "Room differences": isRoom,
  Charges: monetary,
  Ambiguous: (x) =>
    x.issues.some((i) => /duplicate|Competing|alternative/.test(i)),
  "Agency only": (x) => x.bucket === "Agency Only",
  "Hotel only": (x) => x.bucket === "Hotel Only",
  "Invalid rows": (x) => x.bucket === "Invalid",
  Confirmed: (x) => x.bucket === "Confirmed",
  Corrections: (x) => x.status === "Correction requested",
  Deferred: (x) => x.deferred,
};
const iconPaths = {
  lab: "M3 20h18M6 16v-5m6 5V4m6 12V8",
  check: "M4 12l5 5L20 6",
  arrow: "M4 12h16m-6-6 6 6-6 6",
  back: "M20 12H4m6 6-6-6 6-6",
  next: "M9 5l7 7-7 7",
  prev: "M15 5l-7 7 7 7",
  user: "M16 21v-2a5 5 0 0 0-5-5H7a5 5 0 0 0-5 5v2M13 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0M16 5a3 3 0 0 1 0 6m2 4q4 1 4 6",
  building: "M3 21h18M6 21V4h12v17M9 8h1m4 0h1M9 12h1m4 0h1M10 21v-5h4v5",
  money: "M4 3h16v18l-4-2-4 2-4-2-4 2ZM8 7h8M8 11h3m4 0h1M8 15h8",
  help: "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M9 9a3 3 0 1 1 4 2.8Q12 12 12 14m0 3h.01",
  reset: "M3 4v6h6M3 10a9 9 0 1 1 2 8",
  undo: "M4 10h10q7 0 7 8M9 5l-5 5 5 5",
  map: "M4 6h10m5 0h1M4 12h1m5 0h10M4 18h9m5 0h2M15 4v4M8 10v4m7 2v4",
  download: "M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5",
  book: "M5 4h15v16H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2M8 4v16m4-11h4m-4 4h4",
  overview: "M3 3h7v8H3zM3 15h7v6H3zM14 3h7v5h-7zM14 12h7v9h-7z",
  queue: "M3 6l2 2 3-4m3 2h10M3 13l2 2 3-4m3 2h10M4 20h3m4 0h10",
  history: "M3 4v6h6M3 10a9 9 0 1 1 2 8m7-11v5l4 2",
  warn: "M12 3 1 21h22ZM12 9v5m0 3h.01",
  search: "M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0m-2 5 6 6",
  close: "m6 6 12 12M18 6 6 18",
  file: "M5 2h9l5 5v15H5zM14 2v6h5m-10 4h6m-6 4h6",
  pin: "M20 10Q20 15 12 22 4 15 4 10a8 8 0 1 1 16 0m-5 0a3 3 0 1 1-6 0 3 3 0 1 1 6 0",
  secure: "M12 2l8 3v6q0 7-8 11-8-4-8-11V5zM8 12l3 3 5-6",
  calendar: "M3 5h18v16H3zM7 3v4m10-4v4M3 10h18m-14 5h2m4 0h3",
};
const icon = (name, n = 17) =>
  name
    ? `<svg aria-hidden="true" width="${n}" height="${n}" viewBox="0 0 24 24" stroke="currentColor" fill="none" stroke-linejoin="round" stroke-linecap="round" stroke-width="1.7"><path d="${iconPaths[name]}"/></svg>`
    : "";
const btn = (action, name, ic = "", cls = "", attrs = "") =>
  `<button type="button" data-do="${action}" class="${cls}" ${attrs}>${icon(ic)}${esc(name)}</button>`;
const options = (values, value, fmt = (x) => x) =>
  values
    .map(
      (v) =>
        `<option value="${esc(v)}" ${v === value ? "selected" : ""}>${esc(fmt(v))}</option>`,
    )
    .join("");
const money = (v, ccy = "AED") =>
  v == null
    ? "—"
    : (v < 0 ? "−" : "") +
      esc(ccy) +
      " " +
      (Math.abs(v) / 100).toLocaleString("en-US", { minimumFractionDigits: 2 });
const date = (v) =>
  v
    ? new Date(v + "T00:00:00Z").toLocaleDateString("en-GB", {
        timeZone: "UTC",
        day: "numeric",
        month: "short",
        year: "numeric",
      })
    : "—";
const tag = (t, c = "") => `<span class="tag ${c}">${esc(t)}</span>`;
const active = () => rows.find((x) => x.id === s.id);
const after = (what) => {
  s.page = what;
  s.modal = "";
  s.error = "";
  s.msg = "";
  s.mobile = false;
};
function send(action, values = {}) {
  if (s.loading) return;
  s.loading = true;
  s.error = "";
  s.msg = "";
  root.setAttribute("aria-busy", "true");
  const status = $("#status");
  const busy =
    {
      labRun: "Comparing names locally…",
      hubConnect: "Checking the test property…",
      hubFetch: "Reading reservations and checking categories…",
      hubRefresh: "Checking for changes to this arrival window…",
      hubBegin: "Preparing the two lists…",
    }[action] || "Updating…";
  if (status) {
    status.innerHTML = `<span class="busy">${busy}</span>`;
    if (["hubFetch", "hubConnect", "hubRefresh"].includes(action)) {
      const item = status.firstElementChild;
      setTimeout(() => {
        if (item.isConnected)
          item.textContent =
            "Still waiting for the provider. Shared demos may pause for rate limits.";
      }, 10000);
    }
  }
  setTriggerValue("event", {
    action,
    role: s.role,
    run: d.run,
    revision: audit.length,
    ...values,
  });
}
function download(name, body) {
  const url = URL.createObjectURL(
    new Blob([body], { type: "application/octet-stream" }),
  );
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 10000);
}
function resetFilters(filter = "All") {
  s.filter = filter;
  s.search = "";
  s.property = "";
  s.currency = "";
  s.id = null;
  s.scroll = 0;
  s.mobile = false;
  s.more = false;
}
function changeRole(role) {
  s.role = role;
  s.user = "";
  s.notes = {};
  resetFilters();
  if (d.run) after(role === "Coordinator" ? "queue" : "summary");
}
function titleBar() {
  const brand = `<div class="brand"><svg width="38" height="42" viewBox="0 0 38 42" aria-hidden="true"><path fill="#102F27" d="M1 41V19a18 18 0 0 1 36 0v22Z"/><path stroke="#CFAB70" fill="none" d="M5 37V19a14 14 0 0 1 28 0v18ZM19 7V3"/><path stroke="#F2EBDD" stroke-width="2" fill="none" d="m10 23 5 5 12-13m-9 10 3 3 8-9"/><path fill="#CFAB70" d="m19 8 2 3-2 3-2-3Z"/></svg>${esc(d.brand)}</div>`;
  return `<header>${brand}<div class="right">${d.run ? `<label class="role">${icon("user")}<select aria-label="Workspace role" id="role">${options(roles, s.role)}</select></label>` : tag(d.public ? "Replay only" : "Local mode")}${!d.run && s.page === "start" ? btn("integrations", "Integrations", "building", "bare") + btn("lab", "Model lab", "lab", "bare") : ""}${btn("help", "How it works", "help", "bare")}${d.run || s.page !== "start" ? btn("reset", "Reset", "reset", "bare") : ""}</div></header>`;
}
function start() {
  const info = [
    "Review stays, resolve conflicts and request changes.",
    "See which arrivals are at risk across properties.",
    "Check agreed totals, differences and extras.",
  ];
  if (d.public)
    return `<section class="hero">${illustration()}<div class="intro"><div class="kicker">Offline replay · Synthetic stays</div><h1>Rooming list<br><em>review.</em></h1><p>File uploads and live hotel connections are disabled. Try a complete practice review with fictional stays.</p><div class="actions">${btn("integrations", "Explore replay", "arrow", "light reverse")}</div></div></section>`;
  return `<section class="hero">${illustration()}<div class="intro"><div class="kicker">Group booking reconciliation</div><h1>Check every stay<br><em>before check-in.</em></h1><p>Compare the rooming list with hotel confirmations. Find missing guests, changed dates and unexpected charges.</p><div class="actions">${btn("upload", "Compare files", "arrow", "light reverse")}${btn("resume", "Resume review", "history", "glass")}</div></div></section>
<div class="between blocktitle"><h2>Choose your workspace</h2><small>${selectable ? "Switch views anytime" : "Assigned workspace"}</small></div><div class="roles">${roles.map((role, i) => `<button class="rolecard ${s.role === role ? "chosen" : ""}" data-do="selectRole" data-role="${role}" aria-pressed="${s.role === role}"><span class="circle">${icon(["queue", "overview", "money"][i], 22)}</span><span><strong>${role}</strong><small>${info[["Coordinator", "Supervisor", "Finance"].indexOf(role)]}</small></span><span class="radio">${s.role === role ? icon("check", 13) : ""}</span></button>`).join("")}</div>
<div class="between blocktitle"><h2>Where are you starting?</h2><small>CSV &amp; Excel</small></div>
<div class="card events">${["One hotel", "Multiple properties", "A revised confirmation"].map((n, i) => `<button data-do="${["upload", "multi", "resume"][i]}" class="event"><span class="stamp">${icon(["book", "building", "history"][i], 23)}</span><span class="grow"><strong>${n}</strong><small>${["Check a rooming list against one hotel return.", "Compare up to three hotel files in a single review.", "Open a saved review to compare the latest return."][i]}</small></span>${icon("next")}</button>`).join("")}</div>`;
}
function nav() {
  return `<div class="between heading"><div><div class="kicker">${d.hub.scope ? esc(sourceName(d.hub.scope.provider)) + " · Synthetic practice" : "Local review"} · ${esc(s.role)}</div><h1>${eventName}</h1><small>${properties.length} hotel${properties.length === 1 ? "" : "s"} &nbsp; · &nbsp; ${counts.Agency} agency rows &nbsp; · &nbsp; ${counts.Hotel} hotel rows</small></div><div class="actions">${d.canMap !== false ? btn("map", "Edit mapping", "map") : ""}${btn("export", "Export workbook", "download", "primary")}</div></div>
<div class="tabs">${[
    ["queue", "Review queue"],
    ["summary", s.role === "Finance" ? "Charge summary" : "Overview"],
    ["revision", "Revision review"],
    ["pms", "Integrations"],
    ["lab", "Model lab"],
    ["history", "Activity · " + audit.length],
  ]
    .map(([k, n]) =>
      btn(
        k,
        n,
        k === "summary"
          ? "overview"
          : k === "revision"
            ? "file"
            : k === "pms"
              ? "building"
              : k,
        s.page === k ? "selected" : "",
      ),
    )
    .join(
      "",
    )}${btn("undo", "Undo", "undo", "bare push", d.undo ? "" : "disabled")}</div>`;
}
function footer() {
  return `<footer>${icon("secure", 15)}<span>${d.public ? "Offline replay" : "Protect all downloaded files"} &nbsp; · &nbsp; ${d.saved ? "Saved version " + d.saved + " · Reopen under Saved events" : "Practice and previews may be temporary."}</span></footer>`;
}
function tip(heading, body, kind = "") {
  return `<div class="tip ${kind}">${icon(kind === "green" ? "check" : "warn")}<div><b>${esc(heading)}</b>${body ? `<small>${esc(body)}</small>` : ""}</div></div>`;
}
