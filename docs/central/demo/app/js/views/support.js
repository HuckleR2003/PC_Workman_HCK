// Contact HCK Labs: priority support. A card, not a screen: one line to write
// in, which grows when clicked; subject and category below it; diagnostic data
// only when ticked, with the exact text shown first. Earlier messages above, as
// a chat. Works while the main window is still locked: "I cannot activate" is
// a reason to write.
//   #/support?cat=licence&subject=...   opens with the fields filled in
// Nothing is sent from here: in the demo and in this prototype the message is
// kept on this computer and the answer is an automatic, simulated one.
import { t } from "../i18n.js";
import { api, store } from "../store.js";
import { I, esc, logo, shell } from "../shell.js";

const SEND = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 12l16-8-6 16-2.5-6.5z"/><path d="M11.5 13.5L20 4"/></svg>';
const MAIL = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3.5 6.5l8.5 7 8.5-7"/></svg>';
const BOOK = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9"><path d="M4 5.5A2.5 2.5 0 016.5 3H20v15H6.5A2.5 2.5 0 004 20.5z"/><path d="M4 20.5A2.5 2.5 0 016.5 18H20v3H6.5"/></svg>';

export function supportView(params) {
  const content = shell("support", "", t("supTitle"));
  let data = null, timer = null, showDiag = false;
  const prefill = { cat: params.get("cat") || "", subject: (params.get("subject") || "").slice(0, 120) };

  content.innerHTML = `<div class="sup">
    <section class="card sup-card" aria-labelledby="supH">
      <header class="sup-h">
        <div class="sup-badge">${I.star}</div>
        <div><h2 id="supH">${t("supTitle")}</h2><p>${t("supSub")} · <span class="mini">${t("supPromise")}</span></p></div>
        <div class="sup-meta" id="supMeta"></div>
      </header>
      <div class="thread" id="thread" aria-live="polite" aria-label="${t("supThread")}"></div>
      <form class="composer" id="composer" novalidate>
        <div class="cbox">
          <label class="sr" for="msg">${t("supMsgLabel")}</label>
          <textarea id="msg" rows="1" maxlength="4000" placeholder="${t("supPh")}"></textarea>
          <button class="send" id="send" type="submit" disabled>${SEND}<span>${t("supSend")}</span></button>
        </div>
        <div class="cmore" id="cmore"><div>
          <div class="crow">
            <div class="field"><label for="subj">${t("supSubject")}</label><input class="input sans small" id="subj" maxlength="120" placeholder="${t("supSubjectPh")}"></div>
            <div class="field"><label for="cat">${t("supCategory")}</label><select class="input sans small" id="cat"></select></div>
          </div>
          <div class="diag">
            <label><input type="checkbox" id="diag"> <b>${t("supDiag")}</b></label>
            <button type="button" class="linkbtn" id="diagShow" aria-expanded="false" aria-controls="diagPre">${t("supDiagShow")}</button>
            <p class="mini">${t("supDiagHint")}</p>
            <pre class="diag-pre" id="diagPre" hidden></pre>
          </div>
          <div class="cfoot"><span class="mini">${t("supKeys")}</span><span class="cerr" id="cErr" role="alert"></span></div>
        </div></div>
      </form>
    </section>
    <aside class="sup-side">
      <div class="card sup-box"><h3>${t("supDirect")}</h3><p class="mail" id="mailAddr"></p>
        <button class="btn" id="mailBtn" type="button">${MAIL}${t("supMailBtn")}</button><p class="mini">${t("supMailHint")}</p></div>
      <div class="card sup-box"><h3>${t("supDocs")}</h3><div class="sup-links" id="links"></div><p class="mini">${t("supDocsHint")}</p></div>
      <div class="card sup-box note" id="supNote"></div>
    </aside></div>`;

  const $ = (id) => document.getElementById(id);
  const form = $("composer"), msg = $("msg");

  // One line until clicked; grows while in use; folds back when left empty.
  form.addEventListener("focusin", () => form.classList.add("open"));
  form.addEventListener("focusout", (e) => { if (!form.contains(e.relatedTarget) && !msg.value.trim() && !$("subj").value.trim()) form.classList.remove("open"); });
  msg.addEventListener("input", () => { $("send").disabled = !msg.value.trim(); $("cErr").textContent = ""; });
  msg.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); send(); }
    if (e.key === "Escape" && !msg.value.trim()) { msg.blur(); form.classList.remove("open"); }
  });
  form.addEventListener("submit", (e) => { e.preventDefault(); send(); });
  $("diagShow").onclick = () => { showDiag = !showDiag; drawDiag(); };
  $("diag").onchange = drawDiag;
  $("mailBtn").onclick = async () => {
    const r = await api("/api/support/mail", fields());
    $("cErr").textContent = r.ok ? t("supMailed") : t("supErr_" + (r.data.error || "empty"));
    if (!r.ok) { form.classList.add("open"); msg.focus(); }
  };

  function fields() {
    return { text: msg.value, subject: $("subj").value, category: $("cat").value, diag: $("diag").checked, diag_token: data?.diag_token || "" };
  }

  async function load() {
    const r = await api("/api/support");
    if (!r.ok) return;
    const first = !data;
    // the preview stays the one the admin is reading; the server attaches that same text
    data = first ? r.data : { ...r.data, diagnostics: data.diagnostics, diag_token: data.diag_token };
    if (first) setup();
    drawThread();
    clearTimeout(timer);
    if (data.pending_reply) timer = setTimeout(load, 1500);
  }

  function setup() {
    $("cat").innerHTML = data.categories.map((c) => `<option value="${c}">${t("cat_" + c)}</option>`).join("");
    $("cat").value = data.categories.includes(prefill.cat) ? prefill.cat : data.default;
    $("subj").value = prefill.subject;
    $("supMeta").innerHTML = `<span class="reply">${t("supReply", { h: data.reply_hours })}</span>${data.demo ? `<span class="demo-pill">${t("demoLabel")}</span>` : ""}`;
    $("mailAddr").textContent = data.contact_email;
    $("links").innerHTML = data.external.map((k) => `<button type="button" class="sup-link" data-ext="${k}">${BOOK}<span><b>${t("ext_" + k)}</b><small>${t("extAddr_" + k)}</small></span></button>`).join("");
    document.querySelectorAll("[data-ext]").forEach((b) => (b.onclick = () => api("/api/ui/external", { target: b.dataset.ext })));
    $("supNote").innerHTML = `<h3>${t(data.demo ? "supNoteDemoT" : "supNoteProtoT")}</h3><p class="mini">${t(data.demo ? "supNoteDemo" : "supNoteProto")}</p>`;
    if (prefill.cat || prefill.subject) form.classList.add("open");
    drawDiag();
  }

  function drawDiag() {
    const pre = $("diagPre");
    pre.hidden = !showDiag;
    $("diagShow").textContent = showDiag ? t("supDiagHide") : t("supDiagShow");
    $("diagShow").setAttribute("aria-expanded", showDiag);
    if (data) pre.textContent = JSON.stringify(data.diagnostics, null, 2);
    form.classList.toggle("diag-on", $("diag").checked);
  }

  function drawThread() {
    const el = $("thread");
    const replies = new Map(data.thread.filter((m) => m.from === "hcklabs").map((m) => [m.reply_to, m]));
    const time = (s) => new Date(s * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
    const day = (s) => new Date(s * 1000).toLocaleDateString();
    let lastDay = "";
    el.innerHTML = (data.thread.length ? data.thread.map((m) => {
      const d = day(m.at), sep = d !== lastDay ? `<div class="tday">${d}</div>` : "";
      lastDay = d;
      if (m.from === "hcklabs") {
        return `${sep}<div class="msg them"><div class="av">${logo(26)}</div><div class="bub"><div class="who">HCK Labs <span class="auto">${t("supAuto")}</span></div>
          <p>${t("auto_common")}</p><p>${t("auto_" + m.category)}</p><div class="meta"><time>${time(m.at)}</time></div></div></div>`;
      }
      const rep = replies.get(m.id);
      const status = rep ? `<span class="st ok">${t(rep.auto ? "supAutoReplied" : "supReplied")}</span>` : `<span class="st">${t("supKept")}</span>`;
      return `${sep}<div class="msg me"><div class="bub">${m.subject ? `<b class="subj">${esc(m.subject)}</b>` : ""}<p>${esc(m.text).replace(/\n/g, "<br>")}</p>
        <div class="meta"><span class="catc">${t("cat_" + m.category)}</span>${m.diagnostics ? `<span class="catc">${t("supWithDiag")}</span>` : ""}<time>${time(m.at)}</time>${status}</div></div>
        <p class="kept">${t(m.kept === "demo" ? "supKeptDemo" : "supKeptProto")}</p></div>`;
    }).join("") : `<div class="tempty">${logo(40)}<b>${t("supEmptyT")}</b><p>${t("supEmpty")}</p></div>`)
      + (data.pending_reply ? `<div class="msg them wait"><div class="av">${logo(26)}</div><div class="bub"><span class="dots"><i></i><i></i><i></i></span> ${t("supWaiting")}</div></div>` : "");
    el.scrollTop = el.scrollHeight;
  }

  async function send() {
    if (!msg.value.trim()) { $("cErr").textContent = t("supErr_empty"); msg.focus(); return; }
    $("send").disabled = true;
    const r = await api("/api/support/send", fields());
    if (!r.ok || !r.data.ok) {
      $("cErr").textContent = t("supErr_" + (r.data.error || "net"));
      $("send").disabled = false;
      return;
    }
    msg.value = ""; $("subj").value = ""; $("diag").checked = false; showDiag = false;
    $("cat").value = data.default;
    data = { ...data, thread: r.data.thread, pending_reply: r.data.pending_reply };
    drawDiag(); drawThread();
    msg.focus();
    clearTimeout(timer);
    timer = setTimeout(load, 1500);
  }

  load();
  return () => clearTimeout(timer);
}
