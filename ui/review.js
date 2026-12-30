// Local component fragment. The files share a render scope in views.py.
function filteredBase() {
  const q = s.search.toLowerCase().trim();
  return rows.filter(
    (x) =>
      (!s.currency || x.money.currency === s.currency) &&
      (!s.property || (x.a || x.h).hotel === s.property) &&
      (!q ||
        [x.a, x.h]
          .filter(Boolean)
          .some((r) =>
            [r.name, r.ref, r.local, r.unit, r.id]
              .join(" ")
              .toLowerCase()
              .includes(q),
          )),
  );
}
function filtered() {
  return filteredBase().filter(filters[s.filter]);
}
function metrics() {
  const data = [
    [
      "queue",
      "Needs review",
      rows.filter(filters["Needs review"]).length,
      "Needs review",
    ],
    ["check", "Confirmed", counts.Confirmed, "Confirmed"],
    ["warn", "Open issues", counts["Open issues"], "Open issues"],
    ["money", "Charge differences", rows.filter(monetary).length, "Charges"],
  ];
  return `<div class="metrics card">${data.map(([ic, n, val, key]) => `<button data-do="filter" data-value="${key}" class="metric"><span class="circle">${icon(ic, 19)}</span><span><strong>${val}</strong><small>${n}</small></span>${icon("next", 14)}</button>`).join("")}</div>`;
}
function tools() {
  const base = filteredBase();
  return (
    (s.currency ? tag(s.currency + " only") : "") +
    `<div class="tools"><label class="field">${icon("search")}<input type="search" id="search" placeholder="Guest, ID or room" aria-label="Search" value="${esc(s.search)}"></label>
<select aria-label="Filter queue" id="filter">${options(Object.keys(filters), s.filter, (k) => k + " · " + base.filter(filters[k]).length)}</select>
${properties.length > 1 ? `<select aria-label="Filter by hotel" id="hotel">${options(["", ...properties], s.property, (h) => h || "All hotels")}</select>` : ""}
${s.search || s.property || s.currency || s.filter !== "All" ? btn("clear", "Clear filters", "close", "bare") : ""}</div>`
  );
}
function rowIssue(x) {
  if (x.status !== "Open") return x.status;
  if (x.deferred) return "Left unresolved";
  if (x.bucket === "Invalid") return "Check source data";
  if (x.issues[0]?.includes("checkout"))
    return x.issues[0]
      .split(" (")[0]
      .replace("Hotel checkout is ", "Checkout ");
  if (
    ["Charges", "Higher totals", "Lower totals", "Extra charges"].includes(
      s.filter,
    ) &&
    x.money.issues.length
  )
    return x.money.issues[0];
  return (
    x.issues[0] || (x.bucket === "Confirmed" ? "Confirmed" : "Details agree")
  );
}
function rowChoice(x) {
  const r = x.a || x.h,
    name = r.name,
    initials = name
      .trim()
      .split(/\s+/)
      .slice(0, 2)
      .map((word) => word[0] || "")
      .join("")
      .toUpperCase();
  return `<button class="entry ${x.id === s.id ? "current" : ""}" aria-pressed="${x.id === s.id}" aria-label="${esc(name)}" data-do="pick" data-key="${esc(x.id)}"><span class="avatar">${esc(initials)}</span><span class="who"><strong>${esc(name)}</strong><small>${esc(x.h && x.a ? x.h.name : x.bucket === "Hotel Only" ? "Hotel return" : x.bucket === "Invalid" ? "Invalid row" : "No linked stay")}</small></span><span class="score">${x.ev ? Math.round(100 * x.ev.score) + "/100" : "—"}</span><span class="finding"><b>${esc(rowIssue(x))}</b><small>${esc(hotelTitle(r.hotel))} · ${x.a ? "A" : "H"}${esc(r.id.split(":").pop())}</small></span>${icon("next", 14)}</button>`;
}
function compare(a, h) {
  const pairs = [
    ["Guest", a?.name, h?.name],
    ["Shared ID", a?.ref, h?.ref],
    ["Local ID", a?.local, h?.local],
    ["Arrival", date(a?.arrival), date(h?.arrival)],
    ["Checkout", date(a?.departure), date(h?.departure)],
    ["Nights", a?.nights ?? a?.raw.nights, h?.nights ?? h?.raw.nights],
    ["Category", a?.rawRoom, h?.rawRoom],
    ["Rooms", a?.rooms, h?.rooms],
    ["Room no.", a?.unit, h?.unit],
    ["Stay total", a?.total, h?.total],
    ["Incl. extras", a?.extras, h?.extras],
  ];
  return `<table class="compare"><thead><tr><th>Field</th><th>Agency</th><th>Hotel</th></tr></thead><tbody>${pairs
    .map(([k, l, r], i) => {
      if (
        [1, 2, 8, 9, 10].includes(i) &&
        [l, r].every((v) => v == null || v === "")
      )
        return "";
      const diff =
        a &&
        h &&
        (i === 6 && a.room && h.room
          ? a.room !== h.room
          : l !== r || (i >= 9 && a.currency !== h.currency));
      const fmt = (v, row) =>
        i >= 9
          ? money(v, row?.currency || "?")
          : esc(v == null || v === "" ? "—" : v);
      return `<tr class="${diff ? "changed" : ""}"><td>${k}</td><td>${fmt(l, a)}</td><td>${fmt(r, h)}</td></tr>`;
    })
    .join("")}</tbody></table>`;
}
function reasoning(x) {
  const e = x.ev;
  return `<details ${s.more ? "open" : ""} id="why"><summary>${e ? "Why this match?" : "Candidate evidence"} <b>${e ? Math.round(e.score * 100) + "/100" : x.top.length + " closest"}</b></summary>
${
  e
    ? `<p>${esc(x.why)}</p><p> ${e.strong ? "Strong suggestion" : "Check evidence"}. The score ranks choices. A person confirms each link.</p>
<small>${esc(x.a.norm)} ↔ ${esc(x.h.norm)} · ${x.edits} character edits</small>
${[
  ["Name similarity", e.name],
  ["Token order", e.sorted_ratio],
  ["Direct", e.direct],
  ["Character cosine", e.cosine],
  ["Arrival", e.arrival],
  ["Stay length", e.stay],
  ["Category", e.room],
]
  .map(
    ([label, v]) =>
      `<div class="bar"><span>${label}</span><progress max="1" value="${v || 0}"></progress><b>${v == null ? "N/A" : v.toFixed(2)}</b></div>`,
  )
  .join("")}
<small>Agency and hotel score gaps · ${e.gaps.map((g) => g.toFixed(2)).join(" / ")}</small>`
    : ""
}
${x.top.length ? "<h4>Other candidates</h4>" : ""}${x.top.map((c) => `<p>${esc(c.name)} · ${Math.round(c.score * 100)}/100<br><small>${esc(c.ref)} · ${esc(c.id)}</small></p>`).join("")}
<details><summary>Original values</summary><pre>${esc(JSON.stringify([x.a?.raw, x.h?.raw], null, 2))}</pre></details></details>`;
}
function detail(x) {
  if (!x) return "";
  const a = x.a,
    h = x.h,
    r = a || h,
    confirmed = x.bucket === "Confirmed",
    invalid = x.bucket === "Invalid";
  const hint = invalid
    ? "Fix the source and import again. This row stays in the report."
    : !a
      ? "Select an agency record to review a possible link."
      : !h
        ? x.issues.includes("Competing candidates")
          ? "More than one record fits. Verify an independent ID before linking."
          : "Check with the hotel or choose a candidate manually."
        : x.status === "Correction requested"
          ? "Await the hotel response. No message has been sent."
          : x.open
            ? confirmed
              ? "Link confirmed. Decide how to handle the difference."
              : "Confirming the link keeps this difference open."
            : x.status !== "Open"
              ? "The recorded decision is in Activity."
              : confirmed
                ? "The reservation is confirmed."
                : "Check the evidence before confirming.";
  const note = (required = false) =>
    `<label class="notelabel">${required ? "Reason or evidence" : "Note or override reason"}<textarea id="reason" placeholder="Add a short note for the handover" maxlength="512">${esc(s.notes[x.id] || "")}</textarea></label>`;
  const act = (title, ic = "", cls = "", decision = title) =>
    btn("decide", title, ic, cls, `data-value="${decision}"`);
  const needsReason = x.ev?.flags.length > 0;
  const heading = `<div class="between"><h2>${esc(r.name)}</h2>${tag(x.bucket, x.bucket === "Invalid" ? "bad" : "")}</div><small>${esc(hotelTitle(r.hotel))} · ${esc([a?.id, h?.id].filter(Boolean).join(" / "))}</small>`;
  const message = tip(
    x.issues.length ? x.issues.join(" · ") : "Booking details agree",
    hint,
    invalid ? "bad" : x.open ? "" : "green",
  );
  const stats = `<div class="delta">${x.delta != null ? `${confirmed ? "Confirmed" : "Provisional"} · ${x.delta > 0 ? "+" : ""}${x.delta} room-night${Math.abs(x.delta) === 1 ? "" : "s"}` : ""}${x.money.delta != null ? ` <b>${x.money.delta > 0 ? "+" : ""}${money(x.money.delta, x.money.currency)}</b>` : ""}</div>`;
  let actions = "";
  if (!invalid && a) {
    if (!confirmed) {
      const rejHtml = x.rejected?.length
        ? `<details><summary>Rejected candidates (${x.rejected.length})</summary>${x.rejected.map((rj) => `<div class="between line"><span>${esc(rj.name)} <small>${esc(rj.id)}</small></span>${btn("restorePair", "Restore", "undo", "bare", `data-hotel-id="${esc(rj.id)}"`)}</div>`).join("")}<small>Enter a reason above before restoring a rejected candidate.</small></details>`
        : "";
      actions = `${needsReason ? note(true) : ""}<div class="actions">${h ? act("Confirm link", "check", "primary") + act("Reject", "close") : ""}${btn("alt", h ? "Choose another" : "Choose a hotel record", "search", h ? "" : "primary")}${x.deferred ? tag("Left unresolved") : act("Leave unresolved", "", "bare")}</div>${!needsReason ? `<details><summary>Add a note</summary>${note()}</details>` : ""}${rejHtml}`;
    } else {
      const issueHtml = x.issues.length
        ? `<h4>Issue · ${esc(x.status)}</h4>${x.note ? `<p>${esc(x.note)}</p>` : ""}${note(true)}<div class="actions">${x.status === "Open" ? act("Request hotel correction", "file", "primary", "Correction requested") + act("Accept difference", "", "", "Accepted difference") : ""}${x.open ? act("Mark resolved", "check", "", "Resolved") : act("Reopen issue", "", "", "Open")}</div>`
        : "";
      const unlinkHtml = `<details><summary>Unlink this reservation</summary>${x.issues.length ? "" : note(true)}<small>Use the reason field above, then unlink to return both rows for reconsideration.</small><div class="actions">${act("Unlink reservation", "undo", "", "Unlink")}</div></details>`;
      actions = issueHtml + unlinkHtml;
    }
  }
  return `<section class="detail card" tabindex="-1">${btn("backList", "Back to queue", "back", "bare phone")}${heading}${message}${compare(a, h)}${stats}${actions}${a && !invalid ? reasoning(x) : ""}<div class="between footline">${btn("previous", "Previous", "prev", "bare")}<small>j/k navigate · / search · u undo</small>${btn("next", "Next record", "next", "bare reverse")}</div></section>`;
}
function queue() {
  const list = filtered();
  if (!list.some((x) => x.id === s.id)) s.id = list[0]?.id;
  const strongBar =
    d.strongCount > 0
      ? `<div class="between tip green">${icon("check")}<div><b>${d.strongCount} unflagged strong suggestion${d.strongCount === 1 ? "" : "s"}</b><small>Score ≥ ${d.rules.threshold}/100, clear margin on both sides, no risk flags. Open discrepancies stay in review.</small></div><div class="actions">${btn("filter", "View", "search", "bare", 'data-value="Strong suggestions"')}${btn("openStrong", "Confirm all strong", "check", "primary")}</div></div>`
      : "";
  return `${metrics()}${strongBar}<div class="split ${s.mobile ? "inspect" : ""}"><section class="card list"><div class="pad">${tools()}</div>
${list.length ? `<div class="entry head"><span></span><span>Guest / return</span><span>Score</span><span>Finding · ${list.length}</span><span></span></div><div id="records">${list.map(rowChoice).join("")}</div>` : `<div class="empty"><h3>${s.filter === "Needs review" && !s.search && !s.property ? "All items reviewed" : "No rows match these filters"}</h3>${btn("clear", "Clear filters", "reset")}</div>`}</section>${detail(active())}</div>`;
}
function summaries() {
  const finance = s.role === "Finance";
  const rates = [...new Set(rows.map((x) => x.money.currency).filter(Boolean))];
  const prices = rates
    .map((c) => {
      const subset = rows.filter(
        (x) => x.money.currency === c && x.money.delta != null,
      );
      const sum = (k, extra = false) => {
        const a = subset.filter(
          (x) => x.bucket === k && (!extra || x.money.extra_delta != null),
        );
        return a.length
          ? money(
              a.reduce(
                (v, x) => v + (extra ? x.money.extra_delta : x.money.delta),
                0,
              ),
              c,
            )
          : "—";
      };
      const groups = [
        ["Higher totals", (x) => x.money.delta > 0],
        ["Lower totals", (x) => x.money.delta < 0],
        ["Extra charges", (x) => x.money.extra_delta > 0],
      ];
      const breakdown = groups
        .map(([k, test]) => {
          const group = subset.filter(test);
          const total = group.reduce(
            (v, x) =>
              v + (k === "Extra charges" ? x.money.extra_delta : x.money.delta),
            0,
          );
          return btn(
            "moneyGroup",
            k + " · " + group.length + " stays · " + money(total, c),
            "next",
            "reverse",
            `data-value="${k}" data-currency="${esc(c)}"`,
          );
        })
        .join("");
      return `<div class="costs"><div><small>Confirmed difference</small><h2>${sum("Confirmed")}</h2></div><div><small>Pending difference</small><h2>${sum("Pending")}</h2></div><div><small>Comparable pairs</small><h2>${subset.length}</h2></div></div><div class="actions breakdown">${breakdown}</div>`;
    })
    .join("");
  const controls = `<div class="between"><h2>Charge review</h2>${btn("charges", "Review differences", "money", "primary")}</div>${prices || "<p>No comparable totals yet. Map inclusive totals and currencies on both lists.</p>"}<small>Hotel minus agency, grouped by currency. The buttons cover all linked and proposed stays. Extras are already included. A dash means no comparable pairs.</small>`;
  return `${readiness()}${metrics()}${finance ? `<div class="card pad">${controls}</div>` : ""}
<section class="card pad"><h2>Property overview</h2><p>Open a hotel to review its outstanding work.</p><div class="overflow"><table><thead><tr><th>Property</th><th>Agency</th><th>Hotel</th><th>Confirmed</th><th>Open items</th><th>Room issues</th><th>Charge issues</th></tr></thead><tbody>
${properties
  .map((h) => {
    const subset = rows.filter((x) => (x.a || x.h).hotel === h);
    return `<tr><td>${btn("drill", hotelTitle(h), "building", "bare", `data-hotel="${esc(h)}"`)}</td>${[(x) => x.a, (x) => x.h, filters.Confirmed, filters["Needs review"], (x) => isRoom(x) && x.open, (x) => monetary(x) && x.open].map((test) => `<td>${subset.filter(test).length}</td>`).join("")}</tr>`;
  })
  .join("")}</tbody></table></div></section>
<div class="card pad">${finance ? `<h2>Review by exception</h2>${shortcuts()}` : controls}</div>
<div class="card pad"><h2>Decision progress</h2><p>${counts.Confirmed} of ${counts.Agency} agency rows linked · ${counts.Corrections} corrections awaiting a response</p><progress aria-label="Confirmed agency rows" max="${counts.Agency || 1}" value="${counts.Confirmed}"></progress><p>Confirmed room-night difference <b>${counts["Confirmed room-night change"] ?? "—"}</b> · ${counts["Comparable pairs"]} comparable pairs</p>${!finance ? shortcuts() : ""}</div>${health()}`;
}
function shortcuts() {
  return `<div class="actions">${["Date differences", "Room differences", "Ambiguous", "Corrections", "Invalid rows"].map((k) => btn("filter", k + " · " + rows.filter(filters[k]).length, "", "", `data-value="${k}"`)).join("")}</div>`;
}
function history() {
  return `${timeline()}<section class="card pad"><div class="between"><h2>Activity</h2><small>${esc(d.account || s.role)}</small></div><p>${d.account ? "New decisions are recorded under your signed-in username." : "Practice actions stay in this session."}</p>${
    audit.length
      ? [...audit]
          .reverse()
          .map(
            (a) =>
              `<div class="log"><span class="circle">${icon(a.action === "Undo" ? "undo" : "check")}</span><div><strong>${esc(a.action)} · ${esc(a.reviewer)}${a.batch ? " · Batch " + esc(a.batch) : ""}</strong><small>${esc(a.utc.slice(0, 19).replace("T", " "))} UTC · ${esc(a.agency)} / ${esc(a.hotel)}</small>${a.reason ? `<p>${esc(a.reason)}</p>` : ""}<details><summary>Before and after</summary><pre>${esc(JSON.stringify([a.before, a.after], null, 2))}</pre></details></div></div>`,
          )
          .join("")
      : "<p>No decisions yet. Confirm, reject or defer a record to begin.</p>"
  }</section>`;
}
function handover() {
  const draft = rows.some((x) => x.open || x.bucket !== "Confirmed");
  const hotels = [
    ...new Set(
      rows
        .filter((x) => x.status === "Correction requested")
        .map((x) => x.a.hotel),
    ),
  ];
  return `${readiness()}<div class="between blocktitle"><h2>Export and handover</h2>${btn("queue", "Back to queue", "back")}</div><div class="split"><div class="card pad"><div class="between"><h2>Review workbook</h2>${tag(draft ? "Draft" : "Reviewed", draft ? "gold" : "")}</div><p>Internal review, original values, decisions, outstanding issues and audit history.</p>${Object.entries(
    counts,
  )
    .map(
      ([k, v]) =>
        `<div class="line between"><span>${esc(k)}</span><b>${v ?? "—"}</b></div>`,
    )
    .join(
      "",
    )}<div class="actions">${btn("workbook", "Download review workbook", "download", "primary")}${d.public ? "" : btn("saveCheckpoint", "Save progress (.json)", "file")}</div><small>${d.public ? "Replay progress lasts until reset or the end of the session." : "Save progress downloads a checkpoint so you can resume later. Checkpoints contain guest details. Keep them on protected storage."}</small></div>
<div class="card pad"><h2>Hotel correction list</h2><p>Only confirmed stays marked for correction. Includes the requested booking details without internal notes or audit history.</p>${hotels.length ? hotels.map((h) => `<div class="between line">${esc(hotelTitle(h))}${btn("requests", "Download requests", "download", "", `data-hotel="${esc(h)}"`)}</div>`).join("") : tip("No corrections requested", "Confirm a link and request a correction to prepare this file.", "green")}<p>${d.hub.scope ? "Synthetic practice only. Keep this file local." : "Review before sharing. Nothing is sent automatically."}</p>${btn("filter", "Review outstanding items", "arrow", "reverse", 'data-value="Needs review"')}</div></div>`;
}
function revisionView() {
  const rev = d.revision;
  const rFilter = s.revFilter || "All";
  const statusTone = (st) =>
    st === "Resolved"
      ? ""
      : st === "Changed confirmed" || st === "New issue" || st === "Invalid"
        ? "bad"
        : st === "Unchanged clean"
          ? ""
          : "gold";
  const t = d.revisionPanel;
  const controls = d.hub.scope
    ? refreshPanel()
    : `<section class="card pad"><div class="kicker">Follow up</div><h2>Revision review</h2><p>Compare a complete replacement hotel list covering all properties. For several hotels, combine their returns into one sheet and include the property on each row.</p>
<label>Revised confirmation<input type="file" id="revisionFile" accept=".xlsx,.csv"></label><div class="actions">${btn("uploadRevision", "Map revised file", "file", "primary")}${d.pms.enabled ? btn("pullRevision", "Retrieve latest hotel list", "building") : ""}</div></section>
${
  t && !rev
    ? `<section class="card pad"><div class="between"><h3>${esc(t.file)} · ${t.rows} stays</h3>${t.sheets.length > 1 ? `<label>Worksheet<select id="vSheet">${options(t.sheets, t.sheet)}</select></label>` : ""}<label>Numeric dates<select id="revLocale">${options(["ISO", "DMY", "MDY"], s.revLocale || "ISO")}</select></label></div>${t.headers.map((h, i) => `<div class="mapline"><strong>${esc(h)}</strong><span>${t.examples[i].map(esc).join(" · ")}</span><select data-vcol="${i}" aria-label="Revised destination ${i + 1}">${options(["Ignore", ...d.fields], t.suggestions[i][0], (k) => labels[k])}</select>${t.suggestions[i][2] ? tag("Check", "gold") : ""}</div>`).join("")}
${check("vLocal", "The hotel uses stable local booking IDs across both versions")}<p>Only verified IDs within the same property can identify a previous stay. A name alone never transfers approval.</p>${btn("compareRevision", "Compare revision", "arrow", "primary reverse")}</section>`
    : ""
}`;
  if (!rev) return controls + timeline();
  const m = rev.metrics;
  const pct =
    m.resolution_pct == null ? "N/A" : m.resolution_pct.toFixed(1) + "%";
  const kpis = `<div class="costs rev-kpis"><div><small>Original issues</small><h2>${m.original_discrepancies}</h2></div><div><small>Resolved</small><h2>${m.resolved}</h2></div><div><small>Outstanding</small><h2>${m.outstanding}</h2></div><div><small>New issues</small><h2>${m.new_issues}</h2></div><div><small>Changed confirmed</small><h2>${m.changed_confirmed}</h2></div><div><small>Resolution %</small><h2>${pct}</h2></div></div>`;
  const readyBanner = m.ready_for_arrivals
    ? tip(
        "Ready for arrivals",
        "Zero outstanding, new, changed-confirmed, review, or invalid records remain.",
        "green",
      )
    : tip(
        "Not ready for arrivals",
        `${m.outstanding} outstanding · ${m.new_issues} new · ${m.changed_confirmed} changed confirmed · ${m.review_needed} identity review · ${m.invalid} invalid.`,
        "",
      );
  const statuses = [
    "All",
    "Changed confirmed",
    "New issue",
    "Outstanding",
    "Review",
    "Resolved",
    "Invalid",
    "Unchanged clean",
  ];
  const shown =
    rFilter === "All"
      ? rev.items
      : rev.items.filter((x) => x.status === rFilter);
  const table = `<div class="overflow"><table><thead><tr><th>Guest</th><th>Shared ID</th><th>Previous issue</th><th>Revised result / V1→V2 changes</th><th>Link method</th><th>Status</th></tr></thead><tbody>${shown
    .map(
      (x) =>
        `<tr><td><strong>${esc(x.guest)}</strong><small>${esc(x.hotel)}</small></td><td><code>${esc(x.shared_ref || "—")}</code></td><td>${esc(x.previous_issues.join(" · ") || "—")}</td><td>${esc(x.summary)}${x.hotel_changes.length ? `<small>${esc(x.hotel_changes.join(" · "))}</small>` : ""}</td><td><small>${esc(x.link_method)}</small></td><td>${tag(x.status, statusTone(x.status))}</td></tr>`,
    )
    .join("")}</tbody></table></div>`;
  return `${controls}<section class="card pad">${readyBanner}${kpis}<div class="between" style="margin-top:12px"><h3>Record comparison · ${shown.length}</h3><select aria-label="Filter revision status" id="revFilter">${options(statuses, rFilter, (k) => k + " · " + (k === "All" ? rev.items.length : rev.items.filter((i) => i.status === k).length))}</select></div>${table}<div class="actions">${btn("downloadRevision", "Export revision workbook", "download")}${d.public ? "" : btn("saveCheckpoint", "Save previous review", "file")}</div>
<p>Save your current work first. Only verified, unchanged clean confirmations will carry over. Changed stays need fresh approval. This starts a new undo history.</p>${check("switch", "Use this complete hotel list for the next review")}${btn("promote", "Open updated review", "arrow", "primary reverse")}</section>${timeline()}`;
}
function timeline() {
  return `<section class="card pad"><h3>Review timeline</h3><div class="trail">${d.timeline.map((t) => `<div><small>${esc(t.utc.slice(0, 19).replace("T", " "))} UTC</small><b>${esc(t.stage)}</b>${t.resolved != null ? `<small>${esc(t.resolved)} resolved · ${esc(t.outstanding)} outstanding</small>` : ""}</div>`).join("")}</div></section>`;
}
function readiness() {
  const o = d.overview;
  return `<section class="card pad"><div class="between"><div><div class="kicker">Operational readiness</div><h2>${esc(o.status)}</h2><p>${o.critical} critical · ${o.waiting} records need attention · ${o.resolved} resolved</p></div>${o.ready ? tag("Reviewed") : btn("filter", "Review outstanding items", "next", "primary", 'data-value="Needs review"')}</div><div class="actions">${Object.entries(
    o.actions,
  )
    .map(([k, v]) => tag(k + " · " + v, "gold"))
    .join("")}</div></section>`;
}
function health() {
  const o = d.overview;
  return `<section class="card pad"><div class="kicker">This session</div><h3>System health &amp; processing</h3><div class="health">${Object.entries(
    {
      Import: o.timings.import,
      Scoring: o.timings.scoring,
      Assignment: o.timings.assignment,
      "Last export": o.timings.export,
      "Invalid rows": o.invalid_pct + "%",
      "Unlinked valid agency rows": o.abstention_pct + "%",
      "Manual overrides": String(o.overrides) + " · " + o.override_pct + "%",
      "API failures": String(o.failures),
      Resolved: String(o.resolved),
      Outstanding: String(o.open),
    },
  )
    .map(
      ([k, v]) =>
        `<div><small>${esc(k)}</small><b>${v == null ? "—" : esc(v) + (typeof v === "number" ? " ms" : "")}</b></div>`,
    )
    .join(
      "",
    )}</div><small>Times cover local processing. A dash means this step hasn't been measured in this session.</small></section>`;
}
function pmsView() {
  const p = d.pms;
  return `<section class="card pad"><div class="between"><div><div class="kicker">Optional HTTP connector</div><h2>Hotel connection</h2></div>${tag(p.enabled ? (p.send ? "Sending enabled" : "Read only") : "File workflow", p.send ? "gold" : "")}</div>
${!p.enabled ? `<p>Use a property-specific correction workbook, then bring the returned file into Revision review. To connect a hotel endpoint, follow docs/connector.md and restart the app.</p>${btn("export", "Prepare correction list", "download", "primary")}` : `<p>Retrieve the full event from the configured hotel service. Check the returned list before replacing any decisions.</p><div class="actions">${btn("pmsHealth", "Test connection", "secure")}${btn("pullRevision", "Retrieve revised list", "building")}</div>`}</section>
${
  p.enabled
    ? `<section class="card pad"><h3>Requests awaiting review · ${p.requests.length}</h3><p>Only stays marked for correction are listed. Check the exact outbound fields below. A service receipt leaves the discrepancy open until you verify the response.</p>
${p.requests.map((x, i) => `<div class="line"><label class="check"><input type="checkbox" data-pms value="${esc(x.key)}" ${x.error ? "disabled" : ""}>${esc(x.key)}</label>${x.error ? esc(x.error) : `<pre>${esc(JSON.stringify(x.body, null, 2))}</pre>`}</div>`).join("")}
${p.requests.length ? `<div class="actions">${btn("pmsStatus", "Check selected receipts", "history")}</div>${p.send ? check("approve", "I authorize sending the selected requests to the configured hotel endpoint.") + btn("pmsSend", "Submit selected changes", "arrow", "primary") : ""}` : btn("queue", "Review bookings", "queue")}
${p.results.map((r) => `<div class="line">${esc(r.key)} · ${esc(r.receipt)} ${tag(r.status, r.error ? "bad" : "")}</div>`).join("")}</section>
<section class="card pad"><h3>Connection activity</h3>${
        p.log
          .slice()
          .reverse()
          .map(
            (a) =>
              `<div class="line">${esc(a.utc.slice(11, 19))} UTC · ${esc(a.method)} ${esc(a.route)} · attempt ${a.attempt} · ${a.status || "Network failure"} · ${a.ms} ms</div>`,
          )
          .join("") || "<p>No calls yet.</p>"
      }</section>`
    : ""
}${health()}`;
}
