// On-demand research workspace. No operational review events are emitted here.
const labFilters = {
  All: () => true,
  Differences: (x) => x.different === true,
  Withheld: (x) => x.shadow == null,
  "Multi-part": (x) => x.scope === "Multi",
  Rated: (x) => Boolean(x.feedback),
};
function labAction(k, b) {
  if (k === "labRun" || k === "labExport" || k === "labFeedback") {
    if (k === "labExport") s.which = 0;
    send(k, {
      snapshot: d.lab?.id,
      index: Number(b.dataset.index || 0),
      choice: b.dataset.value,
    });
    return;
  }
  if (k === "lab") after("lab");
  if (k === "labBack") after("start");
  if (k === "labSelect") s.labIndex = Number(b.dataset.index);
  if (k === "labFilter") {
    s.labFilter = b.dataset.value;
    s.labIndex = null;
  }
  draw();
  if (k === "labSelect" && window.innerWidth < 760)
    $(".lab-detail")?.scrollIntoView({ block: "start" });
}
const labNum = (n) => (n == null ? "—" : n.toFixed(3));
const labName = (v) => '<bdi dir="auto">' + esc(v) + "</bdi>";
const labRate = (n, m) => (m ? ((100 * n) / m).toFixed(1) + "%" : "—");
function labMeter(label, n) {
  if (n == null) return "";
  return `<div class="lab-meter"><span>${esc(label)}</span><span class="lab-track"><span style="width:${100 * n}%"></span></span><b>${labNum(n)}</b></div>`;
}
function labDetail(r, x) {
  const multi = x.scope === "Multi";
  const flag =
    x.different == null
      ? "Outside shared scope"
      : x.different
        ? "Different suggestions"
        : "Same outcome";
  const why = {
    "Below cutoff": "At least one token did not clear the cutoff.",
    Ambiguous:
      "Another candidate is tied, stronger or within 0.05 on either side.",
    Contested: "The one-to-one assignment withheld this pair.",
    Proposed: "This pair cleared the cutoff and the competition checks.",
  }[x.status];
  const operator =
    x.locked != null
      ? x.locked === x.candidate
        ? "Confirmed this pair"
        : "Confirmed another stay"
      : x.rejected.includes(x.candidate)
        ? "Rejected this pair"
        : "No decision on this pair";
  const box = (label, name, subtitle) =>
    `<div><small>${esc(label)}</small><strong>${labName(name)}</strong><small>${esc(subtitle)}</small></div>`;
  return `<article class="card lab-detail"><div class="between"><div class="kicker">Agency · A${x.i + 1}</div>${tag(flag)}</div>
  <h2>${labName(x.agency)}</h2>
  <div class="lab-pair">${box("Original desk", x.desk_name || "No link", x.desk != null ? "Hotel H" + (x.desk + 1) : "Weighted matcher")}
  ${box("Shadow · " + r.method, x.shadow == null ? "Withheld" : x.hotel, x.shadow == null ? x.status : "Hotel H" + (x.shadow + 1))}</div>
  <p><b>Candidate H${x.candidate + 1} · ${labName(x.hotel)}</b><br>${esc(why)}</p>
  <small>Desk score ${labNum(x.desk_score)} · Shadow score ${labNum(x.score)} · Gap ${labNum(x.gap)}</small>
  <small>${esc(x.reference)} · ${esc(operator)}</small>
  ${multi ? '<p class="lab-note">Experimental full name. We compare tokens in order and keep the lowest score.</p>' : ""}
  ${x.tokens
    .map(
      (
        t,
      ) => `<div class="lab-token"><div class="between"><b>${labName(t.ar)} ↔ ${labName(t.en)}</b>${tag("Score " + labNum(t.score))}</div>
  ${t.generated != null ? `<small>GRU spelling · ${labName(t.generated || "No output")}</small>` : ""}
  ${labMeter("Phonetics", t.phonetic)}${labMeter("GRU similarity", t.gru)}${labMeter("Length", t.length)}</div>`,
    )
    .join("")}
  <small>Each score measures a different signal. None gives the probability of a booking match.</small>
  <div class="lab-token"><strong>Do these two rows represent the same stay?</strong><small>Rate A${x.i + 1} and H${x.candidate + 1} only. Choose Unsure if you lack independent evidence.</small>
  <div class="actions">${["Same stay", "Different stay", "Unsure", ...(x.feedback ? ["Clear"] : [])].map((c) => btn("labFeedback", c, x.feedback === c ? "check" : "", x.feedback === c ? "primary" : "", `data-index="${x.i}" data-value="${c}" aria-pressed="${x.feedback === c}"`)).join("")}</div></div></article>`;
}
function labResults(r) {
  const all = r.rows,
    compared = all.filter((x) => x.different != null),
    h = r.history;
  const dif = compared.filter((x) => x.different).length;
  const attempts = h.filter((x) => x.method !== "No eligible pairs");
  const fallback = attempts.filter((x) => x.method === "Phonetic").length;
  const metric = (value, title, desc) =>
    `<div><small>${esc(title)}</small><strong>${esc(value)}</strong><small>${esc(desc)}</small></div>`;
  const filter = s.labFilter || "All";
  const list = all.filter(labFilters[filter]);
  const activeRow = list.find((x) => x.i === s.labIndex) || list[0];
  const elapsed = h.map((x) => x.ms).sort((a, b) => a - b);
  return `${r.warning ? tip(r.method, r.warning) : ""}
  <div class="lab-stats card">${metric(all.length + " / " + r.total, "Rows scored", "Agency rows in scope")}
  ${metric(labRate(dif, compared.length), "Disagreement", dif + " of " + compared.length + " comparable")}
  ${metric(all.filter((x) => x.shadow != null).length, "Suggestions", all.filter((x) => x.shadow == null).length + " withheld")}
  ${metric(r.ms.toFixed(1) + " ms", "Last comparison", "p95 " + elapsed[Math.ceil(h.length * 0.95) - 1].toFixed(1) + " ms · " + h.length + (h.length === 1 ? " run" : " runs"))}
  ${metric(labRate(fallback, attempts.length), "Phonetic fallback", fallback + " of " + attempts.length + (attempts.length === 1 ? " attempt" : " attempts"))}</div>
  <div class="between lab-bar"><span><b>${esc(r.method)}</b> · Study v${esc(r.version)} · Desk extension v${esc(r.wrapper)} ${r.cut != null ? "· Cutoff > " + r.cut : ""}</span>
  ${btn("labExport", "Export evidence", "download")}</div>
  ${
    !all.length
      ? r.warning
        ? ""
        : tip(
            "No eligible Arabic–Latin pairs",
            "Check name scripts, token counts, dates, hotel and shared references. Same-script files stay in the review queue.",
          )
      : `
  <div class="lab-grid"><section><div class="actions lab-filters">${Object.entries(
    labFilters,
  )
    .map(([key, fn]) =>
      btn(
        "labFilter",
        key + " " + all.filter(fn).length,
        "",
        key === filter ? "primary" : "",
        `data-value="${key}" aria-pressed="${key === filter}"`,
      ),
    )
    .join("")}</div>
  <div class="card lab-list">${list.map((x) => `<button data-do="labSelect" data-index="${x.i}" aria-pressed="${x === activeRow}"><span><small>A${x.i + 1} · ${x.scope === "Single" ? "Single token" : "Experimental"}</small><strong>${labName(x.agency)} ↔ ${labName(x.hotel)}</strong></span><span>${tag(x.status === "Proposed" && x.different ? "Different" : x.status)}${x.feedback ? icon("check") : ""}</span></button>`).join("") || "<p>No rows for this filter.</p>"}</div>
  <small>Feedback stays in this session. Export before resetting or changing files. The JSON uses row indices and numeric evidence and omits names, dates of stay and booking references. Keep it private.</small></section>
  ${activeRow ? labDetail(r, activeRow) : ""}</div>`
  }
  <details class="card lab-doc"><summary>Monitoring and interpretation</summary>
  <p>Disagreement compares the original desk assignment with the shadow suggestion, including cases where just one withheld. We exclude desk links outside the candidate scope. A disagreement alone cannot establish which matcher is correct.</p>
  <p>Of ${all.length} scored rows, ${all.filter((x) => x.locked === x.candidate).length} have a desk confirmation for this candidate, ${all.filter((x) => x.locked != null && x.locked !== x.candidate).length} have a different confirmation and ${all.filter((x) => x.rejected.includes(x.candidate)).length} include a rejection of this candidate. Confirmations and ratings are unverified feedback.</p>
  <p>Timing includes model loading, comparison and assignment for up to 50 runs on this list. Fallback counts only completed phonetic passes. Review-only failures count as attempts. Each lab row number is its position among valid records. The gap is the lead over the strongest competing row or column. A dash means there was no competitor.</p>
  ${h
    .slice()
    .reverse()
    .map((x) => `<small>${esc(x.at)} · ${esc(x.method)} · ${x.ms} ms</small>`)
    .join("")}</details>`;
}
function labView() {
  const demo = !d.run,
    r = d.lab;
  return `<section class="lab">${demo ? btn("labBack", "Home", "back", "bare") : ""}
  <div class="lab-head"><div><div class="kicker">${demo ? "Fictional example" : d.hub.scope ? "Sandbox review" : "Current review"} · Shadow mode</div>
  <h2>Arabic &amp; Latin name matching</h2>
  <p>See where the model and the desk disagree. Your review queue, exports and hotel system stay unchanged.</p>
  <small>Local CPU · Noncommercial research only · ${demo ? "Eight fictional stays" : "Use only authorized research data"}</small></div>
  ${btn("labRun", r ? "Run again" : demo ? "Run example" : "Run comparison", "arrow", "light reverse")}</div>
  ${r ? labResults(r) : ""}
  <details class="card lab-doc" ${!r ? "open" : ""}><summary>What did the model learn?</summary>
  <p>A character-level GRU learned Arabic-to-Latin spellings from 20,000 ANETAC name pairs. The PG ranker combines the generated spelling, phonetics and length agreement. It can confuse similar spellings.</p>
  <p><b>Phase 4 study · Single tokens only</b><br>99.21% precision · 93.83% recall · 96.45% F1. There were 9 false links and 74 misses in 100 constructed batches. Hotel accuracy remains unknown.</p>
  <p>We compare opposite scripts with equal token counts and respect desk blocking rules. Multi-part comparisons are experimental. Verify identity independently. Only decisions in the review queue affect your handover.</p></details></section>`;
}
