// Local component fragment. The files share a render scope in views.py.
function draw(focus = "") {
  const old = $("#records");
  if (old && !focus) s.scroll = old.scrollTop;
  const body = {
    start,
    upload,
    map,
    queue,
    summary: summaries,
    revision: revisionView,
    pms: hubView,
    lab: labView,
    hub: hubView,
    history,
    export: handover,
  }[s.page];
  root.innerHTML =
    titleBar() +
    (d.run && s.page !== "map" ? nav() : "") +
    body() +
    footer() +
    '<div id="status" aria-live="polite"></div>' +
    (s.modal ? modal() : "");
  if (!selectable) {
    root.querySelectorAll('[data-do="resume"],[data-do="resumeCheckpoint"]').forEach(el => el.remove());
    if (d.access === "Coordinator") root.querySelectorAll('[data-do="pmsSend"]').forEach(el => el.remove());
    if (d.access === "Finance") root.querySelectorAll('[data-do="decide"],[data-do="openStrong"],[data-do="undo"],[data-do="revision"],[data-do="pms"],[data-do="lab"],[data-do="saveCheckpoint"],[data-do="restorePair"]').forEach(el => el.remove());
  }
  if (s.modal) {
    const m = $("dialog");
    m.showModal();
    m.oncancel = (e) => {
      e.preventDefault();
      s.modal = "";
      draw();
    };
  }
  if ($("#records")) $("#records").scrollTop = s.scroll || 0;
  if (s.error && !s.modal) notice(s.error, true);
  else if (s.msg) notice(s.msg);
  if (focus && $(focus)) {
    $(focus).focus({ preventScroll: true });
    if ($(focus).setSelectionRange)
      $(focus).setSelectionRange($(focus).value.length, $(focus).value.length);
  }
}
function notice(text, bad = false) {
  if ($("#dialogNotice")) {
    $("#dialogNotice").textContent = text;
    return;
  }
  const box = $("#status");
  box.innerHTML = `<span class="toast ${bad ? "danger" : ""}">${icon(bad ? "warn" : "check")}${esc(text)}</span>`;
  if (!bad)
    setTimeout(() => {
      box.textContent = "";
    }, 3400);
}
function markChanged() {
  s.valid = false;
  if ($(".mapfoot") && $("[data-do=apply]")) {
    $("[data-do=apply]").remove();
    $(".mapfoot>div").textContent = "Mapping changed. Preview again.";
  }
}
function choose(id) {
  s.id = id;
  s.more = false;
  s.mobile = true;
  draw();
  const row = $(".current"),
    list = $("#records");
  if (row && list) {
    const diff =
      row.getBoundingClientRect().top - list.getBoundingClientRect().top;
    if (diff < 0 || diff > list.clientHeight - row.offsetHeight)
      list.scrollTop += diff;
  }
  if (window.innerWidth < 900) {
    $(".detail")?.focus({ preventScroll: true });
    $(".detail")?.scrollIntoView({ block: "start" });
  }
}
function submit(decision, h = "") {
  const x = active();
  send("review", {
    decision,
    a: x?.a?.id || "",
    h: h || x?.h?.id || "",
    reason: s.notes[x?.id] || "",
    reviewer: s.user,
  });
}
root.oninput = (e) => {
  const t = e.target;
  if (t.id === "search") {
    s.search = t.value;
    s.id = null;
    s.scroll = 0;
    draw("#search");
  }
  if (t.id === "altSearch") {
    s.altSearch = t.value;
    draw("#altSearch");
  }
  if (t.id === "event") {
    s.cfg.event = t.value;
    markChanged();
  }
  if (t.id === "user") s.user = t.value;
  if (t.id === "reason") s.notes[s.id] = t.value;
  if (t.id === "propertyName") {
    s.cfg.sources[s.sheet].hotel = t.value;
    markChanged();
  }
  if (t.id === "codes") {
    s.codeText = t.value;
    markChanged();
  }
  if (t.id === "aliases") s.aliases = t.value;
};
root.onchange = (e) => {
  const t = e.target;
  if (t.id === "hubStart" || t.id === "hubEnd") {
    s.hubStart = $("#hubStart").value;
    s.hubEnd = $("#hubEnd").value;
    const preview = $("#currentPreview");
    if (preview)
      preview.hidden =
        s.hubStart !== d.hub.preview.start || s.hubEnd !== d.hub.preview.end;
    return;
  }
  if (t.id === "mewsPricing" || t.id === "hubProperty") {
    if (t.id === "hubStart" || t.id === "hubEnd") {
      s.hubStart = $("#hubStart").value;
      s.hubEnd = $("#hubEnd").value;
      const preview = $("#currentPreview");
      if (preview)
        preview.hidden =
          s.hubStart !== d.hub.preview.start || s.hubEnd !== d.hub.preview.end;
      return;
    }
    if (t.id === "mewsPricing") {
      s.provider = t.value;
      s.hubProperty = null;
    } else s.hubProperty = t.value;
    s.hubStart = s.hubEnd = null;
    draw();
    return;
  }
  if (t.id === "role") {
    changeRole(t.value);
    draw();
    return;
  }
  if (t.id === "vSheet") {
    send("revisionSheet", { sheet: t.value });
    return;
  }
  if (t.id === "revFilter") {
    s.revFilter = t.value;
    draw("#revFilter");
    return;
  }
  if (t.id === "revLocale") {
    s.revLocale = t.value;
    return;
  }
  if (t.id === "filter" || t.id === "hotel") {
    if (t.id === "filter") s.filter = t.value;
    else s.property = t.value;
    s.id = null;
    s.scroll = 0;
    draw("#" + t.id);
    return;
  }
  if (t.id === "candidate") {
    s.alt = t.value;
    draw("#candidate");
    return;
  }
  if (s.page !== "map") return;
  if (["threshold", "approval", "currency"].includes(t.id)) {
    s.cfg.policy ||= {};
    s.cfg.policy[t.id] = t.id === "threshold" ? Number(t.value) : t.value;
    markChanged();
    return;
  }
  const f = s.cfg.sources[s.sheet];
  if (t.id === "worksheet") {
    s.nextSheet = t.value;
    send("changeSheet", { index: s.sheet, sheet: t.value });
    return;
  }
  if (t.id === "discard" || t.id === "quarantine") return;
  if (t.id === "presetFile") {
    const file = t.files?.[0];
    if (!file) return;
    if (file.size > 65536) {
      notice("Preset file exceeds 64 KB.", true);
      t.value = "";
      return;
    }
    file.text().then(
      (text) => send("importPreset", { text }),
      () => notice("Cannot read preset file.", true),
    );
    t.value = "";
    return;
  }
  if (t.dataset.column !== undefined) {
    f.keys[Number(t.dataset.column)] = t.value;
    f.checked = false;
  }
  if (t.id === "uncertain") f.checked = t.checked;
  if (t.id === "locale") f.date = t.value;
  if (["shared", "one_room"].includes(t.id)) s.cfg[t.id] = t.checked;
  markChanged();
  if (t.dataset.column !== undefined)
    draw(`[data-column="${t.dataset.column}"]`);
};
root.onclick = async (e) => {
  const b = e.target.closest("button[data-do]");
  if (!b || s.loading) return;
  const { do: k, value: v, index, role, hotel } = b.dataset;
  s.error = "";
  s.msg = "";
  try {
    if (k.startsWith("lab")) {
      labAction(k, b);
      return;
    }
    if (
      [
        "integrations",
        "hubBack",
        "source",
        "eligible",
        "hubFetch",
        "hubConnect",
        "hubRefresh",
        "hubPractice",
        "practiceBook",
        "hubCustom",
      ].includes(k)
    ) {
      await hubAction(k, b);
      return;
    }
    if (["resume", "multi", "upload"].includes(k)) {
      s.journey = k;
      after("upload");
    }
    if (k === "template") {
      download("rooming-template.csv", d.fields.join(",") + "\r\n");
      return;
    }
    if (k === "read" || k === "readHttp") {
      const http = k === "readHttp";
      const inputs = [
        ...$("#agency").files,
        ...(http ? [] : $("#hotels").files),
      ];
      if (
        !$("#agency").files.length ||
        (!http && !$("#hotels").files.length) ||
        inputs.length > 4
      )
        throw Error("Select one agency list and one to three hotel returns.");
      if (inputs.some((f) => f.size > 2000000))
        throw Error("Choose files smaller than 2 MB.");
      const files = await Promise.all(
        inputs.map(
          (f) =>
            new Promise((ok, no) => {
              const reader = new FileReader();
              reader.onload = () =>
                ok({ name: f.name, body: reader.result.split(",")[1] });
              reader.onerror = () =>
                no(Error("Cannot read the selected file."));
              reader.readAsDataURL(f);
            }),
        ),
      );
      send("load", { mode: "local", files, http });
      return;
    }
    if (k === "selectRole") {
      changeRole(role);
      s.msg = role + " selected. Choose files or resume a review.";
    }
    if (k === "reset" && !d.run) {
      send("reset");
      return;
    }
    if (["reset", "help"].includes(k)) s.modal = k;
    if (k === "help") s.step = 0;
    if (k === "guideNext") s.step++;
    if (k === "guideBack") s.step--;
    if (k === "openStrong") s.modal = "confirmStrong";
    if (k === "doConfirmStrong") {
      send("review", {
        decision: "Confirm strong",
        reason: $("#strongReason")?.value || "",
        reviewer: s.user,
      });
      return;
    }
    if (k === "loadPreset") {
      $("#presetFile")?.click();
      return;
    }
    if (k === "saveCheckpoint") {
      send("saveCheckpoint");
      return;
    }
    if (k === "resumeCheckpoint") {
      const file = $("#checkpointFile")?.files?.[0];
      if (!file) throw Error("Select a saved rooming-checkpoint.json file.");
      if (file.size > 8000000) throw Error("Checkpoint file exceeds 8 MB.");
      const body = await new Promise((ok, no) => {
        const reader = new FileReader();
        reader.onload = () => ok(reader.result.split(",")[1]);
        reader.onerror = () => no(Error("Cannot read checkpoint file."));
        reader.readAsDataURL(file);
      });
      send("resumeCheckpoint", { body });
      return;
    }
    if (k === "restorePair") {
      submit("Restore candidate", b.dataset.hotelId || "");
      return;
    }
    if (k === "dismiss") {
      s.modal = "";
      s.altSearch = "";
    }
    if (k === "confirmReset") {
      send("reset");
      return;
    }
    if (k === "map") {
      s.cfg = structuredClone(d.cfg);
      s.codeText = Object.entries(d.cfg.codes)
        .map(([k, v]) => k + "=" + v)
        .join("\n");
      s.sheet = 0;
      s.valid = false;
      after("map");
    }
    if (k === "sheet") {
      s.sheet = Number(index);
      s.valid = false;
    }
    if (k === "aliases") {
      send("aliases", { aliases: s.aliases || "" });
      return;
    }
    if (k === "preset") {
      const { shared, one_room, codes, sources, policy } = config();
      download(
        "mapping.json",
        JSON.stringify(
          {
            shared,
            one_room,
            codes,
            policy,
            columns: sources.map(({ keys, date }, i) => ({
              keys,
              date,
              schema: d.panel[i].schema,
            })),
          },
          null,
          2,
        ),
      );
      return;
    }
    if (k === "validate" || k === "apply") {
      send(k, {
        config: config(),
        discard: $("#discard")?.checked || false,
        quarantine: $("#quarantine")?.checked || false,
      });
      return;
    }
    if (
      ["queue", "summary", "revision", "pms", "history", "export"].includes(k)
    )
      after(k);
    if (k === "compareRevision") {
      send(k, {
        keys: [...root.querySelectorAll("[data-vcol]")].map((n) => n.value),
        date: $("#revLocale").value,
        local: $("#vLocal").checked,
      });
      return;
    }
    if (k === "promote") {
      send(k, { approved: $("#switch").checked });
      return;
    }
    if (["pmsSend", "pmsStatus"].includes(k)) {
      send(k, {
        keys: [...root.querySelectorAll("[data-pms]:checked")].map(
          (n) => n.value,
        ),
        approved: $("#approve")?.checked,
      });
      return;
    }
    if (k === "uploadRevision") {
      const file = $("#revisionFile")?.files?.[0];
      if (!file) throw Error("Select a revised hotel CSV or XLSX file.");
      if (file.size > 2000000) throw Error("Choose a file smaller than 2 MB.");
      const body = await new Promise((ok, no) => {
        const reader = new FileReader();
        reader.onload = () => ok(reader.result.split(",")[1]);
        reader.onerror = () => no(Error("Cannot read the revised file."));
        reader.readAsDataURL(file);
      });
      send("uploadRevision", {
        name: file.name,
        body,
        date: s.revLocale || "ISO",
      });
      return;
    }
    if (k === "downloadRevision") {
      send("download", { kind: "revision" });
      return;
    }
    if (["pmsHealth", "pullRevision"].includes(k)) {
      send(k);
      return;
    }
    if (k === "cancelMap") after("queue");
    if (k === "backList") s.mobile = false;
    if (k === "workbook" || k === "requests") {
      send("download", { kind: k, hotel });
      return;
    }
    if (k === "undo") {
      submit("Undo");
      return;
    }
    if (k === "pick") {
      choose(b.dataset.key);
      return;
    }
    if (k === "moneyGroup") {
      resetFilters(v);
      s.currency = b.dataset.currency;
      after("queue");
    }
    if (k === "filter" || k === "drill" || k === "clear" || k === "charges") {
      resetFilters(
        k === "charges"
          ? "Charges"
          : k === "drill"
            ? "Needs review"
            : v || "All",
      );
      s.property = hotel || "";
      after("queue");
    }
    if (k === "next" || k === "previous") {
      const list = filtered();
      if (!list.length) return;
      choose(
        list[
          (list.findIndex((x) => x.id === s.id) +
            (k === "next" ? 1 : -1) +
            list.length) %
            list.length
        ].id,
      );
      return;
    }
    if (k === "decide") {
      submit(v);
      return;
    }
    if (k === "alt") {
      s.alt = "";
      s.altSearch = "";
      send("alternatives", { a: s.id });
      return;
    }
    if (k === "manual" || k === "rejectAlt") {
      submit(k === "manual" ? "Confirm link" : "Reject", $("#candidate").value);
      return;
    }
    draw();
    if (
      [
        "queue",
        "summary",
        "history",
        "export",
        "upload",
        "map",
        "drill",
        "charges",
        "backList",
        "cancelMap",
      ].includes(k)
    )
      root.scrollIntoView({ block: "start" });
  } catch (err) {
    notice(err.message, true);
  }
};
s.loading = false;
root.removeAttribute("aria-busy");
s.error = d.error || "";
s.msg = "";
if (d.cfg && (!s.cfg || d.run !== s.run || d.reply.applied)) {
  s.cfg = structuredClone(d.cfg);
  s.sheet = 0;
  s.codeText = Object.entries(d.cfg.codes)
    .map(([k, v]) => k + "=" + v)
    .join("\n");
}
if (d.cfg && !d.run && !s.run && s.page === "upload") {
  after("map");
}
if (d.run && d.run !== s.run) {
  s.run = d.run;
  resetFilters();
  after(s.openMap ? "map" : d.screen);
  s.openMap = false;
  s.notes = {};
  s.valid = false;
}
if (d.reply.labAction === "labRun") {
  s.labFilter = "All";
  s.labIndex = null;
  after("lab");
}
if (d.reply.labAction === "labFeedback")
  s.msg = "Feedback updated for this comparison";
