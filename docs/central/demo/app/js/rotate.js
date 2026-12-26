// A rotation on a timer, shared by the dashboard slideshow (its tabs one after another) and the wall
// display (one room at a time). It draws its own thin progress bar and pauses while the pointer rests
// on the page or the tab is hidden, so nobody loses what they were reading.
export const SLIDE_SECONDS = [10, 20, 30, 60];

// host: where the progress bar goes; next(): show the following item; seconds: time per item
export function rotator({ host, seconds, next, onState }) {
  const bar = document.createElement("div");
  bar.className = "rot-bar";
  bar.innerHTML = "<i></i>";
  host?.appendChild(bar);
  let left = seconds * 10, paused = false, hold = false;
  const paint = () => { bar.firstElementChild.style.width = `${100 - (left / (seconds * 10)) * 100}%`; bar.classList.toggle("paused", paused || hold); };
  const timer = setInterval(() => {
    if (paused || hold || document.hidden) return;
    left -= 1;
    if (left <= 0) { left = seconds * 10; next(); }
    paint();
  }, 100);
  paint();
  return {
    pause(p) { if (paused !== p) { paused = p; paint(); onState?.(p); } },
    hover(h) { hold = h; paint(); },
    restart() { left = seconds * 10; paint(); },
    stop() { clearInterval(timer); bar.remove(); },
  };
}
