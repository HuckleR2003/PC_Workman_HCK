// The widget picker: categories and search on the left, widget types in the middle, settings and a live
// preview on the right. The same dialog edits an existing widget's settings (without the type list).
import { roomName, t } from "./i18n.js";
import { openFocus, closeFocus } from "./focus.js";
import { onFleet, store } from "./store.js";
import { esc } from "./shell.js";
import { autoTitle, makeItem } from "./widgets.js";

// Ready-made widgets: a type with settings that answer one question. Shown first.
export const RECIPES = [
  { id: "hottest", type: "gauge", cfg: { metric: "cpu_temp", source: "dash", agg: "max", warn: 75, crit: 85 } },
  { id: "avgcpu", type: "number", cfg: { metric: "cpu", source: "dash", agg: "avg", warn: 70, crit: 90 } },
  { id: "busycount", type: "number", cfg: { metric: "cpu", source: "dash", agg: "over", warn: 80 } },
  { id: "diskfull", type: "topn", cfg: { metric: "disk", source: "dash", n: 5, order: "desc", warn: 80, crit: 90 } },
  { id: "diskdays", type: "topn", cfg: { metric: "disk_days", source: "dash", n: 5, order: "asc", warn: 30, crit: 7 } },
  { id: "cpu24", type: "line", cfg: { metric: "cpu", source: "dash", range: "24h", agg: "avg", area: true, warn: 80 } },
  { id: "roomtemp", type: "bar", cfg: { metric: "cpu_temp", source: "dash", agg: "max", by: "room", warn: 75, crit: 85 } },
  { id: "worstscore", type: "topn", cfg: { metric: "score", source: "dash", n: 5, order: "asc", warn: 70, crit: 50 } },
  { id: "roommap", type: "map", cfg: { room: "" } },
  { id: "note", type: "text", cfg: { text: "", size: "m" } },
];

const ICONS = {
  number: '<path d="M5 17V7l-2 2M10 8a2 2 0 114 0c0 2-4 3-4 9h4M17 7h4l-3 4a3 3 0 11-1 5"/>',
  gauge: '<path d="M4 17a8 8 0 1116 0"/><path d="M12 17l4-5"/>',
  line: '<path d="M3 17l5-6 4 3 5-7 4 4"/>',
  bar: '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
  topn: '<path d="M4 6h10M4 12h14M4 18h7"/>',
  table: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 10h18M9 4v16"/>',
  honeycomb: '<path d="M7 4l4 2v4l-4 2-4-2V6zM17 4l4 2v4l-4 2-4-2V6zM12 12l4 2v4l-4 2-4-2v-4z"/>',
  status: '<circle cx="12" cy="12" r="8"/><path d="M12 4a8 8 0 018 8h-8z"/>',
  quality: '<path d="M12 3l3 6 6 1-4.5 4 1 6-5.5-3-5.5 3 1-6L3 10l6-1z"/>',
  problems: '<path d="M12 4l9 16H3z"/><path d="M12 10v4M12 17v.5"/>',
  map: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7 8h2M11 8h2M15 8h2M7 12h2M11 12h2M15 12h2M7 16h2"/>',
  text: '<path d="M5 6h14M5 10h14M5 14h9M5 18h11"/>',
  clock: '<circle cx="12" cy="12" r="8"/><path d="M12 8v4l3 2"/>',
  trend: '<path d="M3 17l6-6 4 4 8-8"/><path d="M15 7h6v6"/>',
  cpu: '<rect x="6" y="6" width="12" height="12" rx="2"/><path d="M9 2v4M15 2v4M9 18v4M15 18v4M2 9h4M2 15h4M18 9h4M18 15h4"/>',
  gpu: '<rect x="2" y="7" width="20" height="10" rx="2"/><circle cx="9" cy="12" r="2.5"/><circle cx="16" cy="12" r="2.5"/>',
  ram: '<rect x="3" y="7" width="18" height="9" rx="1"/><path d="M7 16v3M11 16v3M15 16v3M7 10v3M11 10v3M15 10v3"/>',
  temp: '<path d="M10 4a2 2 0 014 0v9.5a4 4 0 11-4 0z"/>',
  uptime: '<path d="M12 7v5l3 3"/><path d="M3 12a9 9 0 109-9"/><path d="M3 4v4h4"/>',
};
export const typeIcon = (ty) => `<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${ICONS[ty] || ICONS.text}</svg>`;

export const newId = () => Array.from(crypto.getRandomValues(new Uint8Array(3)), (b) => b.toString(16).padStart(2, "0")).join("");

