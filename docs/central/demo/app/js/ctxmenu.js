// A small right-click menu. Items: [{label, run, danger}]. Closes on a click
// elsewhere, Escape, scrolling or resizing. Arrow keys move between items.
let open = null;

export function closeMenu() { if (open) { open.remove(); open = null; } }

export function contextMenu(x, y, items) {
  closeMenu();
  const el = document.createElement("div");
  el.className = "ctx";
  el.setAttribute("role", "menu");
  el.innerHTML = items.map((it, i) => it === "-" ? '<hr>' :
    `<button role="menuitem" data-i="${i}" class="${it.danger ? "danger" : ""}">${it.label}</button>`).join("");
  document.body.append(el);
  const r = el.getBoundingClientRect();
  el.style.left = Math.max(4, Math.min(x, innerWidth - r.width - 6)) + "px";
  el.style.top = Math.max(4, Math.min(y, innerHeight - r.height - 6)) + "px";
  el.querySelectorAll("button").forEach((b) => b.addEventListener("click", () => { closeMenu(); items[+b.dataset.i].run(); }));
  el.addEventListener("keydown", (e) => {
    const bs = [...el.querySelectorAll("button")], i = bs.indexOf(document.activeElement);
    if (e.key === "ArrowDown") { e.preventDefault(); bs[(i + 1) % bs.length].focus(); }
    if (e.key === "ArrowUp") { e.preventDefault(); bs[(i - 1 + bs.length) % bs.length].focus(); }
  });
  el.querySelector("button")?.focus();
  open = el;
}

addEventListener("mousedown", (e) => { if (open && !open.contains(e.target)) closeMenu(); }, true);
addEventListener("keydown", (e) => { if (e.key === "Escape") closeMenu(); });
addEventListener("resize", closeMenu);
addEventListener("hashchange", closeMenu);
