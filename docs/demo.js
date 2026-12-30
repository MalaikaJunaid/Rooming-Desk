"use strict";
const workspace = document.querySelector("#workspace");
document.querySelector("#art").innerHTML = illustration();
let mode = "desk", version = 0, active = 0;
const choices = new Map();
const fields = ["Arrival", "Checkout", "Room type"];
const issue = stay => fields.findIndex((_,i) => stay.agency[i] !== stay.hotel[i]);
const key = row => version + row.name;
const status = row => choices.get(key(row)) || (issue(row) < 0 ? "Ready to review" : fields[issue(row)] + " differs");

function desk(row) {
  const different = issue(row);
  const choice = choices.get(key(row));
  const hint = different === 1 ? "The hotel checkout is one day early. Request the missing night." :
    different === 2 ? "The hotel changed the suite to a standard room. Check the category before approval." :
    "Arrival, checkout and category agree. Confirm only after checking the guest.";
  return `<div class="line"><h3>${row.name}</h3><span class="pill">${row.score}% match score</span></div>
    <table><thead><tr><th>Stay detail</th><th>Agency</th><th>Hotel</th></tr></thead>
    <tbody>${fields.map((field,i) => `<tr><th>${field}</th><td>${row.agency[i]}</td><td class="${different===i ? "warn" : ""}">${row.hotel[i]}</td></tr>`).join("")}</tbody></table>
    <div role="status">${choice ? choice + ". " + (choice==="Correction requested" && !version ? "Open the revised return to verify the change." : "Select another stay or undo this decision.") : hint}</div>
    <div class="actions">${choice ? `${!version && choice==="Correction requested" ? '<button class="primary" data-version>Check revised return →</button>' : ''}<button data-choice="">Undo decision</button>` :
     `<button class="primary" data-choice="${different<0 ? "Confirmed" : "Correction requested"}">${different<0 ? "Confirm stay" : "Request correction"}</button><button data-choice="Deferred">Leave unresolved</button>`}</div>`;
}

function lab(row) {
  const verdict = row.shadow === null ? "Withheld" : "Proposed";
  return `<div class="line"><h3><bdi>${row.agency}</bdi> · <bdi>${row.hotel}</bdi></h3><span class="pill">${verdict}</span></div>
    <table><thead><tr><th>Arabic</th><th>GRU output</th><th>Latin</th></tr></thead>
    <tbody>${row.tokens.map(t => `<tr><td>${t.ar}</td><td>${t.generated}</td><td>${t.en}</td></tr>`).join("")}</tbody></table>
    <p>${row.status === "Ambiguous" ? "Two candidates have the same score. The model withholds the link because spelling alone cannot distinguish these stays." : "The model compares phonetic keys, generated spelling and length. A proposal leaves the review queue unchanged."}</p>
    <p>Ranking score <b>${row.score.toFixed(3)}</b> · Desk proposal <b>${row.desk_name || "None"}</b></p>
    <a href="https://github.com/MalaikaJunaid/Rooming-Desk/blob/main/docs/PHASE5.md">Read the research and limitations ↗</a>`;
}

function render() {
  const study = mode === "lab";
  const rows = study ? replay.lab : replay.stays[version];
  const title = study ? "Arabic–Latin name matching" : "Training House · " + (version ? "Revised return" : "First return");
  const info = study ? "Frozen PG model · ANETAC · Noncommercial research" : version ?
    "Maya’s checkout is fixed. Leila’s room category has changed." :
    "12 Jan 2027 · 4 stays · 1 cancelled booking excluded";
  document.querySelectorAll("[data-mode]").forEach(b => b.setAttribute("aria-pressed", b.dataset.mode === mode));
  workspace.innerHTML = `<div class="heading line"><div><h2>${title}</h2><small>${info}</small></div>
    ${study ? "" : `<button data-version>${version ? "← First return" : "View revised return →"}</button>`}</div>
    <div class="split"><div class="list">${rows.map((r,i) => `<button data-row="${i}" aria-pressed="${active===i}">
    <span class="avatar" aria-hidden="true">${study ? i+1 : r.name.split(" ").map(n=>n[0]).join("")}</span>
    <span>${study ? `<bdi>${r.agency}</bdi> · <bdi>${r.hotel}</bdi>` : r.name}<small>${study ? r.status : status(r)}</small></span><b>›</b></button>`).join("")}</div>
    <article class="card" aria-live="polite">${study ? lab(rows[active]) : desk(rows[active])}</article></div>`;
}

document.addEventListener("click", e => {
  const b = e.target.closest("button");
  if (!b) return;
  const d = b.dataset;
  if (d.mode) { mode = d.mode; active = 0; }
  if (b.id === "reset") { choices.clear(); active = version = 0; mode = "desk"; }
  if ("version" in d) { version = 1 - version; active = 0; }
  if ("row" in d) active = Number(d.row);
  if ("choice" in d) {
    const id = key(replay.stays[version][active]);
    if (d.choice) choices.set(id, d.choice);
    else choices.delete(id);
  }
  render();
  if (!b.isConnected) workspace.querySelector(`[data-row="${active}"]`).focus({preventScroll:true});
});
render();
