// Times in plain words: "12 min", "2 d 4 h", "Fri 15:12". Presentation only.
import { lang, t } from "./i18n.js";

export function dur(sec) {
  sec = Math.max(0, Math.round(sec));
  if (sec < 60) return t("dur_s", { n: sec });
  const m = Math.round(sec / 60);
  if (m < 60) return t("dur_m", { n: m });
  const h = Math.floor(m / 60);
  if (h < 10 && m % 60) return t("dur_h", { n: h, m: m % 60 });
  if (h < 48) return t("dur_hh", { n: h });
  return t("dur_d", { n: Math.floor(h / 24), h: h % 24 });
}

const loc = () => (lang() === "pl" ? "pl-PL" : "en-GB");
// "15:12" today, "Fri 15:12" this week, "19 Dec 15:12" further away
export function when(ts) {
  if (!ts) return "";
  const d = new Date(ts * 1000), now = new Date();
  const time = d.toLocaleTimeString(loc(), { hour: "2-digit", minute: "2-digit" });
  if (d.toDateString() === now.toDateString()) return time;
  const days = Math.abs(now - d) / 864e5;
  if (days < 6) return d.toLocaleDateString(loc(), { weekday: "short" }) + " " + time;
  return d.toLocaleDateString(loc(), { day: "numeric", month: "short" }) + " " + time;
}

// Snooze and maintenance presets, as wall clock times
export function presets() {
  const now = new Date();
  const at8 = (addDays) => { const d = new Date(now); d.setDate(d.getDate() + addDays); d.setHours(8, 0, 0, 0); return d.getTime() / 1000; };
  const toWeekday = (wd) => { let n = (wd - now.getDay() + 7) % 7; if (n === 0) n = 7; return at8(n); };
  return [
    { id: "1h", label: t("in1h"), at: now.getTime() / 1000 + 3600 },
    { id: "tomorrow", label: t("tomorrow8"), at: at8(1) },
    { id: "friday", label: t("friday8"), at: toWeekday(5) },
    { id: "monday", label: t("monday8"), at: toWeekday(1) },
  ];
}

// <input type="datetime-local"> value <-> seconds
export const toLocalInput = (ts) => { const d = new Date(ts * 1000); d.setMinutes(d.getMinutes() - d.getTimezoneOffset()); return d.toISOString().slice(0, 16); };
export const fromLocalInput = (v) => (v ? new Date(v).getTime() / 1000 : NaN);