// opts: { def, vars(), item (to edit), at {x,y} (where to add), onDone(item) }
export function openPicker(opts) {
  const kit = store.dashboards.kit;
  const editing = !!opts.item;
  const pre = !opts.item && RECIPES.find((r) => r.id === opts.pick);
  let cat = "recipes", query = "", chosen = pre ? { key: "r:" + pre.id, type: pre.type, cfg: { ...pre.cfg }, title: "", w: kit.types[pre.type].w, h: kit.types[pre.type].h } : editing ? { type: opts.item.type, cfg: { ...opts.item.cfg }, title: opts.item.title || "", w: opts.item.w, h: opts.item.h } : null;
  let preview = null, err = "";

  openFocus({
    title: t(editing ? "pkEditTitle" : "pkTitle"),
    sub: editing ? autoTitle(opts.item, opts.def) : t("pkSub"),
    wide: true,
    mount(body) {
      // the preview follows the fleet while the window is open (it may open before the first data arrives)
      let off = null;
      off = onFleet((f) => { if (!body.isConnected) { off?.(); return; } preview?.update(f); });
      body.innerHTML = `<div class="pk ${editing ? "pk-edit" : ""}">
        ${editing ? "" : `<div class="pk-l"><label class="pk-q"><span class="sr">${t("pkSearch")}</span><input id="pkQ" type="search" placeholder="${t("pkSearch")}" autocomplete="off"></label>
          <nav class="pk-cats" id="pkCats" aria-label="${t("pkCats")}"></nav></div>
        <div class="pk-m"><div class="pk-list" id="pkList" role="listbox" aria-label="${t("pkTypes")}"></div></div>`}
        <div class="pk-r" id="pkR"></div></div>`;
      const draw = () => {
        if (!editing) { drawCats(); drawList(); }
        drawRight();
      };
      function drawCats() {
        const cats = ["recipes", "all", ...kit.categories];
        body.querySelector("#pkCats").innerHTML = cats.map((c) => `<button type="button" data-c="${c}" class="${c === cat && !query ? "on" : ""}" aria-pressed="${c === cat && !query}">${t("pkCat_" + c)}</button>`).join("");
        body.querySelectorAll("#pkCats [data-c]").forEach((b) => (b.onclick = () => { cat = b.dataset.c; query = ""; body.querySelector("#pkQ").value = ""; draw(); }));
      }
      function entries() {
        const all = [...RECIPES.map((r) => ({ key: "r:" + r.id, type: r.type, cfg: r.cfg, name: t("rc_" + r.id), desc: t("rc_" + r.id + "_d"), recipe: true })),
          ...Object.keys(kit.types).map((ty) => ({ key: "t:" + ty, type: ty, cfg: kit.types[ty].defaults || {}, name: t("w_" + ty), desc: t("wd_" + ty) }))];
        if (query) {
          const q = query.toLowerCase();
          return all.filter((e) => (e.name + " " + e.desc + " " + t("pkCat_" + kit.types[e.type].cat)).toLowerCase().includes(q));
        }
        if (cat === "recipes") return all.filter((e) => e.recipe);
        if (cat === "all") return all.filter((e) => !e.recipe);
        return all.filter((e) => !e.recipe && kit.types[e.type].cat === cat);
      }
      function drawList() {
        const es = entries(), el = body.querySelector("#pkList");
        el.innerHTML = es.length ? es.map((e) => `<button type="button" role="option" class="pk-it ${chosen?.key === e.key ? "on" : ""}" aria-selected="${chosen?.key === e.key}" data-k="${e.key}">
            <span class="pk-ic">${typeIcon(e.type)}</span><span>${e.recipe ? `<em class="pk-tag">${t("w_" + e.type)}</em>` : ""}<b>${esc(e.name)}</b><small>${esc(e.desc)}</small></span></button>`).join("")
          : `<p class="empty">${t("pkNothing", { q: esc(query) })}</p>`;
        el.querySelectorAll("[data-k]").forEach((b) => (b.onclick = () => {
          const e = es.find((x) => x.key === b.dataset.k);
          const ty = kit.types[e.type];
          chosen = { key: e.key, type: e.type, cfg: { ...e.cfg }, title: "", w: ty.w, h: ty.h };
          err = "";
          draw();
          body.querySelector("#pkR [data-f]")?.focus();
        }));
      }
      function drawRight() {
        const r = body.querySelector("#pkR");
        preview?.destroy();
        preview = null;
        if (!chosen) { r.innerHTML = `<div class="pk-none"><p>${t("pkPick")}</p><p class="mini">${t("pkPickHint")}</p></div>`; return; }
        const keys = kit.types[chosen.type].cfg;
        r.innerHTML = `<h3>${typeIcon(chosen.type)} ${t("w_" + chosen.type)}</h3>
          <div class="pk-form">${field("title", t("pkFTitle"), `<input data-f="title" maxlength="60" value="${esc(chosen.title)}" placeholder="${esc(autoTitle({ type: chosen.type, cfg: chosen.cfg }, opts.def))}">`)}
          ${keys.map((k) => control(k, chosen)).join("")}</div>
          <p class="pk-err" role="alert">${esc(err)}</p>
          <div class="pk-prev"><span class="mini">${t("pkPreview")}</span><div class="db-grid gl pk-pg" id="pkPrev"></div></div>
          <div class="pk-act"><button type="button" class="btn primary" id="pkOk">${t(editing ? "pkSave" : "pkAdd")}</button>
            <button type="button" class="btn ghost" id="pkNo">${t("bCancel")}</button></div>`;
        r.querySelectorAll("[data-f]").forEach((inp) => {
          const ev = inp.tagName === "SELECT" || inp.type === "checkbox" ? "change" : "input";
          inp.addEventListener(ev, () => { read(inp); refreshPreview(); });
        });
        r.querySelectorAll("[data-sw]").forEach((b) => (b.onclick = () => {
          chosen.cfg.color = b.dataset.sw;
          r.querySelectorAll("[data-sw]").forEach((x) => x.setAttribute("aria-pressed", x === b));
          refreshPreview();
        }));
        r.querySelector("#pkOk").onclick = finish;
        r.querySelector("#pkNo").onclick = () => closeFocus();
        refreshPreview();
      }
      function read(inp) {
        const k = inp.dataset.f;
        let v = inp.type === "checkbox" ? inp.checked : inp.value;
        if (k === "title") { chosen.title = v; return; }
        if (["warn", "crit", "n"].includes(k)) v = v === "" ? null : Number(v);
        if (v === null || v === "") delete chosen.cfg[k];
        else chosen.cfg[k] = v;
      }
      function check() {
        const c = chosen.cfg;
        const low = (kit.lower_worse || ["score"]).includes(c.metric);
        if (c.warn != null && c.crit != null && !low && c.crit < c.warn) return t("pkErrOrder");
        if (c.warn != null && c.crit != null && low && c.crit > c.warn) return t("pkErrOrderScore");
        if (chosen.type === "line" && c.range === "live" && !kit.series_metrics.includes(c.metric)) return "";
        return "";
      }
      function refreshPreview() {
        err = check();
        body.querySelector(".pk-err").textContent = err;
        body.querySelector("#pkOk").disabled = !!err;
        const box = body.querySelector("#pkPrev");
        preview?.destroy();
        const it = { id: "pkprev", type: chosen.type, x: 0, y: 0, w: Math.min(chosen.w, 12), h: chosen.h, title: chosen.title, cfg: { ...chosen.cfg } };
        preview = makeItem(it, opts.def, { vars: opts.vars });
        preview.el.style.gridColumn = "1 / -1";
        preview.el.style.gridRow = `1 / span ${it.h}`;
        preview.el.querySelector(".w-exp")?.remove();
        box.style.setProperty("--pkw", Math.max(it.w, 4));
        box.replaceChildren(preview.el);
        if (store.fleet) preview.update(store.fleet, true);
      }
      function finish() {
        if (err) return;
        const ty = kit.types[chosen.type];
        const item = editing
          ? { ...opts.item, title: chosen.title.trim(), cfg: { ...chosen.cfg } }
          : { id: newId(), type: chosen.type, x: opts.at?.x ?? 0, y: opts.at?.y ?? 0, w: ty.w, h: ty.h, title: chosen.title.trim(), locked: false, cfg: { ...chosen.cfg } };
        closeFocus();
        opts.onDone(item, !opts.at && !editing);
      }
      if (!editing) {
        body.querySelector("#pkQ").addEventListener("input", (e) => { query = e.target.value.trim(); drawCats(); drawList(); });
        setTimeout(() => body.querySelector("#pkQ")?.focus(), 0);
      }
      draw();
      return () => preview?.destroy();
    },
  });

  function field(k, label, html, hint = "") {
    return `<label class="pk-f pk-f-${k}"><span>${label}</span>${html}${hint ? `<small>${hint}</small>` : ""}</label>`;
  }
  function opt(v, label, cur) { return `<option value="${esc(v)}" ${String(cur ?? "") === String(v) ? "selected" : ""}>${esc(label)}</option>`; }
  function control(k, ch) {
    const c = ch.cfg, f = store.fleet;
    const rooms = f ? [...new Set(f.machines.map((m) => m.room))].filter(Boolean).sort() : [];
    const tags = f ? [...new Set(f.machines.flatMap((m) => m.tags))].sort() : [];
    const pcs = f ? f.machines.map((m) => m.name).sort() : [];
    switch (k) {
      case "metric":
        return field(k, t("pkFMetric"), `<select data-f="metric">${kit.metrics.filter((m) => ch.type !== "line" || kit.series_metrics.includes(m)).map((m) => opt(m, t("met_" + m), c.metric)).join("")}</select>`);
      case "source":
        return field(k, t("pkFSource"), `<select data-f="source">${opt("dash", t("srcDashLong"), c.source || "dash")}
          <optgroup label="${t("sel_rooms")}">${rooms.map((r) => opt("room:" + r, roomName(r), c.source)).join("")}</optgroup>
          <optgroup label="${t("sel_tags")}">${tags.map((x) => opt("tag:" + x, t("tag_" + x), c.source)).join("")}</optgroup>
          <optgroup label="PC">${pcs.map((x) => opt("pc:" + x, x, c.source)).join("")}</optgroup></select>`, t("pkFSourceHint"));
      case "range":
        return field(k, t("pkFRange"), `<select data-f="range">${opt("dash", t("rngDash"), c.range || "dash")}${kit.ranges.map((r) => opt(r, t("rngL_" + r), c.range)).join("")}</select>`);
      case "agg":
        return field(k, t("pkFAgg"), `<select data-f="agg">${kit.aggs.filter((a) => ch.type !== "line" || a !== "over").map((a) => opt(a, t("agg_" + a), c.agg || "avg")).join("")}</select>`);
      case "warn":
        return field(k, t("pkFWarn"), `<input data-f="warn" type="number" step="1" value="${c.warn ?? ""}" placeholder="·">`, c.agg === "over" ? t("pkFWarnOver") : "");
      case "crit":
        return c.agg === "over" ? "" : field(k, t("pkFCrit"), `<input data-f="crit" type="number" step="1" value="${c.crit ?? ""}" placeholder="·">`);
      case "color":
        return `<div class="pk-f pk-f-color"><span>${t("pkFColor")}</span><div class="pk-sw" role="group" aria-label="${t("pkFColor")}">${kit.colours.map((x) => `<button type="button" data-sw="${x}" class="sw-${x}" aria-pressed="${(c.color || "auto") === x}" title="${t("col_" + x)}"><span class="sr">${t("col_" + x)}</span></button>`).join("")}</div></div>`;
      case "refresh":
        return field(k, t("pkFRefresh"), `<select data-f="refresh">${kit.refresh.map((r) => opt(r, t("rf_" + r), c.refresh || "live")).join("")}</select>`);
      case "empty":
        return field(k, t("pkFEmpty"), `<input data-f="empty" maxlength="80" value="${esc(c.empty || "")}" placeholder="${esc(t("wEmptyNone"))}">`);
      case "n":
        return field(k, t("pkFN"), `<input data-f="n" type="number" min="1" max="20" value="${c.n ?? 5}">`);
      case "order":
        return field(k, t("pkFOrder"), `<select data-f="order">${opt("desc", t("ord_desc"), c.order || "desc")}${opt("asc", t("ord_asc"), c.order)}</select>`);
      case "by":
        return field(k, t("pkFBy"), `<select data-f="by">${kit.by.map((b) => opt(b, t("by_" + b), c.by || "room")).join("")}</select>`);
      case "list":
        return `<label class="pk-f pk-chk"><input data-f="list" type="checkbox" ${c.list !== false ? "checked" : ""}><span>${t("pkFList")}</span></label>`;
      case "area":
        return `<label class="pk-f pk-chk"><input data-f="area" type="checkbox" ${c.area !== false ? "checked" : ""}><span>${t("pkFArea")}</span></label>`;
      case "room":
        return field(k, t("pkFRoom"), `<select data-f="room">${opt("", t("rngDashRoom"), c.room || "")}${rooms.map((r) => opt(r, roomName(r), c.room)).join("")}</select>`);
      case "text":
        return field(k, t("pkFText"), `<textarea data-f="text" rows="5" maxlength="600" placeholder="${esc(t("pkFTextPh"))}">${esc(c.text || "")}</textarea>`, t("pkFTextHint"));
      case "size":
        return field(k, t("pkFSize"), `<select data-f="size">${["s", "m", "l"].map((x) => opt(x, t("tsz_" + x), c.size || "m")).join("")}</select>`);
      case "seconds":
        return `<label class="pk-f pk-chk"><input data-f="seconds" type="checkbox" ${c.seconds ? "checked" : ""}><span>${t("pkFSeconds")}</span></label>`;
      case "date":
        return `<label class="pk-f pk-chk"><input data-f="date" type="checkbox" ${c.date !== false ? "checked" : ""}><span>${t("pkFDate")}</span></label>`;
      default:
        return "";
    }
  }
}
