// Local component fragment. The files share a render scope in views.py.
const labels = {
  guest_name: "Guest name",
  shared_ref: "Shared booking ID",
  local_ref: "Local reference",
  arrival: "Check-in",
  departure: "Checkout",
  nights: "Nights",
  rooms: "Rooms",
  room_type: "Room category",
  hotel: "Hotel name",
  total: "Inclusive stay total",
  extras: "Extras already included",
  room_number: "Room number",
  currency: "Currency",
  Ignore: "Ignore column",
};
function upload() {
  const resume = `<section class="card pad"><div class="kicker">Continue a review</div><h2>Open a checkpoint</h2><p>Choose a trusted JSON file saved from Export. It contains guest data and decisions. For an updated hotel return, open Revision review after restoring.</p><label>Checkpoint file<input type="file" id="checkpointFile" accept=".json"></label><div class="actions">${btn("resumeCheckpoint", "Resume checkpoint", "history", "primary")}${btn("upload", "Start from files", "file")}</div></section>`;
  if (s.journey === "resume") return resume;
  return `<section class="card pad"><div class="kicker">Step 1 of 3 · Import</div><h2>${s.journey === "multi" ? "Compare multiple properties" : "Compare your files"}</h2><p>Use authorized rooming lists only. Remove passport, payment and contact details first. Choose UTF-8 CSV or XLSX files up to 2 MB each and 300 stays per side.</p><div class="sources"><label>Agency rooming list<input type="file" id="agency" accept=".xlsx,.csv"></label><label>Hotel confirmations · 1 to 3 files<input type="file" id="hotels" accept=".xlsx,.csv" multiple></label></div><p>For multiple properties, include a hotel column in the agency file. Select the hotel files together.</p><div class="actions">${btn("read", "Map columns", "arrow", "primary reverse")}${d.pms.enabled ? btn("readHttp", "Use agency file + hotel connection", "building") : ""}${btn("template", "Blank CSV template", "download", "bare")}</div></section><section class="card pad"><h3>What happens next?</h3><p>Check the column mapping and date format, then preview any invalid rows. You decide which stays match. Nothing is sent to a hotel during file comparison.</p>${btn("resume", "Resume a saved review", "history", "bare")}</section>`;
}
function check(id, name, checked = false) {
  return `<label class="check"><input type="checkbox" id="${id}" ${checked ? "checked" : ""}>${esc(name)}</label>`;
}
function map() {
  const cfg = s.cfg,
    i = s.sheet,
    t = d.panel[i],
    f = cfg.sources[i];
  const uncertain = t.suggestions.some((v) => v[2]);
  const checked = s.valid && d.preview;
  return `<div class="between heading"><div><div class="kicker">${eventName} · ${d.panel.length} files</div><h1>Map columns</h1></div>${d.run ? btn("cancelMap", "Back to queue", "back") : btn("reset", "Start over", "reset")}</div>
<div class="tabs">${d.panel.map((p, j) => btn("sheet", j === 0 ? "Agency rooming list" : d.panel.length === 2 ? "Hotel confirmation" : p.file, "file", i === j ? "selected" : "", `data-index="${j}"`)).join("")}</div>
<section class="card pad"><div class="between"><div><h2>${esc(t.file)}</h2><small>${t.rows} reservations · ${t.headers.length} columns</small></div><div class="actions">
${t.sheets.length > 1 ? `<label>Worksheet<select id="worksheet">${options(t.sheets, f.sheet)}</select></label>` : ""}
<label>Numeric dates<select id="locale">${options(["ISO", "DMY", "MDY"], f.date, (k) => ({ ISO: "ISO or written dates", DMY: "Day / month / year", MDY: "Month / day / year" })[k])}</select></label>
${!f.keys.includes("hotel") ? `<label>Hotel name<input id="propertyName" maxlength="80" placeholder="Match the agency file" value="${esc(f.hotel)}"></label>` : ""}</div></div>
<p>Check each destination. Use one field per column and ignore unrelated data.</p>
<div class="mapline head"><span>Source column</span><span>First two values</span><span>Destination</span><span>Other suggestions</span></div>
${t.headers
  .map((h, j) => {
    const k = f.keys[j],
      dup = k !== "Ignore" && f.keys.filter((v) => v === k).length > 1;
    return `<div class="mapline"><strong>${j + 1}. ${esc(h) || "Unnamed"} ${dup ? tag("Duplicate", "bad") : t.suggestions[j][2] ? tag("Check", "gold") : ""}</strong><span>${t.examples[j].map(esc).join(" · ")}</span><select aria-label="Destination ${j + 1}" data-column="${j}">${options(["Ignore", ...d.fields], k, (z) => labels[z])}</select><small>${t.suggestions[
      j
    ][1]
      .filter((v) => v !== k)
      .map((v) => labels[v])
      .join(" / ")}</small></div>`;
  })
  .join("")}
${uncertain ? check("uncertain", "I checked the uncertain columns in this file", f.checked) : ""}</section>
<section class="card pad"><h3>Comparison rules</h3><label>Event name<input id="event" maxlength="100" value="${esc(cfg.event || "")}" placeholder="Rooming list"></label>
<div class="roles"><label>Missing currency<select id="currency">${options(["", "AED", "USD", "EUR", "GBP", "SAR", "PKR", "QAR"], cfg.policy?.currency || "", (x) => x || "Require explicit currency")}</select></label><label>Strong threshold / 100<select id="threshold">${options([92, 93, 94, 95, 96, 97, 98, 99, 100], cfg.policy?.threshold || 92)}</select></label><label>Link approval<select id="approval">${options(["batch", "individual"], cfg.policy?.approval || "batch", (x) => (x === "batch" ? "Allow reviewed batches" : "One at a time"))}</select></label></div>${check("shared", "Both sides use the same external booking IDs", cfg.shared)}${check("one_room", "Assume one room when the count is blank", cfg.one_room)}
<details><summary>Room codes and header aliases</summary><p>Use one entry per line. Only include property codes and column labels.</p><label>Room codes<textarea id="codes" maxlength="1500">${esc(s.codeText)}</textarea></label>
<label>Column aliases<textarea id="aliases" placeholder="Traveler = guest_name" maxlength="1200">${esc(s.aliases || "")}</textarea></label>${btn("aliases", "Refresh suggestions", "reset")}<small>Accepted field names · ${d.fields.join(", ")}</small></details>
${checked ? `<h3>${d.preview.counts.Pending} proposed links · ${d.preview.invalid.length} invalid rows</h3>${d.preview.invalid.length ? `<div class="errors">${d.preview.invalid.map((x) => `<p>${esc(x.id)} · ${esc(x.errors.join(", "))}</p>`).join("")}</div>${check("quarantine", "Keep invalid rows in the handover and compare valid rows")}` : ""}${audit.length ? check("discard", "Replace prior decisions and activity with a new run") : ""}` : ""}
</section><div class="between mapfoot"><div>${checked ? "Preview ready" : "Check each file, then preview the result."}</div><div class="actions"><input type="file" id="presetFile" accept=".json" hidden>${btn("loadPreset", "Load preset", "file")}${btn("preset", "Save preset", "download")}${btn("validate", "Preview comparison", "search", checked ? "" : "primary")}${checked ? btn("apply", "Compare reservations", "arrow", "reverse primary") : ""}</div></div>`;
}
function config() {
  const items = s.codeText
    .split("\n")
    .filter((line) => line.trim())
    .map((v) => v.split("=").map((x) => x.trim()));
  if (
    items.some((v) => v.length !== 2 || !v[0] || !v[1]) ||
    new Set(items.map((v) => v[0].toUpperCase())).size !== items.length
  )
    throw Error("Use a unique code on each line, such as DLX = Deluxe.");
  s.cfg.codes = Object.fromEntries(items);
  return s.cfg;
}
function alt() {
  const list = s.candidates || [],
    x = active();
  const candidates = list.filter((c) =>
    [c.row.name, c.row.ref, c.row.id]
      .join(" ")
      .toLowerCase()
      .includes((s.altSearch || "").toLowerCase()),
  );
  const pick = candidates.find((c) => c.row.id === s.alt) || candidates[0];
  return `<h2>Choose a hotel record</h2><p>${esc(x.a.name)} · All candidates at this property, including weak matches.</p><label>Search all hotel rows<input id="altSearch" type="search" value="${esc(s.altSearch)}"></label>${
    pick
      ? `<label>Hotel candidate<select id="candidate">${options(
          candidates.map((c) => c.row.id),
          pick.row.id,
          (id) => {
            const c = candidates.find((z) => z.row.id === id);
            return (
              c.row.name +
              " · " +
              Math.round(c.ev.score * 100) +
              "/100 · " +
              c.row.ref +
              " · " +
              id
            );
          },
        )}</select></label>${compare(x.a, pick.row)}<p>${esc([pick.ev.reference, ...pick.ev.flags].join(" · "))}</p>
${pick.locked || pick.rejected ? tip("Unavailable", "Undo the existing confirmation or rejection to reconsider this pair.") : `<label>Why is this the correct reservation?<textarea id="reason" maxlength="512">${esc(s.notes[x.id] || "")}</textarea></label><div class="actions">${btn("manual", "Confirm selected candidate", "check", "primary")}${btn("rejectAlt", "Reject selected candidate", "close")}</div>`}`
      : "<p>No candidates match this search.</p>"
  }`;
}
function modal() {
  const steps = [
    [
      "file",
      "Prepare the lists",
      "Start with one row per stay. Choose one agency rooming list and one to three hotel returns.",
      "Use a guest name, check-in date and either a checkout date or nights. For several properties, include the hotel name. Remove personal details you don’t need.",
    ],
    [
      "map",
      "Check every column",
      "Review each file’s suggested columns and select its date format before comparing.",
      "Use shared booking IDs only when both sides mean the same thing. The hotel’s own reservation number belongs in Local reference.",
    ],
    [
      "search",
      "Inspect the suggestion",
      "Open Why this match? to see the evidence and other candidates.",
      "Names carry 70% of the starting score, arrival 15%, stay length 10% and known category 5%. A verified unique ID adds weight. The score ranks candidates.",
    ],
    [
      "queue",
      "Decide what matches",
      "Confirm a pair only after checking the evidence. Use Choose another for a different stay or leave it unresolved.",
      "If two people share a name, verify the reference and dates. Cross-language spellings always need review. A confirmed link can still have a booking error.",
    ],
    [
      "building",
      "Request a correction",
      "Confirm the stay, add a reason and choose Request hotel correction. Review the property-specific file in Export.",
      "A request stays open until verified. If your hotel uses the HTTP connector, check each outbound change and authorize it separately.",
    ],
    [
      "history",
      "Follow up on revisions",
      "Save progress before opening Revision review. Map the full revised hotel list and compare it with the current review.",
      "Only unchanged, clean confirmations with verified IDs can carry over. Check every change individually after switching versions.",
    ],
    [
      "overview",
      "Check readiness",
      "Supervisors can open Overview to find critical arrivals. Finance can compare hotel totals against the agency by currency.",
      "Open issues keep the workbook in draft. Check the executive summary and download a local checkpoint before closing the session.",
    ],
  ];
  const index = s.step || 0,
    [ic, title, lead, body] = steps[index];
  const help = `<div class="guide"><span class="circle">${icon(ic, 24)}</span><small>Guide · ${index + 1} of ${steps.length}</small><h2>${esc(title)}</h2><p><b>${esc(lead)}</b></p><p>${esc(body)}</p><progress aria-label="Guide progress" max="${steps.length}" value="${index + 1}"></progress><div class="between">${btn("guideBack", "Previous", "prev", "bare", index ? "" : "disabled")}${btn(index === steps.length - 1 ? "dismiss" : "guideNext", index === steps.length - 1 ? "Done" : "Next", "next", "primary reverse")}</div></div>`;
  const reset = `<h2>Reset this event?</h2><p>${d.account ? "This closes the current review. Saved events and decisions stay in the local database." : "This clears the current review and activity."}</p><div class="actions">${btn("confirmReset", "Reset event", "reset", "primary")}${btn("dismiss", "Keep working")}</div>`;
  const strong = `<h2>Confirm ${d.strongCount || 0} strong suggestions?</h2><p>Only unflagged proposals with score ≥ ${d.rules?.threshold}/100 and clear margins on both sides will be confirmed. Ambiguous, duplicate, and flagged pairs remain pending. Booking discrepancies (dates, rooms, or totals) stay open for separate review. Each pair receives its own audit entry and the whole batch can be reversed with one Undo.</p><div class="batchlist">${rows
    .filter((x) => x.bucket === "Pending" && x.ev?.strong && !x.deferred)
    .map(
      (x) =>
        `<div class="line"><b>${esc(x.a.guest)} ↔ ${esc(x.h.guest)}</b><small>${esc(x.a.hotel)} · ${esc(x.a.id)} · ${esc(x.h.id)} · ${Math.round(x.ev.score * 100)}/100 · ${esc(x.issues.join(" · ") || "No differences")}</small></div>`,
    )
    .join(
      "",
    )}</div><label class="notelabel">Optional note<textarea id="strongReason" maxlength="512" placeholder="Confirmed unflagged strong suggestions"></textarea></label><div class="actions">${btn("doConfirmStrong", "Confirm all strong", "check", "primary")}${btn("dismiss", "Cancel")}</div>`;
  return `<dialog aria-label="${esc(s.modal)}"><div class="between"><div class="kicker">${esc(d.brand)}</div>${btn("dismiss", "Close", "close", "bare")}</div>${s.modal === "help" ? help : s.modal === "reset" ? reset : s.modal === "confirmStrong" ? strong : s.modal === "alt" ? alt() : ""}<div id="dialogNotice" role="alert">${esc(s.error)}</div></dialog>`;
}
