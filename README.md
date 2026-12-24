# PC Workman HCK

> **Your PC finally has someone who speaks its language.**

[![Get it from the Microsoft Store](https://img.shields.io/badge/Microsoft%20Store-Available-0067b8?style=flat-square&logo=microsoft&logoColor=white)](https://apps.microsoft.com/detail/9PGW6WS2N50V)
![Version](https://img.shields.io/badge/Version-2.0.0-7c3aed?style=flat-square)
![Status](https://img.shields.io/badge/Status-Active%20Development-10b981?style=flat-square)
![Python](https://img.shields.io/badge/Python-3.13+-3b82f6?style=flat-square)
![License](https://img.shields.io/badge/License-GPL--3.0-64748b?style=flat-square)
![Platform](https://img.shields.io/badge/Platform-Windows%2010%2B-0ea5e9?style=flat-square)
[![Sigstore signed](https://img.shields.io/badge/Sigstore-signed-2a1e71?style=flat-square)](https://github.com/HuckleR2003/PC_Workman_HCK/releases/tag/v2.0.0)
[![VirusTotal report](https://img.shields.io/badge/VirusTotal-report%20(v2.0.0)-16a34a?style=flat-square)](https://www.virustotal.com/gui/file/d7279de3c0355919f4aed9834adf3e5022f9a4016f0395e4d55536004e86088a)
[![CodeQL](https://github.com/HuckleR2003/PC_Workman_HCK/actions/workflows/codeql.yml/badge.svg)](https://github.com/HuckleR2003/PC_Workman_HCK/actions/workflows/codeql.yml)
[![OpenSSF Best Practices](https://www.bestpractices.dev/projects/11812/badge)](https://www.bestpractices.dev/projects/11812)

### After 12 months of work: on the Microsoft Store. Just click **Install**.

[<img alt="Get it from Microsoft" src="https://get.microsoft.com/images/en-us%20dark.svg" width="200" />](https://apps.microsoft.com/detail/9PGW6WS2N50V)

On the Microsoft Store since v1.8.0. The Store has v1.9.8 right now; the 2.x line follows after certification.

**[Or download the latest release (v2.0.0)](https://github.com/HuckleR2003/PC_Workman_HCK/releases)**, one ZIP, no installer, no account.

**[pcworkman.dev](https://pcworkman.dev)** - website, [guides](https://pcworkman.dev/guides/), and the build-in-public [blog](https://pcworkman.dev/blog/) (Monday / Wednesday / Friday).

---

Most monitoring tools give you numbers. PC Workman gives you **answers**.

Ask *"why is my PC slow right now?"*, and get a real explanation, not just a percentage.  
Ask *"is cs2.exe a virus?"*, get an instant process identity check.  
Ask *"is my GPU fully used in games?"*, get a yes or a no, from the games you played.

**335 kinds of question answered in English and Polish. The assistant runs 100% on your machine, no API key, no cloud LLM. Just your PC talking to you.**

It learns *your* machine: 82°C is normal while you game but critical at idle, judged against your own history, not a generic 85°C line. Drop an in-game overlay that shows only what you choose, hit ⤢ for a full-screen control center, and watch the Learning Center fill up as it gets to know your hardware. Built by one person, in public, on real hardware.

---

## See it

| | |
|---|---|
| <img alt="My PC: the whole computer on one screen, every place with a line that is true now" src="docs/assets/images/features/my-pc/my-pc-en-1104.webp" width="440"> | <img alt="Step-by-step guides: the program has already checked half of the steps" src="docs/assets/images/features/guides/guides-en-1104.webp" width="440"> |
| <img alt="Benchmark: this PC against its own earlier results" src="docs/assets/images/features/benchmark/benchmark-en-1104.webp" width="440"> | <img alt="hck_GPT stays on the subject: RAM of Opera, what about Discord, why, can I close it" src="docs/assets/images/features/hck-gpt/thread-en-1079.webp" width="440"> |

Real screens of 2.0.0, with data from the author's own PC.

---

## What makes it different

| Traditional tools | PC Workman HCK |
|---|---|
| `CPU: 87%` | *"CPU at 87% - Chrome and Electron processes, consider closing Discord"* |
| Static charts | Pan/zoom charts: click any point, see pinned tooltip with baseline context |
| Dumb thresholds | Learns your hardware's normal temperatures per workload - gaming vs idle |
| Voltage: raw numbers | SPC control limits - flags deviations, not just ATX spec crossings |
| No context | Remembers patterns, compares today vs your 7-day average |
| Manual checks | Proactive alerts: voltage anomaly? temperature spike? process appeared? Auto-pushed |
| English only | Polish + English, auto-detected per message |

---
## Quick Start

### Windows Users (Easiest)
```
1. Download PC_Workman_HCK_2.0.0.zip from Releases
2. Extract the folder anywhere
3. Run "PC Workman HCK.exe" and you are done.
   (keep the _internal folder next to it - that's the runtime)
```

**Updating from an older ZIP?** Your history lives next to the program. Close PC Workman, copy the `data` and `settings` folders from the old folder into the new one, then start it. The Microsoft Store version updates in place.

If it does not start, `data/logs/startup.log` next to the exe says why. Settings > General > "Show diagnostic console at startup" shows the same log in a window while the program loads; `"PC Workman HCK.exe" --console` opens a plain console instead.

**[Get Latest Release](https://github.com/HuckleR2003/PC_Workman_HCK/releases)**

### Developers
```bash
git clone https://github.com/HuckleR2003/PC_Workman_HCK.git
cd PC_Workman_HCK
pip install -r requirements.txt
python startup.py
```

Full setup guide: **[GETTING_STARTED.md](./GETTING_STARTED.md)**

## Features

- **It says why.** Why the PC turned off, what held a game back, what changed since yesterday, each with how sure it is.
- **A way back from every change.** Startup entries, services, power plans and TURBO are written down before they change, and one place takes them back, also after a crash or a power cut.
- **My PC on one screen:** thirteen places in colour, each with a line that is true now.
- **hck_GPT, an offline assistant:** 335 kinds of question in English and Polish, answered from your own recorded history. No API key, no cloud LLM.
- **Learns your machine:** normal temperatures per workload (idle, light, heavy, gaming) from your own history, not a generic limit.
- **Step-by-step guides:** 76 steps for memory, processor, graphics card, drive and XMP; the program checks 56 of them by itself.
- **Benchmark:** this PC against its own earlier results, with what changed in between.
- **Startup, services, cleanup:** every startup source, a services configurator, 28 cleanup places with every file shown first and the registry never touched.
- **Games:** an in-game overlay that shows only what you choose, and per-game history of what held each game back.
- **Offline libraries:** 1,834 programs, 1,300 games, 593 hardware parts for upgrade checks.

Every feature with screenshots: **[pcworkman.dev/features](https://pcworkman.dev/features/)**

<details>
<summary><b>Every feature in detail</b> (long list, with the files that do the work)</summary>

### Core Monitoring
- Real-time CPU, GPU, RAM tracking
- Network bandwidth per-application
- Process identification and labeling
- Temperature monitoring with trends
- Historical data logging (daily, weekly, monthly)

### Maximized View Mode *(redesigned in 1.7.9)*
- One click (⤢) turns the compact 1160×575 dashboard into a full-screen control center
- Symmetric layout: TOP 8 user processes left, TOP 8 system processes right, chart hub in the middle
- Hardware cards grow into mini-charts with the component name drawn inside the chart corner
- hck_GPT chat scales with the window: +12% default height, +35% in chat-Maximize
- Gaming-HUD chart tooltip: hover to inspect any bar at 72% opacity, click to pin, the pin follows the live buffer and its age keeps ticking

### Upgrade Readiness *(new in 1.8.5)*
- Type a planned purchase ("i5 11400F", "RTX 4070", "DDR5 6000") and get a clear verdict: fits, fits after a BIOS update, or wrong socket with what a swap costs you (board, RAM, cooler mount)
- 593-part offline hardware library: 345 CPUs, 175 GPUs, 73 chipsets, plus 342 motherboards, with per-generation support - it knows the traps (B460 cannot run 11th gen, LGA1151 v1 vs v2, B550 blocks Ryzen 1000/2000)
- Quick-pick suggestions filtered to what YOUR chipset actually runs; entry buttons at each part in My PC > Components
- Ask it in chat too: "will a 5800X3D work on my board?", "what RAM fits?" - and the Optimization Center's Upgrade Advisor reads your own 14-day load history to say what is worth buying first

### Fan Dashboard *(rebuilt in 1.8.5)*
- Curve chart with a heat gradient that brightens to red as you raise values, dual % / RPM axes, monotonic drag-safe points and a live temperature marker
- The APPLY rule: chart and sliders are a draft (cards preview in amber); Apply saves the plan and re-locks the chart behind a hover padlock
- The curve is a plan. Driving one case fan is an experimental option in 2.0.0: off by default, with a floor and a temperature limit, and not tried on every motherboard yet. Otherwise the BIOS or the vendor tool sets the speed
- Fan speeds are measured values only, read from LibreHardwareMonitor or OpenHardwareMonitor when one is running with its web server on. Without one, the fan pages say so instead of showing numbers
- hck_GPT [AI] button on the chart: a temperature health check from your learned history, then the learned "hck_GPT - AI" profile chat can apply for you

### Intelligence (hck_GPT)
- **335 kinds of question** across hardware, diagnostics, performance, history, optimization, security, gaming, battery, upgrades, privacy and small talk; in 1.9.0 the 63-question library (193 phrasings) and 73 questions from a real session are answered
- **Optimization guide**: 6 steps with before/after measurements, a CPU/GPU/RAM check and a driver-age check at the end; one click from the chat
- **Reads the recorded history**: busiest moments, sleep, games played, today vs yesterday, restarts and blue screens from the Windows event log
- **Hybrid Engine**: rule-based responses for known intents, an optional local Ollama model for open-ended questions, no API key needed (anonymous app telemetry is described in Settings and can be turned off)
- **Bilingual**: Polish and English, auto-detected per message
- **Session memory**: conversation context, CPU/RAM trend buffers, cross-response data store
- **Proactive monitor with DeepMonitor integration**: background daemon watches CPU/GPU temps, RAM, throttle, disk on all drives; pushes alerts automatically; banner shows live temps
- **Conversation flow**: greeting, thanks, "more info", "what should I do" all handled naturally with context-aware routing
- Local insights engine, habit tracking, anomaly awareness, teasers from Stats Engine
- SQLite user knowledge base (hardware profile, usage patterns): `%LOCALAPPDATA%\PC_Workman_HCK\user_knowledge.db`, see [Where it is stored](#where-it-is-stored)
- Background hardware scanner (psutil + WMI, CPU model, GPU, VRAM, mobo, RAM speed, disk model)
- Chat panel nav links: clickable `[→ Page]` tokens route directly to app pages
- `_followup()` pool system: 8 keys, every response ends with a contextual next-question hint

### Monitoring & Learning *(rebuilt in 1.9.8)*
- **What PC Workman has learned, in one panel with views**: Learning centre, Your day, Games, Stability, Programs, Everything. Nothing is a wall of cards; you switch what you look at
- **Learning centre**: for each workload (idle, light, medium, heavy, gaming) a bar that fills as it is learned, with the range that is normal on this PC in its middle (for example 36-50 °C), the time observed and the usual CPU · RAM · GPU; tiles for how much is learned, games seen and sudden shutdowns; three small 24-hour charts that open the full history
- **Your games**: sessions, total time, RAM / GPU / CPU and GPU temperature during each game, what holds it back (memory, graphics card, processor or nothing), and a "Most played" ranking
- **Your day, Stability, Programs**: when the PC is on and asleep, sudden shutdowns with dates from the Windows log, driver and Windows updates, programs that run every day and what each one takes
- **Everything**: every learned and stored figure, for checking that the learning is right
- One status line in the top bar: active · data points · health · load spikes (never red: a spike is not a fault)

### Minimal mode *(redesigned in 1.9.8)*
- One small screen in the corner: CPU, RAM and GPU cards with the last minute, the measured temperature or "--" (never an estimate), what takes the most (programs / system), and shortcuts that open the full window on the right page

### Monitoring & Alerts *(significantly extended in 1.7.8)*

- **Interactive charts** (`ui/components/multi_timeline.py`): drag to go back in time, scroll wheel to zoom, double-click to look closer, CPU / RAM / GPU to tick, one crosshair over linked charts, marks for games, high load and unusual spikes
- **Minimap strip** below each chart, full data range with drag-to-navigate selection window
- **Thermal Baseline Engine** (`core/thermal_baseline.py`): learns CPU temperature norms per workload context (idle / light / medium / heavy / gaming) with a true **Welford online accumulator**, running per-bucket stats that accumulate over the whole install life and survive 90-day snapshot pruning, not a fixed window. Chart baseline band shows the learned range, not a window average.
- **Voltage Rail Analyzer** (`core/voltage_analyzer.py`): SPC on 12V / 5V / 3.3V rails using Median + MAD. Nelson Rules 1/2/3/5 (isolated spike, cluster, sustained deviation, trend). 12V GPU-transient suppression. Anomaly decay: pattern repeats ≥5× → "your normal".
- **Learning Center**: per-workload thermal training progress + learned ranges, per-rail voltage SPC baselines, overall %, live PSU health score, and a ↻ Rebuild self-check.
- **hck_GPT integration**: `_check_voltage_rails()` fires `voltage_spike` / `voltage_trend` proactive alerts (bilingual, budget-controlled). `format_for_chat(lang)` on VoltageAnalyzer.
- **Dashboard chart tooltip**: hover any bar → translucent detail box (CPU/RAM/GPU% + sample age) next to the cursor. Click to pin, the tooltip docks to its bar, the age ticks live, and the PIN strip mirrors the hck_GPT TIP/HOT style. Click anywhere to unpin.

### DeepMonitor *(new in 1.7.6)*
- `ttk.Treeview` sensor table with 4 aligned columns (Sensor / Value / Min / Max)
- Type-specific row background tints: temperature = blue-night, utilization = indigo
- Action bar: Save Data (.txt/.csv), Pause, Reset min/max
- Sub-section headers color-coded by metric type

### MAP OF COMPONENTS *(new in 1.7.6)*
- 2.5D isometric view of your PC rendered via Pillow (2× SSAA, LANCZOS downscale)
- Desktop PC mode: case, mobo, CPU + heatsink, GPU, RAM, SSD, PSU, fans, cables
- Laptop mode: open chassis with mobo, fans, GPU, battery, screen, keyboard
- Components color-shift green → amber → red based on live heat/load; hot components pulse
- Hover over any component for a tooltip with live stats
- Auto-refresh every 3 seconds via background thread

### Live Guide *(new in 1.7.2)*
- Interactive 3-step spotlight overlay (`ui/guide/live_guide.py`) launched from Guide page
- Windows `-transparentcolor` technique: dim full screen, punch transparent hole over target widget
- Step 1: main realtime chart + time-filter buttons; Step 2: left/right nav buttons with per-button descriptions; Step 3: hardware cards + session averages
- Floating info card with accent bar, step dots, DALEJ / Zakończ button; ESC or ✕ to dismiss

### First Setup & Drivers *(new in 1.7.2)*
- Health score gauge (0–100 arc), computed from driver ages and startup count
- 4 driver health cards: GPU, Audio, Network, USB, real data from Windows registry
- Driver freshness bar per card; status badges: CURRENT / 6+ MONTHS / Xmo OLD
- Startup program list (registry HKCU/HKLM Run keys), 6-item setup checklist with persistent state
- Quick Actions: Windows Update, Device Manager, Services, Task Scheduler, System Info, MSConfig

### Startup Manager
- Reads **every** startup source: HKCU/HKLM/HKLM32 Run keys, Startup folders, **Task Scheduler** logon/boot tasks, and **Microsoft Store (UWP)** startup apps, so GPU Tweak, ShareX, LinkedIn, MSI Center and the like finally show up
- Knowledge base of common programs with impact rating (High/Medium/Low) and recommendation
- Reversible enable/disable per source (registry removal · `schtasks` · UWP state); locale-independent task scan works on non-English Windows; choices persist to `data/cache/startup_prefs.json`

### Services Manager - mode configurator
- Catalogue of 40+ Windows services in 4 categories (Essential locked / Recommended / Optional / Likely Unnecessary), plus enumeration of every installed service
- Guided **Quick setup** strip: plain questions ("Do you use Bluetooth?") build your custom profile; answers are kept in `settings/quick_setup.json`
- Per-service **G / E / M** chips assign each service to the **Gaming · Economy · MANAGER** modes, one source of truth, synced live with the Features mode buttons (`settings/turbo_services.json`)
- Stop / Start per service. Stopping lasts until Windows starts the service again, usually at the next restart. Admin detection; a change Windows refuses is shown; all changes logged to `data/logs/service_changes.log`

### Cleanup 2.0 *(new in 1.9.2, rebuilt in 1.9.3)*
- 28 known places in Windows, browsers, games, apps and developer tools; every file shown before anything is removed, open programs and files from the last 24 hours skipped, the registry never touched
- Disk analysis that explains every big folder, free space history with a forecast, and Duplicates compared by content (the oldest copy always stays, nothing is ticked by itself, ticked copies go to the Recycle Bin)

### Benchmark *(new in 2.0.0, in place of Stability Tests)*
- Processor, memory, graphics card or drive, 1 to 15 minutes, with points compared only with the earlier results of the same PC and a list of what changed in between
- It stops by itself at the temperature limit, says when something in the background spoiled the result, and ends with one verdict in plain words

### Process Information Center *(new in 1.9.2)*
- Every process on this PC in one place: now and over 7 days, how it lives on this PC ("daily, 12 days"), whether it is safe and what to do, with a card per process

### hck_GPT proposes, you decide *(new in 1.9.3)*
- "Clean up my startup" lists the entries worth turning off; a click opens a card with what the program is, who signed it and what changes, and acts only after "I agree"
- Every decision lands on a list of changes with UNDO; a second list shows every startup entry that is off, however it was switched off. The same works for unneeded services and power plans

### Interface
- Modern dashboard (Apple-inspired design)
- Ultra-compact information density
- Color-coded process lists
- Interactive charts and metrics
- Click-to-investigate functionality
- Process tooltips on TOP 5 panels, hover any process name for instant library lookup

### On the roadmap
See [pcworkman.dev/roadmap](https://pcworkman.dev/roadmap/).

</details>

## Architecture
Modular, scalable design:
```
PC_Workman/
├── core/
│   ├── monitor.py             # psutil snapshot every 1s (background thread)
│   ├── scheduler.py           # drives aggregation ticks
│   ├── thermal_baseline.py    # workload-aware temp learning - Welford accumulator, 5 buckets
│   ├── voltage_analyzer.py    # SPC on 12V/5V/3.3V - Median+MAD, Nelson rules 1/2/3/5
│   └── hibernation_manager.py # SetPriorityClass + NtSuspendProcess for Turbo Mode
├── hck_gpt/
│   ├── engine/        # Hybrid Engine: rule routing + Ollama LLM client
│   ├── intents/       # Intent parser, ML classifier (Naive Bayes), vocabulary, lang detect
│   ├── memory/        # Session memory, user knowledge (SQLite), proactive monitor
│   ├── context/       # System context builder, hardware scanner
│   ├── responses/     # Bilingual response builder (facade + 9 mixins, 109 handlers)
│   ├── chat_handler.py
│   ├── insights.py    # InsightsEngine (habits, anomalies, teasers)
│   └── panel.py       # Chat panel UI
├── hck_stats_engine/  # SQLite pipeline: minute/hourly/daily/monthly stats
├── ui/
│   ├── windows/       # Main window modes (expanded, minimal)
│   ├── guide/         # Interactive spotlight guide (LiveGuide, 3-step tour)
│   ├── components/    # multi_timeline.py, pc_map.py (2.5D isometric), LED bars, tooltips
│   └── pages/         # Full-page views (monitoring, fan control, startup, services)
├── data/
│   ├── logs/          # hck_stats.db (history, SQLite, WAL), startup.log, CSV logs
│   ├── cache/         # learned baselines, receipts, runtime cache
│   └── recovery/      # daily copies of both databases, change journal
├── settings/          # settings (JSON)
└── tests/             # Unit tests
```

**Design principles:**
- Dynamic component registry (auto-registration)
- Direct inter-module communication
- Designed for future expansion
- Educational value (demonstrates Python best practices)


## What's New [2.0.0] - `2026-12-22` · Celebration - CURRENT

The largest release so far, exactly one year after the night this program was rebuilt for the fourth time. Everything on one page: [pcworkman.dev/features/pc-workman-2-0](https://pcworkman.dev/features/pc-workman-2-0/). Full list in [CHANGELOG.md](CHANGELOG.md).

- **It says why.** Why the PC turned off, what held a game back, what is different since yesterday, each with how sure it is.
- **A way back from every change.** Each change is written down before it is made, and one place takes it back, also after a crash.
- **My PC on one screen,** thirteen places in colour, each with a line that is true now.
- **Step-by-step guides:** 76 steps for memory, processor, graphics card, drive and XMP; the program checks 56 of them by itself.
- **Benchmark:** this PC against its own earlier results, with what changed in between.
- **hck_GPT keeps the subject:** "what about Discord?", "why?", "can I close it?". It also speaks up less often.
- **Bigger offline libraries:** 1,834 programs, 1,300 games, 778 games checked against this PC.
- **About 60% less processor time in the background** than 1.9.8, and more than 1,900 automated tests.

## Earlier releases

Every release from v1.0.0 is in [CHANGELOG.md](CHANGELOG.md), and the [Versioning](#versioning) table below has one line for each.

## Installation

### Requirements
- **Python 3.13+** (or use the .exe, which brings its own)
- **Windows 10+** (Linux/Mac support coming)
- **RAM:** 200MB minimum
- **Disk:** 300MB (if using .exe installer)

### From Source
```bash
# Clone repository
git clone https://github.com/HuckleR2003/PC_Workman_HCK.git
cd PC_Workman_HCK

# Create virtual environment (recommended)
python -m venv venv
.\venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Run
python startup.py
```

### From .exe
[Download from Releases](https://github.com/HuckleR2003/PC_Workman_HCK/releases) → Double-click → Done

## Usage
### First Launch
1. Dashboard opens showing real-time metrics
2. Give it 5 seconds to collect initial data
3. CPU/RAM/GPU bars populate
4. Click tabs to explore features

### Main Tabs
- **Dashboard** - Real-time overview
- **Your PC** - Hardware health & component status
- **Fan Control** - Custom fan curves (advanced)
- **Network** - Per-app bandwidth usage
- **Gaming** - Game-specific analytics

### Understanding the Data
- **Green (0-30%)** - Normal operation
- **Yellow (30-60%)** - Moderate load
- **Orange (60-85%)** - Heavy load
- **Red (85%+)** - Critical

Click any process to see more details.

## Security & Verification

PC Workman reads hardware sensors and, when you ask, changes startup entries, services and power plans. You should not have to take that on trust, so every release can be checked independently:

- **Signed releases.** From v1.9.8 every GitHub release carries a Sigstore signature file (`*.zip.sigstore.json`), recorded in Sigstore's public transparency log. Signing identity: `firmuga.marcin.s@gmail.com` via `https://accounts.google.com`.
- **VirusTotal.** The exact release ZIP is scanned and the report is linked in the release notes. v2.0.0: [report](https://www.virustotal.com/gui/file/d7279de3c0355919f4aed9834adf3e5022f9a4016f0395e4d55536004e86088a), v1.9.8: [0/65](https://www.virustotal.com/gui/file/ad07dffc38590966a7703aafe3d410fd85d6ceec99cebd4bdd9b6290c0b5c40f).
- **CodeQL.** GitHub's security analysis runs every week and on every pull request to `main`.
- **Tests.** 1,900+ automated tests in [`tests/`](tests/).
- **Virtual machines.** From v2.0.0 every release is tried on Windows 11 virtual machines before it goes out: power cuts, a full disk, hundreds of starts with damaged files, and Windows compared before a change, after it and after UNDO. [How PC Workman is tested](https://pcworkman.dev/how-pc-workman-is-tested/).
- **Microsoft Store.** The Store version also passes Microsoft's certification.
- **Reporting.** Private vulnerability reporting on GitHub, or the contact in [security.txt](https://pcworkman.dev/.well-known/security.txt).

Verify a download:

```bash
pip install sigstore
sigstore verify identity PC_Workman_HCK_<version>.zip \
  --bundle PC_Workman_HCK_<version>.zip.sigstore.json \
  --cert-identity firmuga.marcin.s@gmail.com \
  --cert-oidc-issuer https://accounts.google.com
```

Full policy: [SECURITY.md](SECURITY.md) · Evidence in one place: [pcworkman.dev/trust](https://pcworkman.dev/trust/)

## Data & Privacy

**Monitoring, history, learning and hck_GPT run 100% on your machine.** One thing leaves it, and it is on by default: an anonymous hardware snapshot, at most once a day. One switch turns it off.

### What stays on your PC
- CPU, GPU and RAM load, temperatures, network use per program
- Process and program names (to tell you what runs and what it is)
- The history, learned baselines, settings and every hck_GPT conversation

None of this is sent anywhere. No account, no cloud sync, no external AI API.

### Anonymous telemetry (on by default)
- **What:** an install ID (a one-way hash of a random number made on your PC; not your name, account or a serial number), app version, Windows version, the region from the Windows language setting (never from the IP) and hardware models: CPU, GPU, RAM size and speed, drives, motherboard, screens.
- **When:** at most once a day, shortly after the app starts. No usage, no session length, no report on exit.
- **Never sent:** your name, user or computer name, file names or paths, the programs you run, IP addresses or anything you type.
- **Your switch:** Settings > PC Workman > Access to Internet shows the exact snapshot before it is sent and turns it off. Off means no outbound connections at all, which a firewall can confirm.
- Reports are deleted automatically after 365 days; send your install ID (shown in Settings) to have them deleted sooner. The code: [`core/telemetry.py`](core/telemetry.py), the receiver: [`cloudflare/telemetry-worker.js`](cloudflare/telemetry-worker.js). Full policy: [PRIVACY.md](PRIVACY.md) · [pcworkman.dev/privacy_en](https://pcworkman.dev/privacy_en)

### Where it is stored

PC Workman keeps two separate SQLite databases, plus files:

| What | ZIP version | Microsoft Store version |
|---|---|---|
| History of load, temperatures and events (`hck_stats.db`) | `data\logs\` next to the exe | `%LOCALAPPDATA%\PC_Workman_HCK\data\logs\` |
| What hck_GPT knows about this PC (`user_knowledge.db`) | `%LOCALAPPDATA%\PC_Workman_HCK\` | `%LOCALAPPDATA%\PC_Workman_HCK\` |
| Learned baselines, receipts, cache | `data\cache\` next to the exe | `%LOCALAPPDATA%\PC_Workman_HCK\data\cache\` |
| Daily copies of both databases, the change journal | `data\recovery\` next to the exe | `%LOCALAPPDATA%\PC_Workman_HCK\data\recovery\` |
| Settings | `settings\` next to the exe | `%LOCALAPPDATA%\PC_Workman_HCK\settings\` |

The Store version cannot write next to its own exe (Windows keeps that folder read-only), so everything moves to `%LOCALAPPDATA%`. The knowledge database lives there in both versions.

**Delete everything at once:** Your profile > "Delete my data". It removes both databases, the copies, the learning and the settings at the next start, and can be cancelled until then.

## Versioning

| Version | Status | Key Features |
|---------|--------|--------------|
| v1.0.0 | Released | Basic architecture |
| v1.0.6 | Stable | First working UI |
| v1.3.3 | Released | hck_GPT integration |
| v1.4.0 | Released | System tray, enhanced UI |
| v1.5.7 | Released | Modern dashboard, hardware monitoring |
| v1.6.3 | Released | Fan dashboard, menu system, .exe |
| v1.7.1 | Released | Stats Engine v2, Time-Travel, Monitoring |
| v1.7.2 | Released | Startup/Services Manager, Optimization Hub, hck_GPT AI layer, Hybrid Engine (Ollama), bilingual, EXE build |
| v1.7.3 | Released | Live Guide, hck_GPT AI quality (followups, help rewrite, optimization live), session data store, WMI scan, nav links |
| v1.7.4 | Released | Optimization Center redesign (2-col grid, expandable cards, Turbo PP creation, Weekly Report, LIVE NOW), dashboard button restyle |
| v1.7.5 | Released | hck_GPT 13 new intents (community requests), 4 MEGA features (Time-Windowing, No-AI-Slop, Time-Travel Debug, Micro-Bench), process library 104->241 |
| v1.7.6 | Released | DeepMonitor rewrite (Treeview), MAP OF COMPONENTS (2.5D isometric), hck_GPT Wave 2 (6 intents, 82 total), font system 100% coverage |
| v1.7.7 | Released | Ghost Driver Detection (pnputil), RAM Flush exclusion menu, SEE EVERYTHING/OUTDATED driver views, HOT strip stability, MAP fix |
| v1.7.7-patched | Released | UI/UX fixes: Startup Manager redesign, Services Manager stop/start logic, Drivers page readability, compact headers |
| v1.7.8-monitoring | Released | Thermal Baseline Engine, Voltage Rail Analyzer (SPC + Nelson rules), interactive pan/zoom charts, proactive voltage alerts, 6-module code-quality pass |
| v1.7.9 | Released | Maximized View Mode redesign, gaming-HUD chart tooltip, hck_GPT on MY PC / Fan tabs, 1326 dead lines removed, 10+ resource leaks fixed |
| **v1.8.0** | Released | **Smart Learning (Welford accumulator, workload-aware temps, voltage SPC), GAMING in-game overlay + configurator, live FPS via RTSS, 40+ game greetings, 4 new hck_GPT intents, Process Suspect Guard** |
| **v1.8.1** | Released | Data machine, anti-cheat guard, learning v3, always-on AUTO |
| **v1.8.2** | Released | Critical freeze fix, admin elevation, scaling, hck_GPT expansion |
| v1.8.5 | Released | Upgrade Readiness (offline part compatibility), Fan Dashboard rebuild, My PC 2s -> 17ms keep-alive, voltage learning (VCore/GPU), one version source, builder split, 21 -> 194 tests |
| v1.8.7 | Released | hck_GPT guided flows and conversation director, guides inside the app, TURBO receipts, process library 485 -> 521, 229 -> 331 tests |
| v1.8.8 | Released | Stability release: no console window, safe Process Guard and RAM Flush, settings that survive a crash, measured fan data only, layout fixes, 331 -> 460 tests |
| v1.9.0 | Released | hck_GPT draws conclusions from the recorded data (real CPU clock, drives, event log, bottleneck), conversations of several turns, observation note, data export, knowledge of the program's features, 460 -> 573 tests |
| v1.9.2 | Shipped inside 1.9.3 | Process Information Center, Cleanup, Health report, Your profile, My PC rebuilt, PC map redrawn, Activity Memory Hardware tab, real CPU clock and temperature everywhere |
| v1.9.3 | Released | PC Cleanup Overhaul: Cleanup 2.0 with Duplicates, Stability Tests that test, DeepMonitor recognises false sensors, 1% low FPS, game profiles, hck_GPT decision cards with UNDO, 840 tests |
| v1.9.7 | Released | Know Your PC: one health score, parts read from their numbers, 313 games, 648 processes |
| v1.9.8 | Released | What It Learned: one panel with everything the program learned, 1,003 tests |
| **v2.0.0** | **Current** | **Celebration: why it turned off, what held the game back, one undo for everything, My PC on one screen, guides that check themselves, Benchmark, 1,900+ tests** |
| v2.1 | Planned | See the [roadmap](https://pcworkman.dev/roadmap/) |

**[Full Changelog](./CHANGELOG.md)**

## Contributing

### For Users
- Found a bug? [Open Issue](https://github.com/HuckleR2003/PC_Workman_HCK/issues)
- Have an idea? [Start Discussion](https://github.com/HuckleR2003/PC_Workman_HCK/discussions)
- Want to help? [See CONTRIBUTING.md](./CONTRIBUTING.md)

### For Developers
- We welcome pull requests
- Follow existing code style
- Include tests for new features
- Update documentation

## System Requirements

**Minimum:**
- Python 3.13+
- Windows 10
- 200MB RAM
- 300MB disk space

**Recommended:**
- Python 3.14 (the version the .exe is built with)
- Windows 11
- 500MB+ RAM
- SSD storage

**For Gaming Analytics:**
- NVIDIA/AMD GPU drivers updated
- DirectX 12 compatible system

## PC Workman Central

A separate product built on PC Workman, for school computer labs and offices: the hardware health of every PC on one screen, inside your own network. It is a preview today.

- **Demo in your browser:** [pcworkman.dev/central/demo](https://pcworkman.dev/central/demo/), a school with 42 simulated PCs, nothing to install, nothing sent.
- **Security:** [what leaves the network, and how to check it](https://pcworkman.dev/central/security/). The only outside connection is a licence check once a month, one line, only with the admin's consent.
- **Features:** [one page each](https://pcworkman.dev/central/features/), with what works in the demo and what is planned.
- **History:** [two years of PC Workman behind it](https://pcworkman.dev/central/history/).

Central has its own licence. PC Workman itself stays free and open source.

## Documentation

- **[GETTING_STARTED.md](./GETTING_STARTED.md)** - Installation & setup guide
- **[CHANGELOG.md](./CHANGELOG.md)** - Version history & updates
- **[CONTRIBUTING.md](./CONTRIBUTING.md)** - How to contribute
- **[ARCHITECTURE.md](./ARCHITECTURE.md)** - How the program is built
- **[PRIVACY.md](./PRIVACY.md)** - What leaves your PC, and what never does
- **[SECURITY.md](./SECURITY.md)** - Reporting a vulnerability, verifying a release

## About

**Marcin Firmuga** | Junior developer

Building PC Workman in public since 2025: evenings after shifts at a convenience store, a welding line and a taxi, and from December 2026 evenings after a full-time job as a junior developer. Before that, over two years (2023 to 2025) as a soldier of the Polish Territorial Defence Forces (WOT).

- **Website:** [pcworkman.dev](https://pcworkman.dev)
- **Blog:** [Build-in-public series](https://pcworkman.dev/blog/), Monday / Wednesday / Friday
- **GitHub:** [HuckleR2003](https://github.com/HuckleR2003)
- **LinkedIn:** [Marcin Firmuga](https://linkedin.com/in/marcinfirmuga/)
- **X:** [@hck_lab](https://x.com/hck_lab)
- **Email:** firmuga.marcin.s@gmail.com

Part of **[HCK_Labs](https://github.com/HuckleR2003/HCK_Labs)** initiative.


---

## Need something like this built?

This app is my own, built in the evenings over eighteen months. I take on the same kind of work
for other people: Windows desktop applications in Python, automated tests, and documentation
written from your code rather than from your summary.

[**What I do and how a build goes →**](https://pcworkman.dev/hire/) · [See the services on Fiverr](https://www.fiverr.com/huckler_creator)

---

## License

**GNU General Public License v3.0 only** (GPL-3.0-only) © 2025-2026 HCK_Labs / Marcin Firmuga, from version 1.9.3.
Free to use, study, share and change. Anyone who distributes PC Workman or a changed version must give its full source code under the same licence.
Versions up to and including 1.9.2 were released under MIT and stay MIT.

The name and logo "PC Workman" are not covered by the licence: see [TRADEMARKS.md](TRADEMARKS.md). A commercial licence for closed use is available on request through [pcworkman.dev/hire](https://pcworkman.dev/hire/). Contributions: [CONTRIBUTING.md](CONTRIBUTING.md).


**Ship what you have. Improve it later.** 💙
