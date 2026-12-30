// Local UI. Provider URLs and secrets never enter the browser.
const sourceName = (code) =>
  ({
    "mews-gross": "Mews · Gross",
    "mews-net": "Mews · Net",
    apaleo: "Apaleo",
    replay: "OPERA · Offline replay",
  })[code] || "File review";
function syncHistory() {
  const entries = d.hub.history;
  return `<section class="card pad"><div class="between"><h3>Sync history</h3><small>This session · UTC</small></div>${entries.length ? entries.map((entry) => `<div class="syncline"><span class="circle">${icon(entry.outcome === "Failed" ? "warn" : "history")}</span><span class="grow"><b>${esc(sourceName(entry.provider))} · ${esc(entry.action)}</b><small>${esc(entry.utc.slice(0, 19).replace("T", " "))} · ${entry.ms} ms · ${entry.calls} calls · ${entry.retries} retries</small>${entry.property ? `<small>${esc(entry.property)} · ${esc(entry.start)} to ${esc(entry.end)} · ${entry.eligible} eligible</small>` : ""}</span><span>${entry.count == null ? "" : entry.count + " records"}</span>${tag(entry.outcome, entry.outcome === "Failed" ? "bad" : "")}</div>`).join("") : "<p>Connection checks, retrievals and refreshes appear here. Reset clears this history.</p>"}</section>`;
}
function hubPreview(v, review = false) {
  const exclusions = Object.entries(v.exclusions);
  const list = s.eligibleOnly ? v.rows.filter((r) => !r.issue) : v.rows;
  return `<section class="card pad"><div class="between"><div><div class="kicker">Normalized preview · ${esc(sourceName(v.provider))}</div><h2>${v.eligible} eligible stays</h2><small>${esc(v.property.name)} · ${esc(v.start)} to ${esc(v.end)} · ${v.total} retrieved</small></div>${btn("eligible", s.eligibleOnly ? "Show all" : "Eligible only", "queue", "", v.total ? "" : "disabled")}</div>
 ${exclusions.length ? `<p>Excluded from matching</p><div class="actions">${exclusions.map(([k, n]) => tag(k + " · " + n, "gold")).join("")}</div>` : ""}
 ${list.length ? `<div class="overflow hubtable"><table><thead><tr><th>Guest or account</th><th>Stay</th><th>Category</th><th>Booking</th><th>Status</th></tr></thead><tbody>${list.map((r) => `<tr><td>${esc(r.guest_name || "—")}</td><td>${esc(r.arrival)}<small>to ${esc(r.departure)}</small></td><td>${esc(r.room_type || "Unmapped")}</td><td><code>${esc(r.number || r.local_ref)}</code></td><td>${tag(r.issue || r.status, r.issue ? "gold" : "")}</td></tr>`).join("")}</tbody></table></div>` : "<p>No arrivals in this window. Try another date.</p>"}
 ${
   !review && v.eligible
     ? `<div class="hubcall"><h3>Start reconciliation</h3><p>Practice creates a synthetic agency list from these eligible stays and adds one night to the first stay. The change stays local.</p><div class="actions">${btn("hubPractice", "Start practice review", "arrow", "primary reverse")}${!d.public ? btn("practiceBook", "Download practice Excel", "download") : ""}</div>
 ${d.public ? "" : `<details><summary>Compare a test agency spreadsheet</summary><p>Use the matching property name or leave the hotel column out. Never use real guest information in this exercise.</p><label>Agency CSV or Excel<input type="file" id="hubFile" accept=".csv,.xlsx"></label>${check("testOnly", "This file contains only synthetic test data.")}${btn("hubCustom", "Map test spreadsheet", "map", "primary")}</details>`}</div>`
     : ""
 }</section>`;
}
function refreshPanel() {
  const q = d.hub.scope;
  return `<section class="card pad"><div class="between"><div><div class="kicker">${esc(sourceName(q.provider))} · Read only</div><h2>${esc(q.property.name)}</h2><p>${esc(q.start)} through ${esc(q.end)} · ${esc(q.property.timezone)}</p></div>${btn("hubRefresh", "Refresh and compare", "reset", "primary")}</div><small>${q.provider === "replay" ? "Load the revised local fixture. One stay is corrected and another room changes." : "Retrieve the same property and arrival window. Changes stay in preview until you choose to open a new review."}</small></section>`;
}
function hubView() {
  const h = d.hub;
  if (d.run)
    return h.scope
      ? `${refreshPanel()}${syncHistory()}${h.preview ? hubPreview(h.preview, true) : ""}${health()}`
      : `<section class="card pad"><h2>Integrations</h2><p>File review is active. Save your progress and reset before switching to a practice provider.</p></section>` +
          pmsView();
  const code = d.public ? "replay" : s.provider || "mews-gross";
  const mews = code.startsWith("mews-");
  const online = code !== "replay";
  const connected = h.code === code;
  const preview =
    connected &&
    h.preview &&
    (!s.hubProperty || s.hubProperty === h.preview.property.id) &&
    (!s.hubStart || s.hubStart === h.preview.start) &&
    (!s.hubEnd || s.hubEnd === h.preview.end)
      ? h.preview
      : null;
  const last = h.history.find((item) => item.provider === code);
  const src = [
    ["mews-gross", "Mews", "Official demo", "building"],
    ["apaleo", "Apaleo", "Developer sandbox", "secure"],
    ["replay", "OPERA", "Local contract simulator", "history"],
    ["xlsx", "Excel", "File import · XLSX", "file"],
    ["csv", "CSV", "File import · UTF-8", "file"],
  ];
  const list = src
    .map(([k, title, subtitle, ic]) => {
      const selected = k === code || (mews && k === "mews-gross");
      return `<button class="hubsource ${selected ? "chosen" : ""}" data-do="source" data-code="${k}" aria-pressed="${selected}" ${d.public && k !== "replay" ? "disabled" : ""}><span class="circle">${icon(ic, 20)}</span><span class="grow"><b>${title}</b><small>${subtitle}</small></span>${icon("next")}</button>`;
    })
    .join("");
  const active = h.props.find((p) => p.id === s.hubProperty) || h.props[0];
  const configured = code !== "apaleo" || h.apaleo;
  const pTitle = mews
    ? "Mews Connector API"
    : code === "apaleo"
      ? "Apaleo Developer API"
      : "OPERA contract replay";
  const message = mews
    ? "Use Mews’ shared test environment to retrieve reservations. Credentials are read on the server. No agency data is sent to Mews."
    : code === "apaleo"
      ? "Use a dedicated Apaleo test account and approved property IDs. This connection can only read stays."
      : "Step through a local training scenario with a revised hotel return. It uses fictional records without contacting Oracle.";
  return `<div class="between heading"><div><div class="kicker">Data sources</div><h1>Integrations</h1><small>Choose a source to begin a review.</small></div>${btn("hubBack", "Back to start", "prev")}</div>
 <div class="hubgrid"><section class="card hubsources">${list}</section>
 <section class="card pad"><div class="between"><div class="kicker">${online ? "Read-only sandbox" : "Offline · Synthetic data"}</div>${tag(last?.outcome === "Failed" ? "Last attempt failed" : connected ? "Connected" : configured ? "Ready to test" : "Setup required", last?.outcome === "Failed" ? "bad" : connected ? "" : "gold")}</div><h2>${pTitle}</h2><p>${message}</p>
 ${mews ? `<label>Official test environment<select id="mewsPricing">${options(["mews-gross", "mews-net"], code, (v) => (v === "mews-gross" ? "Gross pricing" : "Net pricing"))}</select></label>` : ""}
 ${!configured ? `<details open><summary>Configure on the server</summary><p>Set APALEO_SANDBOX to true. Set APALEO_CLIENT_ID, APALEO_CLIENT_SECRET and APALEO_PROPERTY_IDS in your private environment, then restart. See docs/integrations.md.</p></details>` : `<div class="actions">${btn("hubConnect", online ? "Test connection" : "Open replay", online ? "secure" : "history", connected ? "" : "primary")}</div>`}
 ${
   connected
     ? `<div class="hubselect"><label>Authorized test property<select id="hubProperty">${options(
         h.props.map((x) => x.id),
         active.id,
         (k) => h.props.find((p) => p.id === k).name,
       )}</select></label><small>${esc(active.tz)} · Arrival dates are inclusive · Up to 7 days</small>
 <div class="hubdates"><label>From<input type="date" id="hubStart" value="${esc(s.hubStart || active.day)}"></label><label>Through<input type="date" id="hubEnd" value="${esc(s.hubEnd || active.day)}"></label></div>
 <div class="actions">${btn("hubFetch", "Retrieve reservations", "download", "primary")}</div></div>`
     : ""
 }
 <small>${d.public ? "Public replay only. Uploads and network calls are disabled." : "Use test data only. No reservation changes are sent to these providers."}</small></section></div>
 ${preview ? `<div id="currentPreview">${last?.outcome === "Failed" ? "<p role='status'>The last request failed. This preview shows the previous successful retrieval. Verify the dates before continuing.</p>" : ""}${hubPreview(preview)}</div>` : ""}${syncHistory()}`;
}
async function hubAction(k, b) {
  if (k === "integrations") {
    after("hub");
  } else if (k === "hubBack") {
    after("start");
  } else if (k === "source") {
    const code = b.dataset.code;
    if (["xlsx", "csv"].includes(code)) {
      s.journey = "upload";
      after("upload");
    } else {
      s.provider = code;
      s.hubStart = s.hubEnd = s.hubProperty = null;
      s.eligibleOnly = false;
    }
  } else if (k === "eligible") {
    s.eligibleOnly = !s.eligibleOnly;
  } else if (k === "hubFetch") {
    const start = $("#hubStart").value,
      end = $("#hubEnd").value;
    if (!start || !end || start > end)
      throw Error("Choose a valid arrival window.");
    s.hubStart = start;
    s.hubEnd = end;
    s.hubProperty = $("#hubProperty").value;
    send(k, { code: d.hub.code, property: s.hubProperty, start, end });
    return;
  } else if (k === "hubConnect") {
    send(k, { code: d.public ? "replay" : s.provider || "mews-gross" });
    return;
  } else if (k === "hubRefresh" || k === "practiceBook") {
    send(k);
    return;
  } else if (k === "hubPractice") {
    send("hubBegin", { practice: true });
    return;
  } else if (k === "hubCustom") {
    const f = $("#hubFile").files?.[0];
    if (!f || f.size > 2000000 || !$("#testOnly").checked)
      throw Error(
        "Choose a synthetic file up to 2 MB and confirm the data type.",
      );
    const body = await new Promise((ok, no) => {
      const r = new FileReader();
      r.onload = () => ok(r.result.split(",")[1]);
      r.onerror = () => no(Error("Unable to read spreadsheet."));
      r.readAsDataURL(f);
    });
    send("hubBegin", {
      practice: false,
      testOnly: true,
      file: { name: f.name, body },
    });
    return;
  }
  draw();
}
