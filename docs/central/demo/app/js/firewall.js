// The one firewall rule Central needs on its own computer, shown on the Network page, in the setup and in the
// firewall guide: the agents' own port (mutual TLS), Domain and Private profiles, local network only. The text is
// the same as pcw_central/guides.py firewall_command (tests/test_features.py compares them).
// Domain and Private: a computer in the school's domain uses the Domain profile, so a Private-only rule
// would never apply there. Public (guest Wi-Fi, a café) stays closed; the demo opens nothing.
import { t } from "./i18n.js";

export const FW_PROFILES = ["Domain", "Private"];
export const AGENT_PORT = 8744;      // the page has its own port, from the settings

// only digits reach the command, whatever is typed in the port field
export function fwPort(port, fallback = 8740) {
  const p = parseInt(String(port).replace(/\D/g, "").slice(0, 5), 10);
  return p >= 1024 && p <= 65535 ? p : fallback;      // the same range the settings accept
}

export function fwLine(port = AGENT_PORT) {
  return `New-NetFirewallRule -DisplayName 'PC Workman Central (agents)' -Direction Inbound -Action Allow -Protocol TCP -LocalPort ${fwPort(port, AGENT_PORT)} -Profile ${FW_PROFILES.join(",")} -RemoteAddress LocalSubnet`;
}

export function fwProfilesHtml() {
  return `<div class="fw-prof" role="list" aria-label="${t("fwProfiles")}">${["Domain", "Private", "Public"].map((p) => {
    const on = FW_PROFILES.includes(p);
    return `<span class="chip fw-${on ? "on" : "off"}" role="listitem" title="${t("fwWhy_" + p)}">${on ? "✓" : "✕"} ${t("fwProf_" + p)}</span>`;
  }).join("")}</div>`;
}