if (d.reply.hubAction === "hubConnect") {
  s.hubProperty = s.hubStart = s.hubEnd = null;
  s.eligibleOnly = false;
  s.msg = "Test source verified";
}
if (d.reply.hubAction === "hubFetch") {
  s.eligibleOnly = false;
  s.msg = "Preview ready";
}
if (d.reply.hubStarted && !d.run) after("map");
if (d.reply.changed != null) {
  const i = d.reply.changed;
  Object.assign(s.cfg.sources[i], {
    sheet: s.nextSheet,
    keys: d.panel[i].suggestions.map((x) => x[0]),
    checked: false,
  });
  s.valid = false;
}
if (d.reply.aliases) {
  s.cfg.sources.forEach((f, i) => {
    f.keys = d.panel[i].suggestions.map((x) => x[0]);
    f.checked = false;
  });
  s.valid = false;
  s.msg = "New suggestions applied. Check each file.";
}
if (d.reply.validated) s.valid = true;
if (d.reply.revisionReady) {
  s.page = "revision";
  s.revFilter = "All";
  s.msg = "Revision Review updated from V2 hotel export.";
}
if (d.reply.pmsDone) s.msg = d.reply.pmsDone;
if (d.reply.v2map) {
  s.page = "revision";
  s.msg = "Check the revised columns before comparing.";
}
if (d.reply.presetApplied && d.cfg) {
  s.cfg = structuredClone(d.cfg);
  s.codeText = Object.entries(d.cfg.codes)
    .map(([k, v]) => k + "=" + v)
    .join("\n");
  s.valid = false;
  s.msg = "Preset loaded. Review mappings, then preview comparison.";
}
if (d.reply.resumed) {
  s.run = d.run;
  s.cfg = d.cfg ? structuredClone(d.cfg) : null;
  resetFilters();
  after(d.screen);
  s.notes = {};
  s.valid = false;
  s.msg = "Checkpoint loaded. Verify decisions before handover.";
}
if (d.reply.saved) {
  s.modal = "";
  delete s.notes[s.id];
  s.msg =
    d.reply.saved === "Confirm link"
      ? "Link confirmed. Check any open differences."
      : d.reply.saved === "Confirm strong"
        ? "Strong suggestions confirmed. Open differences remain in review."
        : d.reply.saved === "Undo"
          ? "Last action undone"
          : d.reply.saved + (d.saved ? " · Saved" : " · Saved in this session");
}
if (d.reply.candidates) {
  s.modal = "alt";
  s.candidates = d.reply.candidates;
}
if (d.download) {
  const f = d.download[s.which ?? 0] || d.download[0];
  s.which = 0;
  download(
    f.name,
    Uint8Array.from(atob(f.body), (c) => c.charCodeAt(0)),
  );
  s.msg = "Download prepared";
}
draw();
if (d.reply.validated) $(".mapfoot")?.scrollIntoView({ block: "end" });
if (root._keyHandler) document.removeEventListener("keydown", root._keyHandler);
root._keyHandler = (e) => {
  if (s.loading || e.ctrlKey || e.metaKey || e.altKey) return;
  const activeEl = e.composedPath?.()[0] || document.activeElement;
  const tagName = activeEl?.tagName;
  const typing =
    tagName === "INPUT" ||
    tagName === "TEXTAREA" ||
    tagName === "SELECT" ||
    activeEl?.isContentEditable;
  if (e.key === "Escape") {
    if (s.modal) {
      s.modal = "";
      s.altSearch = "";
      draw();
    } else if (s.page === "queue" && s.mobile) {
      s.mobile = false;
      draw();
    }
    return;
  }
  if (typing || s.modal || s.page !== "queue" || !d.run) return;
  if (e.key === "/") {
    e.preventDefault();
    $("#search")?.focus();
  } else if (e.key === "j" || e.key === "ArrowDown") {
    const list = filtered();
    if (!list.length) return;
    e.preventDefault();
    choose(list[(list.findIndex((x) => x.id === s.id) + 1) % list.length].id);
  } else if (e.key === "k" || e.key === "ArrowUp") {
    const list = filtered();
    if (!list.length) return;
    e.preventDefault();
    choose(
      list[
        (list.findIndex((x) => x.id === s.id) - 1 + list.length) % list.length
      ].id,
    );
  } else if (e.key === "u" && d.undo) {
    e.preventDefault();
    submit("Undo");
  }
};
document.addEventListener("keydown", root._keyHandler);
