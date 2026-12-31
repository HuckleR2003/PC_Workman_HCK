# hck_gpt/memory/proactive_monitor.py
"""
Proactive Monitor - background thread that watches system state
and autonomously pushes alerts/tips to the hck_GPT panel.

Monitored conditions:
  - CPU consistently high (>85% for 2+ consecutive checks)
  - RAM critical (>90%)
  - RAM moderate + pagefile active
  - CPU throttling detected
  - Disk nearly full (<4 GB free)
  - New heavy process appeared (sudden CPU spike by single process)
  - Long session detected (PC on for many hours)

Push mechanism:
  Register a callback via proactive_monitor.register_push(fn).
  The fn receives a single string message and is called from a
  background thread - make sure to schedule it on the main thread
  (register callbacks that only fill a ui.bg.Mailbox; the panel reads it).

Silent notifications (banner):
  Register via proactive_monitor.register_banner(fn) for non-intrusive
  status text updates in the hck_GPT banner.
"""
from __future__ import annotations
from utils.cpu_sampler import percent as _cpu_pct  # own CPU window (utils/cpu_sampler.py)

import json
import os
import threading
import time
import random
from typing import Any, Callable, Dict, List, Optional
from import_core import register_component, STATUS_OK
from hck_gpt.memory.game_session import GameSessionTracker
from hck_gpt.memory.proactive_policy import ProactivePolicy


# ── Thresholds ────────────────────────────────────────────────────────────────
CPU_HIGH_PCT      = 85.0
CPU_CALM_PCT      = 50.0     # "settled" for the recovery note (2026-11-16)
CPU_CRIT_PCT      = 95.0
RAM_HIGH_PCT      = 88.0
RAM_CRIT_PCT      = 93.0
DISK_LOW_GB       = 4.0
THROTTLE_RATIO    = 0.60   # below 60 % of max = throttled
CHECK_INTERVAL_S  = 45     # seconds between checks
MIN_GAP_SAME_S    = 300    # don't repeat same alert within 5 min


def _t_drift_link(lang: str) -> str:
    return (" Wykres z 7 dni: [-> DeepMonitor]" if lang == "pl"
            else " The 7-day graph: [-> DeepMonitor]")

# Session budget - CHI 2025: max 3 unsolicited suggestions per 30-min window
SESSION_BUDGET      = 3
SESSION_WINDOW_S    = 1800   # 30-minute window

# Day budget (2026-12-05). Marcin's own week with 1.9.8: 180 messages in six
# days, up to 47 a day. Around 20 a day is the soft line: past it only KEY
# messages still come (anything urgent, heat, throttling, low disk, the
# voltages); tips, spikes and recaps wait for tomorrow. Not a hard cap.
DAY_SOFT_BUDGET     = 20
KEY_EVENTS: frozenset = frozenset({
    "throttle", "disk_low", "multi_disk_low", "temp_sustained",
    "cpu_temp_warn", "gpu_temp_warn", "cpu_freq_severe",
    "voltage_spike", "voltage_trend", "recovery", "memory_integrity", "impostor",
})

# Idle tips (2026-12-05): 57 static tips in six days, often one every 6
# minutes for an hour. Now a few a day, spaced out; a tip about one program
# ("Opera holds 2 GB", ten times) once a day per program.
IDLE_TIPS_PER_DAY   = 4
IDLE_TIP_MIN_GAP_S  = 90 * 60

# A RAM norm that is the PC's everyday state is said once a week, not daily
STANDING_NOTE_EVERY_DAYS = 7

# Process anomaly - new heavy process threshold
PROC_SPIKE_PCT      = 30.0   # single process using >30% CPU -> spike alert
PROC_SPIKE_MIN_GAP  = 3600   # 1 h cooldown per process name (was 10 min - caused spam)
# Windows' own busy processes (indexer, Defender) are explained once a day
PROC_KNOWN_MIN_GAP  = 86400

# Processes that should NEVER trigger spike alerts.
# System Idle Process = Windows idle time counter (high CPU% = CPU is idle).
# python.exe = PC Workman itself. Registry/System = kernel pseudo-processes.
_PROC_SPIKE_IGNORE: frozenset = frozenset({
    "system idle process",
    "idle",
    "system",
    "registry",
    "memory compression",
    "memcompression",   # how psutil names it; Windows compressing memory
    "secure system",
    "python.exe",    # PC Workman itself
    "python3.exe",
    "pythonw.exe",
    # PC Workman itself as a built exe, and the tool it runs for GPU readings:
    # "PC Workman HCK.exe using a lot of CPU" came 13 times in six days
    "pc workman hck.exe",
    "pc_workman_hck.exe",
    "pc workman.exe",
    "nvidia-smi.exe",
})


def _is_own_process(proc) -> bool:
    """PC Workman or something it started (any build name)."""
    import os
    try:
        me = os.getpid()
        if proc.pid == me:
            return True
        parent = proc.ppid()
        return parent == me
    except Exception:
        return False

# DeepMonitor thresholds
DM_CPU_TEMP_WARN    = 80.0   # CPU temp warning threshold (°C)
DM_CPU_TEMP_CRIT    = 90.0   # CPU temp critical threshold (°C)
DM_GPU_TEMP_WARN    = 82.0   # GPU temp warning threshold (°C)
DM_GPU_TEMP_CRIT    = 92.0   # GPU temp critical threshold (°C)
DM_CPU_FREQ_DROP    = 0.55   # CPU freq below 55% of max = severe throttle
DM_MULTI_DISK_LOW   = 8.0    # GB free - check ALL drives, not just C:
DM_CHECK_INTERVAL   = 3      # run DeepMonitor check every N main checks (~2 min)

# Training-level ordering for one-time learning-milestone announcements
_TRAIN_RANK = {"no_data": 0, "initializing": 1, "learning": 2,
               "basic": 3, "trained": 4, "calibrated": 5}


# ── Message pools - PL + EN ───────────────────────────────────────────────────

_MSGS: dict[str, dict[str, list[str]]] = {
    "cpu_high": {
        "pl": [
            "hck_GPT: ⚠ CPU na {val}% od dłuższego czasu. Wpisz 'top procesy' żeby zobaczyć winowajcę.",
            "hck_GPT: CPU {val}% - coś go zjada. Jeśli to nie Ty, to kto? Wpisz 'top'.",
            "hck_GPT: Uwaga - procesor na {val}%. Normalne? Czy może ktoś góruje w tle?",
        ],
        "en": [
            "hck_GPT: ⚠ CPU sustained at {val}%. Type 'top processes' to see who's responsible.",
            "hck_GPT: CPU {val}% - something's eating it. Type 'top' to find out what.",
            "hck_GPT: Heads up - CPU at {val}%. Expected load, or something sneaky in the background?",
        ],
    },
    "cpu_crit": {
        "pl": [
            "hck_GPT: 🔴 CPU KRYTYCZNE {val}%! System może zacząć się dławić lub zawieszać.",
            "hck_GPT: Procesor na {val}%! To nie jest normalne. Sprawdź 'top procesy' natychmiast.",
        ],
        "en": [
            "hck_GPT: 🔴 CPU CRITICAL {val}%! System may start throttling or freezing.",
            "hck_GPT: CPU at {val}%! That's not normal. Run 'top processes' right now.",
        ],
    },
    "ram_high": {
        "pl": [
            "hck_GPT: ⚠ RAM na {val}% - system może zaraz sięgnąć po plik wymiany. Wpisz 'dlaczego ram wysoki'.",
            "hck_GPT: RAM zajęty w {val}%. Jeśli spowalnia - wpisz 'optymalizacja' albo zamknij przeglądarkę.",
        ],
        "en": [
            "hck_GPT: ⚠ RAM at {val}% - system may hit the pagefile soon. Ask me 'why is ram high'.",
            "hck_GPT: RAM at {val}%. If things feel sluggish - type 'optimization' or close the browser.",
        ],
    },
    "ram_crit": {
        "pl": [
            "hck_GPT: 🔴 RAM KRYTYCZNE {val}%! Możliwe spowolnienia lub crashe. Uruchom Flush RAM w Optimization.",
            "hck_GPT: 🔴 RAM na {val}%! Zamknij zbędne programy TERAZ albo skorzystaj z TURBO -> RAM Flush.",
        ],
        "en": [
            "hck_GPT: 🔴 RAM CRITICAL {val}%! Expect slowdowns or crashes. Run RAM Flush in Optimization.",
            "hck_GPT: 🔴 RAM at {val}%! Close unused apps NOW, or use TURBO -> RAM Flush.",
        ],
    },
    "throttle": {
        "pl": [
            "hck_GPT: ⚠ CPU throttluje - działa na {val}% mocy. Sprawdź temperatury ('temperatury').",
            "hck_GPT: Dławienie CPU wykryte ({val}% mocy). Zwykle to przegrzanie. Wpisz 'temperatura'.",
        ],
        "en": [
            "hck_GPT: ⚠ CPU throttling - running at {val}% of max power. Check temps ('temperatures').",
            "hck_GPT: CPU power limit hit ({val}% of max). Heat is usually the cause. Type 'temperature'.",
        ],
    },
    "disk_low": {
        "pl": [
            "hck_GPT: 💾 Dysk prawie pełny - tylko {val} GB wolne. Zakładka Optimization -> wyczyść TEMP.",
            "hck_GPT: Mało miejsca na dysku: {val} GB. Wpisz 'disk speed' żeby zobaczyć pełny stan.",
        ],
        "en": [
            "hck_GPT: 💾 Disk almost full - only {val} GB free. Optimization tab -> clear TEMP folder.",
            "hck_GPT: Low disk space: {val} GB left. Type 'disk speed' for full disk status.",
        ],
    },
    "long_session": {
        "pl": [
            "hck_GPT: Pracujesz już {val}h bez restartu. Wycieki pamięci mogą się zbierać - rozważ restart tej nocy.",
            "hck_GPT: Sesja trwa {val}h. RAM Flush może pomóc jeśli coś spowalnia. Zakładka Optimization.",
        ],
        "en": [
            "hck_GPT: {val}h uptime. Memory leaks may be building - consider a restart tonight.",
            "hck_GPT: Running for {val}h. RAM Flush can help if things feel sluggish. Check Optimization tab.",
        ],
    },
    "all_clear": {
        "pl": [
            "hck_GPT: ✓ System w normie - CPU i RAM OK.",
            "hck_GPT: Spokojnie. Brak anomalii.",
            "hck_GPT: Wszystko gra.",
        ],
        "en": [
            "hck_GPT: ✓ System healthy - CPU and RAM nominal.",
            "hck_GPT: All clear. No issues.",
            "hck_GPT: Looking good.",
        ],
    },
    # New heavy process appeared
    "process_spike": {
        "pl": [
            # Note: no "Wpisz 'co to {val}'" - tooltip on process name handles that
            "hck_GPT: 🔍 {val} pojawił się i zużywa dużo CPU. Najedź na nazwę po szczegóły.",
            "hck_GPT: ⚠ {val} wskoczył na listę top obciążeń. Normalnie go tu nie ma.",
            "hck_GPT: {val} bierze teraz sporo procesora. Najedź na nazwę po szczegóły.",
        ],
        "en": [
            "hck_GPT: 🔍 {val} appeared and is consuming significant CPU. Hover its name for details.",
            "hck_GPT: ⚠ {val} jumped onto the top load list - unusual. Normal activity?",
            "hck_GPT: {val} is using a fair share of the CPU right now. Hover its name for details.",
        ],
    },
    # Morning brief - first launch of the day
    "morning_brief": {
        "pl": [
            "hck_GPT: 🌅 Dzień dobry. System uruchomiony. Wpisz 'podsumowanie' by zobaczyć wczorajsze dane.",
            "hck_GPT: 🌅 Nowa sesja. Ostatnio było: {val}. Wpisz 'raport poranny' po pełny przegląd.",
            "hck_GPT: Dzień dobry! Monitoruję od startu. Wpisz 'zdrowie systemu' jeśli chcesz szybki check.",
        ],
        "en": [
            "hck_GPT: 🌅 Good morning. System is up. Type 'morning brief' to see yesterday's highlights.",
            "hck_GPT: 🌅 New session started. Last time: {val}. Ask me 'session digest' for a full review.",
            "hck_GPT: Good morning! Monitoring since boot. Ask 'health check' for a quick status report.",
        ],
    },
    # Sustained high temperature (not a spike - 15+ min)
    "temp_sustained": {
        "pl": [
            "hck_GPT: ⚠ CPU utrzymuje {val}°C od dłuższego czasu. Sprawdź czy chłodzenie działa poprawnie.",
            "hck_GPT: Procesor od kilku minut trzyma {val}°C. Wpisz 'temperatura' po analizę.",
        ],
        "en": [
            "hck_GPT: ⚠ CPU has been at {val}°C for a while now. Check if your cooling is working properly.",
            "hck_GPT: The CPU has held {val}°C for a few minutes. Ask me 'temperature' for a detailed analysis.",
        ],
    },
    # Digest suggestion after long session
    "digest_suggestion": {
        "pl": [
            "hck_GPT: 💡 Jesteś aktywny od {val}h. Wpisz 'podsumowanie sesji' by zobaczyć jak szedł dzień.",
            "hck_GPT: {val}h sesji za Tobą. Wpisz 'co się działo dzisiaj' - mam ciekawe dane do pokazania.",
        ],
        "en": [
            "hck_GPT: 💡 You've been active for {val}h. Type 'session digest' to see how the day went.",
            "hck_GPT: {val}h session. Ask me 'what happened today' - I have some interesting data for you.",
        ],
    },
    # Voltage rail anomaly
    "voltage_spike": {
        "pl": [
            "hck_GPT: ⚡ Wykryto anomalię napięcia na szynie {val}. Wpisz 'napięcia' po szczegóły.",
            "hck_GPT: ⚠ Szyna {val} wykazuje nieregularne wartości. Sprawdź zakładkę Monitoring.",
            "hck_GPT: ⚡ Linia {val} wyszła poza to, co jest u Ciebie normalne. Wpisz 'napięcia' po szczegóły.",
        ],
        "en": [
            "hck_GPT: ⚡ Voltage anomaly on {val} rail detected. Type 'voltage status' for details.",
            "hck_GPT: ⚠ {val} rail shows irregular readings. Check the Monitoring tab.",
            "hck_GPT: Voltage anomaly on {val} - SPC found readings outside control limits.",
        ],
    },
    "voltage_trend": {
        "pl": [
            "hck_GPT: 📉 Szyna {val} wykazuje trend zmiany - może wskazywać na starzenie PSU lub obciążenie.",
            "hck_GPT: Monotoniczna zmiana napięcia na szynie {val}. Wpisz 'napięcia' by zbadać.",
        ],
        "en": [
            "hck_GPT: 📉 {val} rail shows a sustained trend - may indicate PSU aging or load shift.",
            "hck_GPT: Monotonic voltage drift on {val} rail. Type 'voltage status' for analysis.",
        ],
    },
    # GPU temperature spike alert
    "gpu_temp_spike": {
        "pl": [
            "hck_GPT: ⚠ Spike temperatury GPU do {val}°C. Sprawdź chłodzenie lub obniż ustawienia graficzne.",
            "hck_GPT: GPU {val}°C - wysoko. Wpisz 'czy gpu się przegrzewa' po analizę.",
        ],
        "en": [
            "hck_GPT: ⚠ GPU temperature spike to {val}°C. Check cooling or lower graphics settings.",
            "hck_GPT: GPU at {val}°C - that's hot. Ask me 'is my gpu overheating' for analysis.",
        ],
    },
    # ── DeepMonitor-sourced alerts ────────────────────────────────────────────
    "cpu_temp_warn": {
        "pl": [
            "hck_GPT: 🌡 CPU {val}°C - podwyższona temperatura. Sprawdź czy pasta termoprzewodząca jest świeża.",
            "hck_GPT: Temperatura CPU: {val}°C. Jeśli to normalna praca, rozważ czyszczenie chłodzenia.",
        ],
        "en": [
            "hck_GPT: 🌡 CPU at {val}°C - elevated temperature. Check if thermal paste needs replacing.",
            "hck_GPT: CPU temp: {val}°C. If under normal load, consider cleaning your cooler.",
        ],
    },
    "cpu_temp_crit": {
        "pl": [
            "hck_GPT: 🔴 CPU KRYTYCZNE {val}°C! Ryzyko throttlowania lub uszkodzenia. Sprawdź chłodzenie TERAZ.",
            "hck_GPT: 🔴 CPU przegrzany: {val}°C! Wyłącz ciężkie zadania i sprawdź wentylator / pastę.",
        ],
        "en": [
            "hck_GPT: 🔴 CPU CRITICAL {val}°C! Risk of throttling or hardware damage. Check cooling NOW.",
            "hck_GPT: 🔴 CPU overheating at {val}°C! Stop heavy tasks and inspect fan/thermal paste.",
        ],
    },
    "gpu_temp_warn": {
        "pl": [
            "hck_GPT: 🌡 GPU {val}°C - przekroczono próg ostrzegawczy. Sprawdź wentylator karty graficznej.",
            "hck_GPT: GPU {val}°C - wyższa temperatura niż typowe. Czy kratka obudowy jest odkurzona?",
        ],
        "en": [
            "hck_GPT: 🌡 GPU at {val}°C - warning threshold exceeded. Check GPU fan curve.",
            "hck_GPT: GPU {val}°C - higher than typical. Is your case intake clear of dust?",
        ],
    },
    "gpu_temp_crit": {
        "pl": [
            "hck_GPT: 🔴 GPU KRYTYCZNE {val}°C! Karta graficzna może się throttlować lub wyłączyć.",
            "hck_GPT: 🔴 GPU przegrzany: {val}°C! Obniż oprawę graficzną lub sprawdź przepływ powietrza.",
        ],
        "en": [
            "hck_GPT: 🔴 GPU CRITICAL {val}°C! Card may throttle or emergency shutdown.",
            "hck_GPT: 🔴 GPU overheating at {val}°C! Lower graphics settings or improve airflow.",
        ],
    },
    "thermal_insight": {
        "pl": [
            "hck_GPT: 💡 CPU lekko cieplej niż Twoja norma: {val}. Na razie spokojnie - obserwuję.",
            "hck_GPT: 💡 Temperatura nieco ponad zwykłą: {val}. Jeśli się utrzyma, warto zerknąć na chłodzenie.",
        ],
        "en": [
            "hck_GPT: 💡 CPU running a touch above your norm: {val}. Nothing alarming yet - I'm watching.",
            "hck_GPT: 💡 Slightly above usual: {val}. If it persists, worth a glance at cooling.",
        ],
    },
    "multi_disk_low": {
        "pl": [
            "hck_GPT: 💾 Dysk {val} ma mało miejsca. Sprawdź zakładkę Optymalizacja -> wyczyść tymczasowe.",
            "hck_GPT: Uwaga: {val} jest prawie pełny. Przenieś duże pliki lub usuń nieużywane aplikacje.",
        ],
        "en": [
            "hck_GPT: 💾 Drive {val} is running low on space. Check Optimization -> clear temp files.",
            "hck_GPT: Warning: {val} is nearly full. Move large files or uninstall unused apps.",
        ],
    },
    "cpu_freq_severe": {
        "pl": [
            "hck_GPT: ⚠ CPU działa tylko na {val}% mocy! Silne throttlowanie - sprawdź temperatury i plan zasilania.",
            "hck_GPT: Procesor dławiony do {val}% mocy. Przyczyną może być przegrzanie lub limit zasilania.",
        ],
        "en": [
            "hck_GPT: ⚠ CPU running at only {val}% of max power! Severe throttling - check temps and power plan.",
            "hck_GPT: CPU throttled to {val}% power. Likely cause: overheating or power limit.",
        ],
    },
    "sensor_health_insight": {
        "pl": [
            "hck_GPT: ✓ DeepMonitor: {val}. Wszystkie sensory w normie.",
            "hck_GPT: 📊 Raport sensorów: {val}. System pod kontrolą.",
        ],
        "en": [
            "hck_GPT: ✓ DeepMonitor: {val}. All sensors nominal.",
            "hck_GPT: 📊 Sensor report: {val}. System under control.",
        ],
    },
    "learning_milestone": {
        "pl": [
            "hck_GPT: 💡 Znam już Twoje temperatury w {val} na tyle dobrze, że wyłapię realne anomalie, nie fałszywe alarmy.",
            "hck_GPT: 💡 Skalibrowałem się na Twoich danych: {val}. Od teraz oceniam temperaturę względem TWOJEJ normy.",
        ],
        "en": [
            "hck_GPT: 💡 I now know your {val} temperatures well enough to catch real anomalies, not false alarms.",
            "hck_GPT: 💡 Calibrated on your data: {val}. From now I judge temperature against YOUR normal.",
        ],
    },
    "voltage_new_normal": {
        "pl": [
            "hck_GPT: 💡 Ten powtarzalny skok na szynie {val} uznaję teraz za normalny dla Twojego sprzętu - widziałem go już kilka razy.",
            "hck_GPT: 💡 Szyna {val}: ten wzorzec powtórzył się na tyle, że traktuję go jako Twoją normę, nie anomalię.",
        ],
        "en": [
            "hck_GPT: 💡 That recurring blip on the {val} rail - I'm treating it as normal for your rig now, seen it enough times.",
            "hck_GPT: 💡 {val} rail: this pattern repeated enough that I now treat it as your normal, not an anomaly.",
        ],
    },
}

# Periodic tips shown when system is idle/healthy
_IDLE_TIPS: dict[str, list[str]] = {
    "pl": [
        "hck_GPT: 💡 Statistics pokazuje historyczne min/max dla każdego zasobu.",
        "hck_GPT: 💡 Przycisk ⚡ Optymalizacja w czacie przeprowadzi Cię przez przyspieszenie komputera krok po kroku.",
        "hck_GPT: 💡 Wpisz 'stats' by zobaczyć dzisiejsze średnie użycia.",
        "hck_GPT: 💡 My PC pokazuje procesy Top CPU i Top RAM na żywo.",
        "hck_GPT: 💡 Wiesz, że możesz zapytać 'jaki mam procesor' i podam Ci pełne dane?",
        "hck_GPT: 💡 Monitoruję Twój PC cicho w tle. Pisz jeśli chcesz coś sprawdzić.",
        "hck_GPT: 💡 Wpisz 'top procesy' by zobaczyć co teraz najbardziej obciąża system.",
        "hck_GPT: 💡 Zapytaj 'co zmieniło się od wczoraj' - powiem Ci co nowego w systemie.",
        "hck_GPT: 💡 Startup Manager w zakładkach pokazuje co włącza się z Windowsem.",
        "hck_GPT: 💡 Zapytaj 'zdrowie systemu' - odpowiem jedną, zwartą oceną.",
        "hck_GPT: 💡 Uczę się Twoich wzorców. Im dłużej działa app, tym lepiej znam Twój PC.",
        # Nowe wskazówki 2025 PL
        "hck_GPT: 💡 Przed graniem: wpisz 'gotowy do gry' - sprawdzę system i podpowiem co zamknąć.",
        "hck_GPT: 💡 Zapytaj 'to normalne?' po każdym wyniku który wygląda dziwnie - porównam z Twoją normą.",
        "hck_GPT: 💡 TURBO ma 3 tryby: Gaming, Work, Economy. Wpisz 'turbo boost' by wybrać właściwy.",
        "hck_GPT: 💡 Zapytaj 'historia temperatur' by zobaczyć jak się zachowywało ciepło w tej sesji.",
        "hck_GPT: 💡 Zapytaj „czy mogę zamknąć nazwa.exe”. Sprawdzę cel i ochronię procesy Windows oraz anti-cheat.",
        "hck_GPT: 💡 Zapytaj 'podsumowanie sesji' na koniec dnia - zestawię CPU, RAM i temperatury.",
        "hck_GPT: 💡 Ciekawi Cię co zjada internet? Wpisz 'co używa sieci'.",
        "hck_GPT: 💡 RAM na 90%? Wpisz 'zwolnij pamięć' - przeprowadzę Cię przez czyszczenie.",
        "hck_GPT: 💡 My PC > Components pokazuje Twój PC jako schemat 2.5D z danymi na żywo.",
        "hck_GPT: 💡 Wpisz 'raport zdrowia' - podam ocenę liczbową każdego podzespołu.",
        "hck_GPT: 💡 Zapytaj 'kiedy ostatni restart' - sprawdzę uptime i ocenię czy warto zrestartować.",
        "hck_GPT: 💡 Wpisz 'co wiesz o moim PC' - pokażę wszystko co zebrałem o Twoim sprzęcie.",
        "hck_GPT: 💡 Temperatura CPU przekracza 80°C? Zapytaj 'czy CPU jest zbyt gorące' - ocenię sytuację.",
    ],
    "en": [
        "hck_GPT: 💡 Statistics shows historical min/max for each resource.",
        "hck_GPT: 💡 The ⚡ Optimize button in the chat walks you through speeding up the PC step by step.",
        "hck_GPT: 💡 Type 'stats' to see today's usage averages.",
        "hck_GPT: 💡 My PC shows live Top CPU and Top RAM processes.",
        "hck_GPT: 💡 You can ask 'what CPU do I have' and I'll give you full details.",
        "hck_GPT: 💡 I'm watching your PC silently. Ask me anything specific.",
        "hck_GPT: 💡 Type 'top processes' to see what's eating resources right now.",
        "hck_GPT: 💡 Ask 'what changed since yesterday' - I track daily deltas.",
        "hck_GPT: 💡 Startup Manager tab shows everything that boots with Windows.",
        "hck_GPT: 💡 Ask 'health check' - I'll give you a single, clean verdict.",
        "hck_GPT: 💡 I learn your usage patterns over time. The longer I run, the smarter I get.",
        "hck_GPT: 💡 If I push a message and you're confused - just ask 'what does that mean'.",
        # New 2025 tips
        "hck_GPT: 💡 Before gaming: type 'game ready' - I'll check your system and suggest what to close.",
        "hck_GPT: 💡 Ask 'is this normal?' after any reading that looks off - I'll compare it to your baseline.",
        "hck_GPT: 💡 TURBO has three modes: Gaming, Work, Economy. Ask 'turbo boost' to learn which fits you.",
        "hck_GPT: 💡 Ask 'thermal history' to see how temperatures behaved this session.",
        "hck_GPT: 💡 Ask “can I close name.exe”. I will check the target and protect Windows and anti-cheat processes.",
        "hck_GPT: 💡 Ask 'session digest' at the end of the day - I'll summarize CPU, RAM, and temps.",
        "hck_GPT: 💡 Wondering what's using your internet? Ask 'what is using my network'.",
        "hck_GPT: 💡 Ask 'overclock check' - I'll tell you if your CPU or RAM is running above stock.",
        "hck_GPT: 💡 RAM at 90%? Ask 'free up RAM' - I'll walk you through flushing standby memory.",
        "hck_GPT: 💡 Ask 'what do you know about my PC' - I'll show you everything I've learned.",
    ],
}


# ── Main class ────────────────────────────────────────────────────────────────


# Windows processes that get busy on their own, with what they do
# (2026-11-17)
_KNOWN_BUSY = {
    "msmpeng.exe": ("🛡 Windows Defender (MsMpEng.exe) skanuje komputer. To normalne, "
                    "zwykle kończy w kilka minut.",
                    "🛡 Windows Defender (MsMpEng.exe) is scanning. Normal, usually done "
                    "in a few minutes."),
    "searchindexer.exe": ("🔎 Windows indeksuje pliki do wyszukiwarki (SearchIndexer.exe). "
                          "To normalne po większych zmianach na dysku.",
                          "🔎 Windows is indexing files for search (SearchIndexer.exe). "
                          "Normal after big changes on the disk."),
    "tiworker.exe": ("⬇ Windows instaluje aktualizacje (TiWorker.exe). Lepiej nie wyłączać "
                     "komputera, aż skończy.",
                     "⬇ Windows is installing updates (TiWorker.exe). Better not to shut "
                     "down until it finishes."),
    "trustedinstaller.exe": ("⬇ Windows instaluje aktualizacje (TrustedInstaller.exe).",
                             "⬇ Windows is installing updates (TrustedInstaller.exe)."),
    "compattelrunner.exe": ("Windows zbiera dane zgodności (CompatTelRunner.exe). Chwilowe.",
                            "Windows is collecting compatibility data (CompatTelRunner.exe). "
                            "Temporary."),
    "mousocoreworker.exe": ("⬇ Windows Update sprawdza aktualizacje (MoUsoCoreWorker.exe).",
                            "⬇ Windows Update is checking for updates (MoUsoCoreWorker.exe)."),
}

class ProactiveMonitor:
    """
    Background monitor that analyses system state and pushes
    contextual alerts/tips to the hck_GPT panel.
    """

    def __init__(self) -> None:
        self._push_fn:      Optional[Callable[[str], None]] = None
        self._hot_fn:       Optional[Callable[[str], None]] = None
        self._hot_clear_fn: Optional[Callable[[], None]]    = None
        register_component("hck_gpt.proactive_monitor", self, STATUS_OK)
        self._banner_fn: Optional[Callable[[str], None]] = None
        self._lang:      str  = "en"   # matches panel default; updated on first user message
        self._thread:    Optional[threading.Thread] = None
        self._running:   bool = False

        # State tracking
        self._last_alert:  dict[str, float] = {}  # event_type -> last sent ts
        self._cpu_high_cnt: int = 0
        self._ram_crit_cnt: int = 0   # consecutive RAM-critical readings
        self._cpu_temp_high_cnt: int = 0  # consecutive high-temp readings
        self._session_start = time.time()
        self._session_long_alerted = False
        self._digest_suggested = False
        self._morning_brief_sent = False
        self._idle_tip_idx = 0

        # Problem anchor - tracks problems that were active so we can notify when resolved
        self._was_cpu_high:  bool = False
        self._was_ram_crit:  bool = False
        self._recovery_notified: dict[str, bool] = {}

        # Process spike tracking - {proc_name: last_alert_ts}
        self._proc_spike_last: dict[str, float] = {}

        # Session budget - CHI 2025: cap unsolicited alerts to avoid annoyance
        # Tracks timestamps of each push in a rolling 30-min window
        self._budget_log: List[float] = []
        self._last_signature: Dict[str, float] = {}

        # Settings are read from the existing app_settings.json. The mtime
        # cache keeps each 45-second check cheap while making UI changes live.
        self._settings_cache: Dict[str, Any] = {}
        self._settings_mtime: float = -1.0

        # GamingToastWatcher is the sole process detector. It sends start/end
        # events here; this tracker only stores bounded evidence and samples.
        self._game_sessions = GameSessionTracker()
        self._game_lock = threading.RLock()

        # User-active flag - set True when panel receives user input recently
        # Allows softer alert tone when user is already in conversation
        self._user_active: bool = False
        self._user_active_until: float = 0.0

        # DeepMonitor state
        self._dm_check_tick: int = 0
        self._dm_cpu_temp_crit_cnt: int = 0
        self._dm_gpu_temp_crit_cnt: int = 0
        self._dm_healthy_report_due: bool = True

        # Voltage monitoring state
        self._volt_check_tick: int  = 0        # run voltage check every 4 main cycles (~3 min)
        self._was_volt_anomaly: bool = False   # for clear-on-recovery tracking

        # Programs posing as Windows processes, said once per run and file
        self.seen_impostors: set = set()

        # Learning-engine announcements (one-time, positive)
        self._milestones_announced: Optional[dict] = None  # lazy-loaded from cache
        self._volt_new_normal_announced: set = set()       # rails announced this session

    def set_user_active(self) -> None:
        """Call when user sends a message - suppresses redundant alerts for 5 min."""
        self._user_active = True
        self._user_active_until = time.time() + 300

    def _is_user_active(self) -> bool:
        if self._user_active and time.time() < self._user_active_until:
            return True
        self._user_active = False
        return False

    # ── Registration ──────────────────────────────────────────────────────────

    def register_push(self, fn: Callable[[str], None]) -> None:
        """Register callback for in-chat messages (must be thread-safe)."""
        self._push_fn = fn

    def register_hot(self, fn: Callable[[str], None]) -> None:
        """Register callback for HOT strip (RAM/CPU/GPU critical alerts).
        These are shown only in the red strip, never as chat messages."""
        self._hot_fn = fn

    def register_hot_clear(self, fn: Callable[[], None]) -> None:
        """Register callback to clear the HOT strip when metrics normalize."""
        self._hot_clear_fn = fn

    def register_banner(self, fn: Callable[[str], None]) -> None:
        """Register callback for banner status text updates."""
        self._banner_fn = fn

    def set_language(self, lang: str) -> None:
        self._lang = lang if lang in ("pl", "en") else "pl"

    # ── Start / stop ──────────────────────────────────────────────────────────

    def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(
            target=self._loop, daemon=True, name="hck_proactive"
        )
        self._thread.start()

    def stop(self) -> None:
        self._running = False

    # ── Main loop ─────────────────────────────────────────────────────────────

    def _loop(self) -> None:
        # Initial delay - let the app fully load first
        time.sleep(60)
        tip_counter = 0

        # Morning brief: send once at first check if it's a fresh daily session
        self._maybe_morning_brief()

        while self._running:
            try:
                # Fold new snapshots into the learning engines every cycle so the
                # baselines accumulate continuously while the app runs - not only
                # when the user opens Monitoring or asks hck_GPT about temps.
                self._learning_tick()
                from core import bench_state
                if bench_state.active():        # the user runs a benchmark: that load is no news
                    self._cpu_high_cnt = 0
                    time.sleep(CHECK_INTERVAL_S)
                    continue
                self._check_system()
                self._update_game_sessions()
                tip_counter += 1
                self._dm_check_tick += 1
                # DeepMonitor sensor check every 3 main cycles (~2 min 15 sec)
                if self._sensors_due(self._dm_check_tick):
                    self._check_deepmonitor()
                # Voltage check every 4 cycles (~3 min - less frequent, heavy DB query)
                self._volt_check_tick += 1
                if self._volt_check_tick % 4 == 0:
                    self._check_voltage_rails()
                # Show idle tip every ~8 checks (~6 min) when system is healthy
                if tip_counter % 8 == 0:
                    self._maybe_idle_tip()
                # Suggest session digest every ~26 checks (~20 min) for long sessions
                if tip_counter % 26 == 0:
                    self._maybe_digest_suggestion()
                # A program under the name of a Windows process (~every 3 min)
                if tip_counter % 4 == 1:
                    self._check_impostors()
                # Announce a learning milestone when a bucket hits full calibration
                if tip_counter % 6 == 0:
                    self._check_learning_milestones()
                # Load trend from the history (~every 30 min, first at ~4 min)
                if tip_counter % 40 == 5:
                    self._maybe_history_trend()
                    self._maybe_temp_drift()
                    self._maybe_memory_integrity_note()
            except Exception:
                pass
            time.sleep(CHECK_INTERVAL_S)

    def impostor_message(self, f) -> str:
        """What it is, why it matters, what to do. No "virus found": a name in
        the wrong folder is a reason to look, not a proof."""
        folder = os.path.dirname(f.exe) or f.exe
        if self._lang == "pl":
            same = f"{f.name} używa nazwy procesu Windows" if f.name == f.expected_vendor else f"{f.name} wygląda jak {f.expected_vendor}, ale nim nie jest"
            return (f"hck_GPT: ⚠ {same}, a działa z folderu {folder}. Prawdziwy mieszka w folderze Windows. "
                    "To jeszcze nie dowód na wirusa, ale warto sprawdzić:\n"
                    "1. Otwórz ten folder i zobacz, czy znasz program.\n"
                    "2. Kliknij plik prawym przyciskiem i wybierz skanowanie Microsoft Defenderem.\n"
                    f"3. Jeśli go nie znasz, zakończ go w Centrum procesów (PID {f.pid}). [-> Process Center]")
        same = f"{f.name} uses the name of a Windows process" if f.name == f.expected_vendor else f"{f.name} looks like {f.expected_vendor}, but it is not"
        return (f"hck_GPT: ⚠ {same}, and it runs from {folder}. The real one lives in the Windows folder. "
                "That is no proof of a virus yet, but worth a look:\n"
                "1. Open that folder and see whether you know the program.\n"
                "2. Right-click the file and scan it with Microsoft Defender.\n"
                f"3. If you do not know it, end it in the Process Center (PID {f.pid}). [-> Process Center]")

    def _check_impostors(self, simulated: bool = False) -> None:
        try:
            from core.process_guard import process_guard
            from core.simulation import ours
            for f in process_guard.impostors():
                where = f.exe.lower()
                if where in self.seen_impostors or (ours(f.exe) and not simulated):
                    continue
                self.seen_impostors.add(where)
                self._dispatch_candidate("impostor", self.impostor_message(f), {"name": f.name, "pid": f.pid}, count_budget=False)
        except Exception:
            pass

    def _sensors_due(self, tick: int) -> bool:
        """Every third look, or the very next one after a critical reading: the
        second look that confirms it came only two minutes later (2026-12-19)."""
        return (tick % DM_CHECK_INTERVAL == 0 or self._dm_cpu_temp_crit_cnt > 0
                or self._dm_gpu_temp_crit_cnt > 0)

    def _learning_tick(self) -> None:
        """Continuously fold new snapshots into the learning engines.
        maybe_rebuild() self-throttles (~5 min), matching the snapshot cadence,
        so this is cheap to call every cycle."""
        try:
            from core.thermal_baseline import thermal_baseline
            thermal_baseline.maybe_rebuild()
        except Exception:
            pass
        try:
            from core.voltage_analyzer import voltage_analyzer
            voltage_analyzer.maybe_rebuild()
        except Exception:
            pass

    # ── History trend: "your CPU has been running higher for 2 days" ──────────
    # (2026-11-16) Compares the last 1-3 days with the 14 before them, using
    # hck_stats_engine.history. One note per component per calendar day at
    # most, remembered across restarts; the link opens Activity Memory.

    _TREND_COMP = {"cpu": "CPU", "ram": "RAM", "gpu": "GPU"}

    def _trend_path(self) -> str:
        from utils.paths import APP_DIR
        return os.path.join(APP_DIR, "data", "cache", "history_trend_notes.json")

    def history_trend_candidate(self, now: Optional[float] = None):
        """(component, result) with the biggest notable rise, or None."""
        try:
            from hck_stats_engine import history
        except Exception:
            return None
        best = None
        for comp in ("cpu", "ram", "gpu"):
            for days in (1, 2, 3):
                r = history.recent_vs_usual(comp, recent_days=days,
                                            usual_days=14, now=now)
                if r.get("notable") and (best is None or r["delta"] > best[1]["delta"]):
                    best = (comp, r)
        return best

    def history_trend_message(self, comp: str, r: Dict[str, Any]) -> str:
        name = self._TREND_COMP[comp]
        d, rec, usual = r["recent_days"], r["recent_avg"], r["usual_avg"]
        if self._lang == "pl":
            span = "od wczoraj" if d == 1 else f"od {d} dni"
            return (f"{name} {span} pracuje średnio na {rec:.0f}%, a przez "
                    f"poprzednie 2 tygodnie było to {usual:.0f}%. Zobacz, kiedy "
                    f"to się zaczęło i co wtedy działało: [-> Historia {name}]")
        span = "since yesterday" if d == 1 else f"for the last {d} days"
        return (f"Your {name} has averaged {rec:.0f}% {span}, against "
                f"{usual:.0f}% over the 2 weeks before. See when it started "
                f"and what was running: [-> {name} History]")

    def _maybe_memory_integrity_note(self) -> None:
        """Windows turned Memory Integrity on or off (core/memory_integrity,
        2026-12-05): said once when the change is seen, and once more when
        the games played on both sides show what it cost."""
        try:
            from core.memory_integrity import last_change, report, describe_games
            ch = last_change()
            if not ch:
                return
            from utils.prefs_io import load_json, update_json
            seen = load_json(self._trend_path(), {}) or {}
            key = round(float(ch["ts"]), 1)
            pl = self._lang == "pl"
            on = ch.get("after") == "on"
            if seen.get("hvci_change") != key:
                if on:
                    msg = ("hck_GPT: Windows włączył Integralność pamięci (Izolacja rdzenia). Chroni jądro "
                           "przed podmienionymi sterownikami, ale w grach potrafi zabrać kilka % FPS. "
                           "Porównam Twoje gry przed i po, gdy zbiorę kilka sesji z pomiarem FPS. "
                           "Zapytaj 'integralność pamięci'." if pl else
                           "hck_GPT: Windows turned Memory Integrity (Core isolation) on. It keeps tampered "
                           "drivers out of the kernel, but can cost a few % FPS in games. I will compare your "
                           "games before and after once a few sessions with FPS are recorded. "
                           "Ask 'memory integrity'.")
                else:
                    msg = ("hck_GPT: Integralność pamięci jest teraz wyłączona. Porównam FPS w Twoich grach "
                           "przed i po." if pl else
                           "hck_GPT: Memory Integrity is now off. I will compare FPS in your games before and after.")
                if self._dispatch_candidate("memory_integrity", msg, {"after": ch.get("after")}):
                    update_json(self._trend_path(), hvci_change=key)
                return
            if seen.get("hvci_result") == key:
                return
            games = report().get("games") or []
            if not games:
                return
            body = "; ".join(describe_games(games, self._lang, n=3))
            msg = (f"hck_GPT: Integralność pamięci {'włączona' if on else 'wyłączona'}, Twoje gry przed i po: "
                   f"{body}. Szczegóły: zapytaj 'integralność pamięci'." if pl else
                   f"hck_GPT: Memory Integrity {'on' if on else 'off'}, your games before and after: "
                   f"{body}. Details: ask 'memory integrity'.")
            if self._dispatch_candidate("memory_integrity", msg, {"games": len(games)}):
                update_json(self._trend_path(), hvci_result=key)
        except Exception:
            pass

    def _maybe_history_trend(self) -> None:
        if self._is_user_active():
            return
        cand = self.history_trend_candidate()
        if not cand:
            return
        comp, r = cand
        import datetime
        today = datetime.date.today().isoformat()
        try:
            from utils.prefs_io import load_json, update_json
            seen = load_json(self._trend_path(), {}) or {}
            if seen.get(comp) == today:
                return
        except Exception:
            return
        msg = self.history_trend_message(comp, r)
        if self._dispatch_candidate("history_trend", msg,
                                    {"component": comp, **r}):
            try:
                update_json(self._trend_path(), **{comp: today})
            except Exception:
                pass

    def _maybe_temp_drift(self, now: Optional[float] = None) -> bool:
        """A part running warmer than its own usual at the same load
        (core/history_alert.py, 2026-12-07): the warmest one, once a day per
        part, never while the user is chatting."""
        if self._is_user_active():
            return False
        try:
            from core import history_alert as ha
            found = ha.drift(now=now).get("findings") or []
        except Exception:
            return False
        if not found:
            return False
        import datetime
        today = datetime.date.today().isoformat()
        try:
            from utils.prefs_io import load_json, update_json
            seen = load_json(self._trend_path(), {}) or {}
        except Exception:
            return False
        for f in found:
            key = "drift:" + f["key"]
            if seen.get(key) == today:
                continue
            lang = "pl" if self._lang == "pl" else "en"
            msg = "hck_GPT: " + ha.message(f, lang) + _t_drift_link(lang)
            if self._dispatch_candidate("temp_drift", msg, dict(f)):
                try:
                    update_json(self._trend_path(), **{key: today})
                except Exception:
                    pass
                return True
            return False
        return False

    # ── Learning-milestone announcements (one-time, positive) ──────────────────

    def _milestones_path(self) -> str:
        from utils.paths import APP_DIR
        return os.path.join(APP_DIR, "data", "cache", "learning_milestones.json")

    def _load_milestones(self) -> dict:
        if self._milestones_announced is not None:
            return self._milestones_announced
        data = {}
        try:
            with open(self._milestones_path(), encoding="utf-8") as f:
                loaded = json.load(f)
            if isinstance(loaded, dict):
                data = loaded
        except Exception:
            data = {}
        self._milestones_announced = data
        return data

    def _save_milestones(self) -> None:
        try:
            from utils.prefs_io import save_json
            save_json(self._milestones_path(), self._milestones_announced or {})
        except Exception:
            pass

    def _check_learning_milestones(self) -> None:
        """Announce ONCE when a workload bucket reaches full calibration - a
        positive, trust-building note that the learned baseline is now reliable.
        Persisted so it never repeats across restarts."""
        try:
            from core.thermal_baseline import thermal_baseline
            status = thermal_baseline.training_status()
        except Exception:
            return
        announced = self._load_milestones()
        _bk_pl = {"idle": "bezczynności", "light": "lekkim", "medium": "średnim",
                  "heavy": "intensywnym", "gaming": "gaming"}
        _bk_en = {"idle": "idle", "light": "light", "medium": "medium",
                  "heavy": "heavy", "gaming": "gaming"}
        for bucket, info in status.items():
            level = info.get("level", "no_data")
            if _TRAIN_RANK.get(level, 0) < _TRAIN_RANK["calibrated"]:
                continue   # only celebrate full calibration
            if _TRAIN_RANK.get(announced.get(bucket, "no_data"), 0) >= _TRAIN_RANK[level]:
                continue   # already announced this level or higher
            n = int(info.get("n", 0))
            if self._lang == "pl":
                val = f"trybie {_bk_pl.get(bucket, bucket)} ({n} próbek)"
            else:
                val = f"{_bk_en.get(bucket, bucket)} workload ({n} samples)"
            self._alert("learning_milestone", val)
            announced[bucket] = level
            self._save_milestones()
            return   # one per check - avoids same-event gap hiding the next

    # ── System checks ─────────────────────────────────────────────────────────

    def _check_system(self) -> None:
        try:
            import psutil
        except ImportError:
            return

        # ── Prune _proc_spike_last to prevent unbounded memory growth ─────────
        # Over hours, short-lived processes (update helpers, installers, etc.)
        # accumulate in this dict indefinitely. Prune entries older than 1 h.
        now_prune = time.time()
        if self._proc_spike_last:
            # Keep entries for 4 h (was 1 h - too short, caused cooldown resets
            # that let System Idle Process spam every hour of a long session)
            self._proc_spike_last = {
                k: v for k, v in self._proc_spike_last.items()
                if now_prune - v < 14400
            }

        # Use interval=1 (was 2) - shorter blocking, still accurate enough
        cpu  = psutil.cpu_percent(interval=1)
        ram  = psutil.virtual_memory().percent
        freq = psutil.cpu_freq()

        # CPU - require 2 consecutive high readings before alerting
        if cpu >= CPU_CRIT_PCT:
            self._cpu_high_cnt += 1
            if self._cpu_high_cnt >= 2:
                self._alert("cpu_crit", f"{cpu:.0f}")
        elif cpu >= CPU_HIGH_PCT:
            self._cpu_high_cnt += 1
            if self._cpu_high_cnt >= 2:
                self._alert("cpu_high", f"{cpu:.0f}")
        else:
            # Reset counter faster when CPU drops clearly below threshold
            if cpu < CPU_HIGH_PCT - 10:
                self._cpu_high_cnt = 0
            else:
                self._cpu_high_cnt = max(0, self._cpu_high_cnt - 1)

        # RAM - high, measured against what is normal on THIS PC (2026-11-16).
        # On an 8 GB machine 85-92 % is everyday; the long test got "RAM at
        # 90%" nine times in two hours. With a learned norm the alert comes
        # only above it, and once a day a single note explains the norm.
        # 2026-12-05: when high RAM is this PC's everyday state (above 75% for
        # half the time or more, core/standing_issues), "RAM at 90%" is not
        # news: it stays quiet below the critical line and a standing note
        # comes once a week instead (25 such alerts in Marcin's six days).
        if ram >= RAM_HIGH_PCT and ram < RAM_CRIT_PCT:
            standing = self._ram_standing()
            norm = self._ram_norm()
            if standing:
                self._maybe_standing_note(standing)
            elif norm is None or ram > norm["p95"] + 3:
                self._alert("ram_high", f"{ram:.0f}")
            else:
                self._maybe_ram_norm_note(norm)

        # A low clock at idle is normal power saving. Only flag a severe clock
        # deficit while total CPU load is high.
        if freq and freq.max and freq.current and freq.max > 0:
            ratio = freq.current / freq.max
            if cpu >= 70 and ratio < THROTTLE_RATIO:
                self._alert("throttle", f"{ratio*100:.0f}")

        # Low space: said once per drive and episode, nothing deleted
        # (core/space_reminder.py, 2026-11-21). Replaces two alerts that
        # repeated every 5 minutes under 4 GB.
        try:
            if time.time() - getattr(self, "_space_ts", 0) < 300:
                raise StopIteration
            self._space_ts = time.time()
            from core.space_reminder import check as _space_check
            _space_check(self._lang, say=lambda m: self._dispatch_candidate(
                "disk_low", m, {"source": "space_reminder"}))
        except Exception:
            pass

        # RAM critical -> HOT strip only (never to chat)
        if ram >= RAM_CRIT_PCT:
            self._ram_crit_cnt += 1
            if self._ram_crit_cnt >= 2:
                self._push_hot_ram(ram)
        else:
            if self._ram_crit_cnt >= 2:
                self._clear_hot()   # RAM back to normal -> clear HOT strip
            # Reset immediately - decrementing 1-per-tick caused a multi-minute
            # recovery delay if RAM had been critical for a long time.
            self._ram_crit_cnt = 0

        # GPU temperature spike + sustained CPU temp
        try:
            from hck_gpt.context.system_context import system_context
            snap = system_context.snapshot(force=True)
            gpu_temp = snap.get("gpu_temp", None)
            if gpu_temp and gpu_temp > 87:
                self._alert("gpu_temp_spike", f"{gpu_temp:.0f}")

            cpu_temp = (snap.get("cpu_temp", None)
                        if snap.get("cpu_temp_src") == "sensor" else None)
            verdict, _ = self._thermal_verdict(cpu_temp) if cpu_temp else (None, "")
            _hot = ((verdict in ("high", "critical")) if verdict is not None
                    else bool(cpu_temp and cpu_temp > 82))
            if _hot:
                self._cpu_temp_high_cnt += 1
                # Only alert after 3 consecutive high readings (~2+ min sustained)
                if self._cpu_temp_high_cnt >= 3:
                    self._alert("temp_sustained", f"{cpu_temp:.0f}")
            else:
                self._cpu_temp_high_cnt = max(0, self._cpu_temp_high_cnt - 1)
        except Exception:
            pass

        # Process anomaly - new heavy process detection
        # System Idle Process and kernel pseudo-processes are filtered out -
        # their high CPU% is normal/meaningless and would spam the user.
        try:
            import psutil as _ps
            now = time.time()
            # Whole-machine scale (2026-07-18): raw cpu_percent is per-core,
            # so one busy thread on a 12-thread CPU read "100%" and tripped
            # the 30% spike alert while the machine idled at 8%.
            _nc = _ps.cpu_count(logical=True) or 1
            from utils.process_table import Load
            if getattr(self, "_proc_load", None) is None:
                self._proc_load = Load()
            rows = self._proc_load.look()
            if rows is None:
                rows = [(p.info["pid"], p.info["name"], p.info["cpu_percent"] or 0.0, 0)
                        for p in _ps.process_iter(["name", "pid", "cpu_percent"])]
            for pid, pname, pcpu, _ram in rows:
                try:
                    pid, pname, pcpu = pid or 0, pname or "", pcpu / _nc
                    # Filter: PID 0 and known non-actionable processes
                    if pid == 0 or pname.lower() in _PROC_SPIKE_IGNORE:
                        continue
                    if pcpu < PROC_SPIKE_PCT:
                        continue
                    if pname.lower().startswith(("pc workman", "pc_workman")) \
                            or _is_own_process(_ps.Process(pid)):
                        continue
                    # A game working hard is the point of the game, not an
                    # anomaly ("Spotted BeamNG.drive using significant CPU.
                    # Expected?" in the long test, 2026-11-16). Game sessions
                    # get their own recap instead.
                    try:
                        from core.game_detect import is_game
                        if is_game(pname, pid=pid):
                            continue
                    except Exception:
                        pass
                    last_spike = self._proc_spike_last.get(pname, 0)
                    gap = (PROC_KNOWN_MIN_GAP if pname.lower() in _KNOWN_BUSY
                           else PROC_SPIKE_MIN_GAP)
                    if now - last_spike < gap:
                        continue
                    self._proc_spike_last[pname] = now
                    self._alert("process_spike", pname)
                    break   # only one alert per check cycle
                except Exception:
                    continue
        except Exception:
            pass

        # Long session
        uptime_h = (time.time() - self._session_start) / 3600
        if uptime_h > 8 and not self._session_long_alerted:
            self._session_long_alerted = True
            self._alert("long_session", f"{uptime_h:.0f}")

        # ── Problem anchor - notify when issue resolves ───────────────────────
        # "Back to normal" only once the load has really settled (below
        # CPU_CALM_PCT), and it counts against the budget. It used to fire at
        # CPU_HIGH_PCT - 10 = 75 % outside the budget: in a game the load
        # swings 75-85 %, so the long test got "CPU back to normal - now 75%.
        # Problem resolved." four times in an hour.
        if self._was_cpu_high and cpu < CPU_CALM_PCT:
            if not self._recovery_notified.get("cpu"):
                self._recovery_notified["cpu"] = True
                self._was_cpu_high = False
                # at most once in 30 minutes: the fourth long test got it
                # three times in eight minutes (2026-11-17)
                _last_rec = getattr(self, "_last_recovery_ts", 0.0)
                if time.time() - _last_rec < 1800:
                    lang = None
                else:
                    self._last_recovery_ts = time.time()
                    lang = self._lang
                if lang:
                    msg = (f"hck_GPT: ✓ CPU się uspokoiło - teraz {cpu:.0f}%."
                           if lang == "pl" else
                           f"hck_GPT: ✓ CPU has settled - now {cpu:.0f}%.")
                    self._dispatch_candidate(
                        "recovery", msg, {"metric": "cpu", "value": cpu},
                    )
        elif cpu >= CPU_HIGH_PCT:
            self._was_cpu_high = True
            self._recovery_notified["cpu"] = False

        if self._was_ram_crit and ram < RAM_HIGH_PCT - 5:
            if not self._recovery_notified.get("ram"):
                self._recovery_notified["ram"] = True
                self._was_ram_crit = False
                self._clear_hot()   # RAM resolved -> clear HOT strip silently
        elif ram >= RAM_CRIT_PCT:
            self._was_ram_crit = True
            self._recovery_notified["ram"] = False

        # Banner: always update with current state
        self._update_banner(cpu, ram)

    # ── Alert dispatch ────────────────────────────────────────────────────────

    def _app_settings(self) -> Dict[str, Any]:
        try:
            from utils.paths import APP_DIR
            path = os.path.join(APP_DIR, "settings", "app_settings.json")
            mtime = os.path.getmtime(path)
            if mtime != self._settings_mtime:
                with open(path, "r", encoding="utf-8") as handle:
                    loaded = json.load(handle)
                self._settings_cache = loaded if isinstance(loaded, dict) else {}
                self._settings_mtime = mtime
        except Exception:
            if self._settings_mtime < 0:
                self._settings_cache = {}
        return dict(self._settings_cache)

    def proactive_mode(self) -> str:
        return ProactivePolicy.normalize_mode(
            str(self._app_settings().get("gpt_proactive_mode", "balanced"))
        )

    @staticmethod
    def _message_signature(event_type: str, msg: str) -> str:
        compact = " ".join((msg or "").lower().split())
        return f"{event_type}|{compact[:260]}"

    def _signature_is_fresh(self, signature: str,
                            now: Optional[float] = None) -> bool:
        ts = time.time() if now is None else now
        self._last_signature = {
            key: value for key, value in self._last_signature.items()
            if ts - value < SESSION_WINDOW_S
        }
        return signature not in self._last_signature

    # ── Journal of unsolicited messages (2026-11-16) ─────────────────────────
    # Every message hck_GPT considered on its own: sent, or held back and why
    # (setting off, policy score, budget, duplicate). Local only, one JSON
    # line each, in data/logs/hck_gpt_proactive.jsonl. Nothing is deleted:
    # at 20 MB the file is renamed with its date and a new one starts. It is what shows whether hck_GPT talks too much or
    # says the wrong thing, which the chat window alone cannot: what was held
    # back never appears there, and the chat is gone after a restart.

    JOURNAL_MAX_BYTES = 20 * 1024 * 1024

    @staticmethod
    def _journal_path() -> str:
        from utils.paths import log_dir
        return os.path.join(log_dir(), "hck_gpt_proactive.jsonl")

    def _journal(self, event_type: str, msg: str, outcome: str,
                 score: Optional[float] = None, channel: str = "chat",
                 context: Optional[Dict[str, Any]] = None) -> None:
        try:
            path = self._journal_path()
            os.makedirs(os.path.dirname(path), exist_ok=True)
            try:
                if os.path.getsize(path) > self.JOURNAL_MAX_BYTES:
                    # kept, never deleted: the full file is renamed with its
                    # date and a new one starts
                    stamp = time.strftime("%Y%m%d-%H%M%S")
                    os.replace(path, path.replace(".jsonl", f".{stamp}.jsonl"))
            except OSError:
                pass
            row = {
                "ts": round(time.time(), 1),
                "time": time.strftime("%Y-%m-%d %H:%M:%S"),
                "channel": channel,
                "type": event_type,
                "outcome": outcome,
                "score": None if score is None else round(float(score), 3),
                "mode": self.proactive_mode(),
                "user_active": bool(self._is_user_active()),
                "lang": self._lang,
                "msg": msg,
            }
            if context:
                row["ctx"] = {k: v for k, v in context.items()
                              if isinstance(v, (int, float, str, bool))}
            with open(path, "a", encoding="utf-8") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
        except Exception:
            pass

    def _dispatch_candidate(self, event_type: str, msg: str,
                            context: Optional[Dict[str, Any]] = None,
                            urgent: bool = False,
                            count_budget: bool = True,
                            relevance: Optional[float] = None) -> bool:
        """Score, de-duplicate and dispatch one unsolicited message."""
        settings = self._app_settings()
        for _ev, _key in (("process_spike", "gpt_process_spike"),
                          ("morning_brief", "gpt_morning_brief"),
                          ("digest_suggestion", "gpt_digest"),
                          ("curiosity", "gpt_curiosity")):
            if event_type == _ev and not settings.get(_key, True):
                self._journal(event_type, msg, "held:setting_off", context=context)
                return False

        decision = ProactivePolicy.decide(
            event_type=event_type,
            mode=self.proactive_mode(),
            enabled=bool(settings.get("gpt_proactive_alerts", True)),
            urgent=urgent,
            user_active=self._is_user_active(),
            relevance=relevance,
        )
        if not decision.allowed:
            self._journal(event_type, msg, f"held:policy:{decision.reason}",
                          decision.score, context=context)
            return False
        if count_budget and not self._budget_ok(decision.urgent):
            self._journal(event_type, msg, "held:budget", decision.score,
                          context=context)
            return False
        if not self._day_budget_ok(event_type, decision.urgent):
            self._journal(event_type, msg, "held:day", decision.score,
                          context=context)
            return False
        signature = self._message_signature(event_type, msg)
        if not decision.urgent and not self._signature_is_fresh(signature):
            self._journal(event_type, msg, "held:duplicate", decision.score,
                          context=context)
            return False

        self._push(msg)
        self._journal(event_type, msg, "sent", decision.score, context=context)
        self._count_day()
        now = time.time()
        self._last_signature[signature] = now
        if count_budget and not decision.urgent:
            self._budget_log.append(now)
        try:
            from hck_gpt.memory.session_memory import session_memory
            session_memory.set_last_proactive(msg, {
                "type": event_type,
                "score": decision.score,
                "mode": self.proactive_mode(),
                **(context or {}),
            })
        except Exception:
            pass
        return True

    # ── RAM norm of this PC (2026-11-16) ──────────────────────────────────────

    RAM_NORM_MIN_HOURS = 3.0
    _ram_norm_cache = (0.0, None)

    def _ram_norm(self):
        """{"avg", "p95", "hours"} of RAM use over the last 7 days, or None
        while there are fewer than RAM_NORM_MIN_HOURS recorded. Cached 30 min."""
        at, val = self._ram_norm_cache
        if time.time() - at < 1800:
            return val
        val = None
        try:
            from hck_stats_engine import history
            now = time.time()
            st = history.stats("ram", now - 7 * 86400, now)
            if st.get("has_data") and st["recorded_hours"] >= self.RAM_NORM_MIN_HOURS:
                val = {"avg": st["avg"], "p95": st["p95"], "hours": st["recorded_hours"]}
        except Exception:
            val = None
        self._ram_norm_cache = (time.time(), val)
        return val

    def ram_norm_message(self, norm) -> str:
        try:
            import psutil
            gb = psutil.virtual_memory().total / 1024 ** 3
            gb_txt = f"{gb:.0f} GB"
        except Exception:
            gb_txt = ""
        avg, p95 = norm["avg"], norm["p95"]
        if self._lang == "pl":
            return (f"hck_GPT: RAM na tym komputerze zwykle pracuje na {avg:.0f}%, "
                    f"a przez 95% czasu do {p95:.0f}%"
                    + (f" (masz {gb_txt})" if gb_txt else "") + ". To jego "
                    "codzienność, nie awaria, więc nie będę o tym przypominać co "
                    "chwilę - odezwę się, gdy wyjdzie ponad tę normę. Najwięcej da "
                    "dołożenie pamięci: [-> Upgrade Readiness]")
        return (f"hck_GPT: RAM on this PC usually runs at {avg:.0f}%, and 95% of "
                f"the time stays under {p95:.0f}%"
                + (f" (you have {gb_txt})" if gb_txt else "") + ". That is its "
                "everyday level, not a fault, so I will not keep repeating it - "
                "I will speak up when it goes above that. More memory is what "
                "helps most: [-> Upgrade Readiness]")

    def _maybe_ram_norm_note(self, norm) -> None:
        """The norm explained once a day at most (remembered across restarts)."""
        import datetime
        today = datetime.date.today().isoformat()
        try:
            from utils.prefs_io import load_json, update_json
            seen = load_json(self._trend_path(), {}) or {}
            if seen.get("ram_norm") == today:
                return
        except Exception:
            return
        if self._dispatch_candidate("ram_norm", self.ram_norm_message(norm),
                                    {"avg": norm["avg"], "p95": norm["p95"]}):
            try:
                update_json(self._trend_path(), ram_norm=today)
            except Exception:
                pass

    def _ram_standing(self):
        try:
            from core.standing_issues import ram_issue
            return ram_issue()
        except Exception:
            return None

    def _maybe_standing_note(self, issue) -> None:
        """The standing RAM item, once every STANDING_NOTE_EVERY_DAYS days
        (remembered across restarts)."""
        try:
            from utils.prefs_io import load_json, update_json
            seen = load_json(self._trend_path(), {}) or {}
            last = float(seen.get("ram_standing_ts", 0) or 0)
        except Exception:
            return
        from core.clock import since
        if since(last) < STANDING_NOTE_EVERY_DAYS * 86400:
            return
        try:
            from core.standing_issues import line
            msg = "hck_GPT: " + line(issue, self._lang)
        except Exception:
            return
        if self._dispatch_candidate("ram_norm", msg,
                                    {"standing": "ram", "share75": issue.get("share75")}):
            try:
                update_json(self._trend_path(), ram_standing_ts=time.time())
            except Exception:
                pass

    def _push_hot_ram(self, ram: float) -> None:
        """Send RAM critical alert to HOT strip only - never to chat."""
        lang = self._lang
        if lang == "pl":
            if ram >= 95:
                msg = f"RAM na {ram:.0f}% - krytyczne! Zamknij programy lub uruchom RAM Flush."
            else:
                msg = f"RAM na {ram:.0f}% - system może siegn po plik wymiany."
        else:
            if ram >= 95:
                msg = f"RAM at {ram:.0f}% - critical! Close apps or run RAM Flush."
            else:
                msg = f"RAM at {ram:.0f}% - may start using page file."
        # the strip is updated in place every check; journal what changes
        if msg != getattr(self, "_last_hot_msg", None):
            self._journal("hot_ram", msg, "sent", channel="hot", context={"ram": ram})
            self._last_hot_msg = msg
        if self._hot_fn:
            try: self._hot_fn(msg)
            except Exception: pass

    def _clear_hot(self) -> None:
        """Tell the HOT strip to clear itself."""
        self._last_hot_msg = None
        if self._hot_clear_fn:
            try: self._hot_clear_fn()
            except Exception: pass

    def _day_count(self) -> int:
        """Chat messages sent today. Read once from the journal so a restart
        does not start the day from zero."""
        today = time.strftime("%Y-%m-%d")
        if getattr(self, "_day_key", None) != today:
            self._day_key, self._day_sent = today, 0
            try:
                path = self._journal_path()
                start = time.mktime(time.strptime(today, "%Y-%m-%d"))
                if path and os.path.exists(path):
                    with open(path, encoding="utf-8") as f:
                        for ln in f:
                            try:
                                row = json.loads(ln)
                            except Exception:
                                continue
                            if (row.get("outcome") == "sent" and row.get("channel", "chat") == "chat"
                                    and float(row.get("ts", 0)) >= start):
                                self._day_sent += 1
            except Exception:
                pass
        return self._day_sent

    def _count_day(self) -> None:
        self._day_count()
        self._day_sent += 1

    def _day_budget_ok(self, event_type: str, urgent: bool = False) -> bool:
        """Soft day line: past DAY_SOFT_BUDGET only urgent and KEY messages."""
        if urgent or event_type in KEY_EVENTS:
            return True
        return self._day_count() < DAY_SOFT_BUDGET

    def _budget_ok(self, urgent: bool = False) -> bool:
        """Session budget check - CHI 2025: max 3 unsolicited alerts per 30-min window."""
        if urgent:
            return True   # critical alerts always bypass budget
        now = time.time()
        # prune entries older than SESSION_WINDOW_S
        self._budget_log = [t for t in self._budget_log
                            if now - t < SESSION_WINDOW_S]
        return len(self._budget_log) < SESSION_BUDGET

    def _alert(self, event_type: str, val: str, urgent: bool = False) -> None:
        now = time.time()
        last = self._last_alert.get(event_type, 0)
        effective_urgent = urgent or event_type in ProactivePolicy._URGENT
        gap = MIN_GAP_SAME_S // 2 if effective_urgent else MIN_GAP_SAME_S
        from core.clock import since
        if since(last, now) < gap:
            return

        # Context-aware: if user is actively chatting, skip non-urgent low alerts
        if self._is_user_active() and not effective_urgent:
            if event_type in ("cpu_high", "ram_high", "long_session",
                              "process_spike", "temp_sustained"):
                return  # don't interrupt active conversation with minor alerts

        pool = _MSGS.get(event_type, {}).get(self._lang, [])
        if not pool:
            return

        msg = random.choice(pool).format(val=val)
        if event_type == "process_spike":
            # Windows' own busy processes get the explanation instead of a
            # question nobody can answer ("SearchIndexer.exe - accidental or
            # planned?", third long test, 2026-11-17)
            known = _KNOWN_BUSY.get((val or "").lower())
            if known:
                msg = "hck_GPT: " + (known[0] if self._lang != "en" else known[1])
        if self._dispatch_candidate(
                event_type, msg, {"val": val}, urgent=effective_urgent):
            self._last_alert[event_type] = now
            try:
                from hck_gpt.memory.session_memory import session_memory
                session_memory.record_event(event_type, f"{val}")
            except Exception:
                pass

    def _maybe_idle_tip(self) -> None:
        """Push a helpful tip when system is calm."""
        try:
            import psutil
            cpu = _cpu_pct("proactive")
            ram = psutil.virtual_memory().percent
            if cpu > 60 or ram > 80:
                return  # not idle enough
        except Exception:
            return

        if self._is_user_active():
            return

        # a few a day, spaced out (2026-12-05)
        today = time.strftime("%Y-%m-%d")
        if getattr(self, "_tip_quota_day", "") != today:
            self._tip_quota_day, self._tips_today, self._tip_procs = today, 0, set()
        if self._tips_today >= IDLE_TIPS_PER_DAY:
            return
        if time.time() - getattr(self, "_last_tip_ts", 0.0) < IDLE_TIP_MIN_GAP_S:
            return

        if self._maybe_curiosity():
            self._last_tip_ts = time.time()     # the next tip waits its usual gap
            return

        meta = {"type": "idle_tip"}
        msg = None
        # Every third calm-system tip is built from current facts. This makes
        # proactivity mention a real app/game and real metrics without turning
        # every 45-second sample into chat spam.
        if self._idle_tip_idx % 3 == 0:
            msg, context_meta = self._contextual_idle_tip(cpu, ram)
            if context_meta:
                # one tip per program a day ("Opera holds 2 GB", ten times)
                proc = context_meta.get("process")
                if proc and proc in self._tip_procs:
                    msg, context_meta = None, None
                else:
                    meta.update(context_meta)
        if not msg:
            tips = _IDLE_TIPS.get(self._lang, _IDLE_TIPS.get("pl", []))
            if not tips:
                return
            # each static tip at most once a day ("wpisz 'stats'" and
            # "zapytaj 'jaki mam procesor'" came twice in an afternoon)
            today = time.strftime("%Y-%m-%d")
            if getattr(self, "_tips_day", "") != today:
                self._tips_day, self._tips_sent = today, set()
            fresh = [t for t in tips if t not in self._tips_sent]
            if not fresh:
                self._idle_tip_idx += 1
                return
            msg = fresh[self._idle_tip_idx % len(fresh)]
            self._tips_sent.add(msg)
        self._idle_tip_idx += 1
        event_type = ("context_idle_tip"
                      if meta.get("type") == "context_idle_tip" else "idle_tip")
        if self._dispatch_candidate(event_type, msg, meta):
            self._tips_today += 1
            self._last_tip_ts = time.time()
            if meta.get("process"):
                self._tip_procs.add(meta["process"])

    CURIOSITY_REPEAT_DAYS = 21

    def _maybe_curiosity(self) -> bool:
        """One true fact about this PC a day, in its own CIEKAWOSTKA strip
        (2026-12-18). The same fact does not come back for three weeks."""
        today = time.strftime("%Y-%m-%d")
        if getattr(self, "_curiosity_day", "") == today:
            return False
        if not self._app_settings().get("gpt_curiosity", True):
            return False
        self._curiosity_day = today
        try:
            from core import curiosities
            if curiosities.shown_today():
                return False
            fact = curiosities.next_fact(quiet_days=self.CURIOSITY_REPEAT_DAYS, unasked=True)
            if not fact:
                return False
            return self._dispatch_candidate("curiosity", "hck_GPT: ✦ " + curiosities.line(fact, self._lang),
                                            {"type": "curiosity", "fact": fact["id"]})
        except Exception:
            return False

    def _contextual_idle_tip(self, cpu: float, ram: float):
        """Return a calm, fact-backed tip about a real foreground-class app.

        Processes are aggregated by executable, so ten browser subprocesses
        become one useful number. Unknown/system processes are not surfaced.
        """
        try:
            import psutil
            from hck_gpt.process_library import process_library

            totals = {}
            logical = psutil.cpu_count(logical=True) or 1
            for proc in psutil.process_iter(
                    ["name", "cpu_percent", "memory_info"]):
                try:
                    exe = (proc.info.get("name") or "").strip().lower()
                    if not exe or exe in _PROC_SPIKE_IGNORE:
                        continue
                    known = process_library.get_process_info(exe)
                    if not known or known.get("category") == "system":
                        continue
                    mem = proc.info.get("memory_info")
                    ram_mb = (float(mem.rss) / 1_048_576) if mem else 0.0
                    rec = totals.setdefault(exe, {
                        "ram_mb": 0.0, "cpu": 0.0, "known": known,
                    })
                    rec["ram_mb"] += ram_mb
                    rec["cpu"] += float(proc.info.get("cpu_percent") or 0) / logical
                except Exception:
                    continue
            if not totals:
                return None, {}
            exe, rec = max(totals.items(), key=lambda item: item[1]["ram_mb"])
            # the same program at most once in 3 hours unless it grew by half
            # ("Opera trzyma X MB" five times in an afternoon, 2026-11-17)
            seen = getattr(self, "_ctx_tip_last", {})
            prev = seen.get(exe)
            if prev and time.time() - prev[0] < 3 * 3600 and rec["ram_mb"] < prev[1] * 1.5:
                return None, {}
            seen[exe] = (time.time(), rec["ram_mb"])
            self._ctx_tip_last = seen
            known = rec["known"]
            category = known.get("category") or "application"
            if rec["ram_mb"] < 150 and category != "gaming":
                return None, {}
            label = known.get("name") or exe

            if category == "gaming":
                gpu_bits = ""
                try:
                    from hck_gpt.data.live_sensors import snapshot
                    live = snapshot() or {}
                    gl = float(live.get("gpu_load", -1) or -1)
                    gt = float(live.get("gpu_temp", -1) or -1)
                    if gl >= 0:
                        gpu_bits += f" · GPU {gl:.0f}%"
                    if gt >= 0:
                        gpu_bits += f" · {gt:.0f}°C"
                except Exception:
                    pass
                msg = (
                    f"hck_GPT: 💡 Widzę uruchomione {label} ({exe}). "
                    f"System: CPU {cpu:.0f}% · RAM {ram:.0f}%{gpu_bits}. "
                    "Jeśli zaraz grasz, zapytaj „gotowy do gry”."
                    if self._lang == "pl" else
                    f"hck_GPT: 💡 I can see {label} running ({exe}). "
                    f"System: CPU {cpu:.0f}% · RAM {ram:.0f}%{gpu_bits}. "
                    "If you are about to play, ask “game ready”."
                )
            else:
                msg = (
                    f"hck_GPT: 💡 {label} ({exe}) trzyma teraz około "
                    f"{rec['ram_mb']:.0f} MB RAM. Cały system: CPU "
                    f"{cpu:.0f}% · RAM {ram:.0f}%. To obserwacja, nie alarm."
                    if self._lang == "pl" else
                    f"hck_GPT: 💡 {label} ({exe}) currently holds about "
                    f"{rec['ram_mb']:.0f} MB RAM. Whole system: CPU "
                    f"{cpu:.0f}% · RAM {ram:.0f}%. This is context, not an alert."
                )
            return msg, {
                "type": "context_idle_tip",
                "process": exe,
                "application": label,
                "category": category,
                "process_ram_mb": round(rec["ram_mb"]),
                "process_cpu_pct": round(rec["cpu"], 1),
                "cpu_pct": round(cpu, 1),
                "ram_pct": round(ram, 1),
            }
        except Exception:
            return None, {}

    def _update_banner(self, cpu: float, ram: float) -> None:
        if not self._banner_fn:
            return
        try:
            lang = self._lang

            # Collect temperatures for banner (best-effort, non-blocking)
            temp_str = ""
            try:
                from hck_gpt.data.live_sensors import snapshot as _live_snapshot
                live = _live_snapshot()
                ct = live.get("cpu_temp", -1)
                gt = live.get("gpu_temp", -1)
                parts = []
                if ct and ct > 0:
                    label = "CPU " if live.get("cpu_temp_src") == "sensor" else "CPU ~"
                    parts.append(f"{label}{ct:.0f}°C")
                if gt and gt > 0:
                    parts.append(f"GPU {gt:.0f}°C")
                if parts:
                    temp_str = "  " + "  ".join(parts)
            except Exception:
                pass

            if cpu >= CPU_CRIT_PCT:
                status = (f"⚠ CPU KRYTYCZNE {cpu:.0f}%{temp_str}"
                          if lang == "pl" else
                          f"⚠ CPU CRITICAL {cpu:.0f}%{temp_str}")
            elif cpu >= CPU_HIGH_PCT:
                status = (f"CPU {cpu:.0f}% - wysokie{temp_str}"
                          if lang == "pl" else
                          f"CPU {cpu:.0f}% - high load{temp_str}")
            elif ram >= RAM_CRIT_PCT:
                status = (f"⚠ RAM KRYTYCZNE {ram:.0f}%{temp_str}"
                          if lang == "pl" else
                          f"⚠ RAM CRITICAL {ram:.0f}%{temp_str}")
            elif ram >= RAM_HIGH_PCT:
                status = (f"RAM {ram:.0f}% - mało pamięci{temp_str}"
                          if lang == "pl" else
                          f"RAM {ram:.0f}% - low memory{temp_str}")
            else:
                status = f"CPU {cpu:.0f}%  RAM {ram:.0f}%{temp_str}  - OK"

            self._banner_fn(status)
        except Exception:
            pass

    def _maybe_morning_brief(self) -> None:
        """Send a greeting on the first daily session (once per calendar day)."""
        if self._morning_brief_sent:
            return
        import datetime
        hour = datetime.datetime.now().hour
        # Only surface a morning brief between 06:00 and 12:00
        if not (6 <= hour < 12):
            self._morning_brief_sent = True   # mark sent so we don't retry later today
            return
        self._morning_brief_sent = True

        # Try to include yesterday's peak CPU as context
        try:
            from hck_stats_engine import query_api
            peak = query_api.get_yesterday_peak_cpu()
            val = f"CPU peak {peak:.0f}%" if peak else "all quiet"
        except Exception:
            val = "all quiet"

        pool = _MSGS.get("morning_brief", {}).get(self._lang, [])
        if pool:
            msg = random.choice(pool).format(val=val)
            self._dispatch_candidate(
                "morning_brief", msg, {"summary": val}, relevance=0.65)

    def _maybe_digest_suggestion(self) -> None:
        """Suggest a session digest after 2+ hours of active use."""
        if self._digest_suggested:
            return
        uptime_h = (time.time() - self._session_start) / 3600
        if uptime_h < 2.0:
            return
        # Only when system is calm (not already alerting about issues)
        try:
            import psutil
            if _cpu_pct("proactive") > 70:
                return
        except Exception:
            pass
        self._digest_suggested = True
        pool = _MSGS.get("digest_suggestion", {}).get(self._lang, [])
        if pool:
            msg = random.choice(pool).format(val=f"{uptime_h:.0f}")
            self._dispatch_candidate(
                "digest_suggestion", msg,
                {"session_hours": round(uptime_h, 1)}, relevance=0.60,
            )

    # ── DeepMonitor deep-sensor check ─────────────────────────────────────────

    def _thermal_verdict(self, cpu_temp):
        """Workload-aware CPU temp verdict from the learned baseline.
        Returns (verdict, context) where verdict is normal/elevated/high/critical,
        or (None, "") when that workload bucket isn't trained yet - the caller then
        falls back to fixed thresholds. This is what stops false alarms during
        normal gaming: 82°C is critical at idle but normal under a GPU load."""
        if not cpu_temp:
            return None, ""
        try:
            import psutil as _ps
            from core.thermal_baseline import thermal_baseline
            cpu_load = _cpu_pct("proactive")
            gpu_load = 0.0
            try:
                from hck_gpt.data.live_sensors import snapshot as _ls
                gl = _ls().get("gpu_load", -1)
                if gl is not None and gl >= 0:
                    gpu_load = float(gl)
            except Exception:
                pass
            bucket = thermal_baseline.classify(cpu_load, gpu_load)
            br = thermal_baseline.get_range(bucket)
            if not br.is_usable:
                return None, ""
            verdict = br.classify_temp(cpu_temp)
            if self._lang == "pl":
                ctx = f"{cpu_temp:.0f}°C w trybie {bucket} (norma {br.p5:.0f}-{br.p95:.0f}°C)"
            else:
                ctx = f"{cpu_temp:.0f}°C in {bucket} workload (normal {br.p5:.0f}-{br.p95:.0f}°C)"
            return verdict, ctx
        except Exception:
            return None, ""

    def _log_thermal_event(self, severity: str, ctx: str, temp: float) -> None:
        """Persist a learned-baseline thermal anomaly to the Events log with
        its workload context ('82°C in gaming workload, normal 57-71°C'), so
        the log explains WHY something was flagged. Rate-limited to one per
        10 minutes so a long hot session doesn't flood the table."""
        now = time.time()
        if now - getattr(self, "_thermal_event_last", 0.0) < 600:
            return
        self._thermal_event_last = now
        try:
            from hck_stats_engine.events import event_detector
            event_detector.log_custom_event(
                "temp_anomaly", severity,
                ctx or f"CPU {temp:.0f}°C above the learned baseline",
                metric="cpu_temp", value=temp)
        except Exception:
            pass

    def _check_deepmonitor(self) -> None:
        """
        Rich hardware check powered by LibreHardwareMonitor sensor data
        (the same data source as DeepMonitor / pro_info_table).
        Monitors: CPU/GPU temperature trends, severe throttling, multi-drive
        disk space, and fires contextual bilingual alerts.
        """
        cpu_temp = gpu_temp = None

        # ── CPU + GPU temperatures ─────────────────────────────────────────
        try:
            from hck_gpt.data.live_sensors import snapshot as _live_snapshot
            live = _live_snapshot()
            t = float(live.get("cpu_temp", -1) or -1)
            g = float(live.get("gpu_temp", -1) or -1)
            if t > 0 and live.get("cpu_temp_src") == "sensor":
                cpu_temp = t
            if g > 0:
                gpu_temp = g
        except Exception:
            pass

        # CPU temperature - workload-aware via the learned baseline; fixed-threshold
        # fallback until that workload bucket is trained.
        if cpu_temp is not None:
            verdict, ctx = self._thermal_verdict(cpu_temp)
            if verdict is not None:
                if verdict == "critical":
                    self._dm_cpu_temp_crit_cnt += 1
                    if self._dm_cpu_temp_crit_cnt >= 2:
                        self._alert("cpu_temp_crit", f"{cpu_temp:.0f}", urgent=True)
                        self._dm_healthy_report_due = True
                        self._log_thermal_event("critical", ctx, cpu_temp)
                elif verdict == "high":
                    self._dm_cpu_temp_crit_cnt = max(0, self._dm_cpu_temp_crit_cnt - 1)
                    self._alert("cpu_temp_warn", f"{cpu_temp:.0f}")
                    self._dm_healthy_report_due = True
                    self._log_thermal_event("warning", ctx, cpu_temp)
                elif verdict == "elevated":
                    self._dm_cpu_temp_crit_cnt = max(0, self._dm_cpu_temp_crit_cnt - 1)
                    self._alert("thermal_insight", ctx)
                else:
                    self._dm_cpu_temp_crit_cnt = max(0, self._dm_cpu_temp_crit_cnt - 1)
            elif cpu_temp >= DM_CPU_TEMP_CRIT:
                self._dm_cpu_temp_crit_cnt += 1
                if self._dm_cpu_temp_crit_cnt >= 2:
                    self._alert("cpu_temp_crit", f"{cpu_temp:.0f}", urgent=True)
                    self._dm_healthy_report_due = True
            elif cpu_temp >= DM_CPU_TEMP_WARN:
                self._dm_cpu_temp_crit_cnt = max(0, self._dm_cpu_temp_crit_cnt - 1)
                self._alert("cpu_temp_warn", f"{cpu_temp:.0f}")
                self._dm_healthy_report_due = True
            else:
                self._dm_cpu_temp_crit_cnt = max(0, self._dm_cpu_temp_crit_cnt - 1)

        # GPU temperature tiers
        if gpu_temp is not None:
            if gpu_temp >= DM_GPU_TEMP_CRIT:
                self._dm_gpu_temp_crit_cnt += 1
                if self._dm_gpu_temp_crit_cnt >= 2:
                    self._alert("gpu_temp_crit", f"{gpu_temp:.0f}", urgent=True)
                    self._dm_healthy_report_due = True
            elif gpu_temp >= DM_GPU_TEMP_WARN:
                self._dm_gpu_temp_crit_cnt = max(0, self._dm_gpu_temp_crit_cnt - 1)
                self._alert("gpu_temp_warn", f"{gpu_temp:.0f}")
                self._dm_healthy_report_due = True
            else:
                self._dm_gpu_temp_crit_cnt = max(0, self._dm_gpu_temp_crit_cnt - 1)

        # ── Severe CPU frequency throttle ─────────────────────────────────
        try:
            import psutil as _ps
            freq = _ps.cpu_freq()
            if freq and freq.max and freq.current:
                ratio = freq.current / freq.max
                if (_cpu_pct("proactive") >= 70
                        and ratio < DM_CPU_FREQ_DROP):
                    self._alert("cpu_freq_severe", f"{ratio*100:.0f}")
        except Exception:
            pass

        # every drive's low space: core/space_reminder.py, from _check_system

        # ── Sensor health insight (positive feedback when all is well) ────
        # Send a brief positive status at most once per session, only after
        # a previous issue was resolved and the system has been calm.
        try:
            import psutil as _ps
            cpu_pct = _cpu_pct("proactive")
            ram_pct = _ps.virtual_memory().percent
            temps_ok = (
                (cpu_temp is None or cpu_temp < DM_CPU_TEMP_WARN - 5) and
                (gpu_temp is None or gpu_temp < DM_GPU_TEMP_WARN - 5)
            )
            if (self._dm_healthy_report_due and temps_ok
                    and cpu_pct < 60 and ram_pct < 75):
                self._dm_healthy_report_due = False
                t_str = ""
                parts = []
                # "DeepMonitor: CPU GPU 45 C" in the third long test: the
                # template said "CPU" before a GPU-only reading (2026-11-17)
                if cpu_temp:
                    parts.append(f"CPU {cpu_temp:.0f}°C")
                if gpu_temp:
                    parts.append(f"GPU {gpu_temp:.0f}°C")
                if parts:
                    t_str = "  ·  ".join(parts)
                else:
                    t_str = f"CPU {cpu_pct:.0f}%"
                pool = _MSGS.get("sensor_health_insight", {}).get(self._lang, [])
                if pool:
                    msg = random.choice(pool).format(val=t_str)
                    self._dispatch_candidate(
                        "sensor_health_insight", msg,
                        {"sensor_summary": t_str}, relevance=0.55,
                    )
        except Exception:
            pass

    # ── Voltage rail monitoring ───────────────────────────────────────────────

    def _check_voltage_rails(self) -> None:
        """
        Proactive voltage anomaly detection using VoltageAnalyzer.
        Fires an alert when a new critical event appears that is not a
        GPU transient and has not been decayed to "your normal".
        Only runs when LHM data is available.
        """
        try:
            from core.voltage_analyzer import voltage_analyzer as _va
            from core.voltage_analyzer import RAILS as _vr
        except ImportError:
            return

        if not _va.is_data_available():
            return

        try:
            _, events = _va.analyze_history(hours=1)   # last 60 min only
        except Exception:
            return

        # "New normal" (#3): a previously-flagged spike has recurred enough to
        # decay into your hardware's normal - surface that learning, once per rail.
        try:
            for e in events:
                if (e.decayed and not e.suppressed
                        and e.rail not in self._volt_new_normal_announced):
                    label = _vr.get(e.rail, {}).get("label", e.rail)
                    self._alert("voltage_new_normal", label)
                    self._volt_new_normal_announced.add(e.rail)
                    break   # one per check
        except Exception:
            pass

        # Filter: non-suppressed, non-decayed, critical or trend events
        real_evts = [
            e for e in events
            if not e.suppressed
            and not e.decayed
            and e.severity in ("critical", "warning")
            and e.event_type not in ("cluster",)  # clusters are lower priority
        ]

        if not real_evts:
            self._was_volt_anomaly = False
            return

        # Only alert on first occurrence in this check window (not on every tick)
        if self._was_volt_anomaly:
            return   # already alerted in this run - wait for clear

        self._was_volt_anomaly = True

        # Pick the most severe event
        crits = [e for e in real_evts if e.severity == "critical"]
        alert_evt = crits[-1] if crits else real_evts[-1]

        rail_meta = _vr.get(alert_evt.rail, {})
        label     = rail_meta.get("label", alert_evt.rail)

        if alert_evt.event_type in ("trend_up", "trend_down"):
            self._alert("voltage_trend", label)
        else:
            self._alert("voltage_spike", label)

        # Learned-baseline anomalies also land in the Events log with the
        # learned band as context - before 2026-07-17 the log held only
        # shutdowns and raw CPU spikes, so there was nothing to explain.
        try:
            from hck_stats_engine.events import event_detector
            st = _va.get_rail_stats().get(alert_evt.rail)
            band = ""
            if st is not None and st.is_usable:
                lo, hi = st.normal_band
                band = f" (your learned band: {lo:.3f}-{hi:.3f}V)"
            event_detector.log_custom_event(
                "voltage_anomaly", alert_evt.severity,
                alert_evt.reason_for_chat("en") + band,
                metric=label, value=alert_evt.value)
        except Exception:
            pass

    # ── Game session observer ─────────────────────────────────────────────────

    @staticmethod
    def _game_metrics() -> Dict[str, Any]:
        try:
            from hck_gpt.memory.session_memory import SessionMemory
            metrics = SessionMemory.collect_live_evidence()
        except Exception:
            metrics = {}
        try:
            from core.fps_monitor import read_fps
            fps = read_fps()
            if fps is not None:
                metrics["fps"] = round(float(fps), 1)
                metrics["fps_source"] = "rtss"
        except Exception:
            pass
        return metrics

    @staticmethod
    def _game_family(exe: str) -> str:
        """beamng.drive.exe and beamng.drive.x64.exe are one game: the
        fifth long test got two check-ins and two recaps for one session."""
        from core.game_detect import game_family
        return game_family(exe)

    def on_game_event(self, event: str, exe: str, label: str = "") -> None:
        """Receive start/end from the one existing GamingToastWatcher."""
        if event not in ("start", "end") or not exe:
            return
        with self._game_lock:
            fam = self._game_family(exe)
            try:
                siblings = [e for e in self._game_sessions.active_executables()
                            if e != (exe or "").strip().lower() and self._game_family(e) == fam]
            except Exception:
                siblings = []
            if siblings:
                # the same game under a second process name: one session
                return
            if event == "start":
                self._game_sessions.start(
                    exe, label or exe, self._game_metrics(),
                )
                # frame times for 1% / 0.1% low (core/frame_stats.py)
                try:
                    from core.frame_stats import frame_sampler
                    frame_sampler.start()
                except Exception:
                    pass
                try:
                    from hck_gpt.memory.session_memory import session_memory
                    session_memory.record_event("game_start", exe)
                except Exception:
                    pass
                # learning: minutes of a detected game are "gaming" (2026-11-28)
                try:
                    from core.thermal_baseline import thermal_baseline
                    thermal_baseline.note_game("start")
                except Exception:
                    pass
                # Turbo Boost by itself, when the user chose so (2026-11-28)
                try:
                    from core.turbo_auto import on_game
                    on_game("start", exe)
                except Exception:
                    pass
                return
            summary = self._game_sessions.end(exe)
            try:
                from core.turbo_auto import on_game
                on_game("end", exe)
            except Exception:
                pass
            try:
                if not self._game_sessions.active_executables():
                    from core.thermal_baseline import thermal_baseline
                    thermal_baseline.note_game("end")
            except Exception:
                pass
            try:
                from core.frame_stats import frame_sampler
                _lows = frame_sampler.stop()
                if summary is not None and _lows.get("low1"):
                    summary["frame_lows"] = _lows
            except Exception:
                pass
            # the session's FPS kept for before/after comparisons, e.g. when
            # Windows turned Memory Integrity on (core/memory_integrity, 2026-12-05)
            try:
                if summary and summary.get("fps_available"):
                    from core.memory_integrity import record_session
                    fl = summary.get("frame_lows") or {}
                    record_session(summary.get("label") or summary.get("exe"), time.time(),
                                   summary.get("duration_s") or 0,
                                   (summary.get("averages") or {}).get("fps"),
                                   fl.get("low1"), fl.get("low01"))
            except Exception:
                pass
        if summary:
            self._maybe_game_recap(summary)

    def _update_game_sessions(self) -> None:
        with self._game_lock:
            active = self._game_sessions.active_executables()
            if not active:
                return
            metrics = self._game_metrics()
            mode = self.proactive_mode()
            user_active = self._is_user_active()
            for exe in active:
                self._game_sessions.sample(exe, metrics)
                if user_active:
                    continue
                if not self._game_sessions.should_check_in(exe, mode):
                    continue
                fps = metrics.get("fps")
                gpu = metrics.get("gpu_pct")
                bits = []
                if gpu is not None:
                    bits.append(f"GPU {gpu:.0f}%")
                if metrics.get("gpu_temp") is not None:
                    bits.append(f"{metrics['gpu_temp']:.0f}°C")
                if fps is not None and metrics.get("fps_source") == "rtss":
                    bits.append(f"RTSS {fps:.0f} FPS")
                facts = " · ".join(bits)
                if self._lang == "pl":
                    msg = (f"hck_GPT: Gram z Tobą w tle: {exe}"
                           + (f" · {facts}." if facts else ".")
                           + " Czy gra jest płynna, czy właśnie pojawiły się ścinki?")
                else:
                    msg = (f"hck_GPT: I am keeping an eye on {exe}"
                           + (f" · {facts}." if facts else ".")
                           + " Does it feel smooth, or have stutters started?")
                if self._dispatch_candidate(
                        "game_checkin", msg,
                        {"game": exe, "metrics": metrics}, relevance=0.98):
                    self._game_sessions.mark_checkin(exe)

    def _maybe_game_recap(self, summary: Dict[str, Any]) -> None:
        settings = self._app_settings()
        if not settings.get("toast_gaming_recap", True):
            return
        if summary.get("duration_s", 0) < 300 or summary.get("sample_count", 0) < 2:
            return
        duration_m = max(1, int(summary["duration_s"] / 60))
        avg = summary.get("averages") or {}
        bits = []
        for key, label in (("cpu_pct", "CPU"), ("ram_pct", "RAM"),
                           ("gpu_pct", "GPU")):
            if key in avg:
                bits.append(f"{label} {avg[key]:.0f}%")
        if "gpu_temp" in avg:
            bits.append(f"GPU {avg['gpu_temp']:.0f}°C")
        # the whole PC during the session from the minute history: the
        # samples above were the game process ("CPU 4%" over 56 minutes of
        # play, no GPU; fourth long test, 2026-11-17)
        try:
            from hck_stats_engine import history as _h
            end = time.time()
            start = end - float(summary.get("duration_s") or 0)
            c, g = _h.stats("cpu", start, end), _h.stats("gpu", start, end)
            if c.get("has_data") and g.get("has_data"):
                bits = [f"GPU {g['avg']:.0f}% (max {g['max']:.0f}%)",
                        f"CPU {c['avg']:.0f}%"]
                if "ram_pct" in avg:
                    bits.append(f"RAM {avg['ram_pct']:.0f}%")
                if g.get("temp_max"):
                    bits.append(f"GPU max {g['temp_max']:.0f}°C")
        except Exception:
            pass
        if summary.get("fps_available") and summary.get("fps_source") == "rtss":
            bits.append(f"RTSS {avg['fps']:.0f} FPS")
        fl = summary.get("frame_lows") or {}
        if fl.get("low1"):
            dec = (lambda v: f"{v:.0f}")
            low = f"1% low {dec(fl['low1'])}"
            if fl.get("low01"):
                low += (" · 0,1% low " if self._lang == "pl" else " · 0.1% low ") + dec(fl["low01"])
            low += (f" FPS ({fl['frames']} klatek)" if self._lang == "pl"
                    else f" FPS ({fl['frames']} frames)")
            bits.append(low)
        facts = " · ".join(bits) or (
            "brak wspólnych próbek" if self._lang == "pl" else "no shared samples"
        )
        # what held the game back (core/game_verdict.py, 2026-12-12)
        end_pl, end_en = "To zapis pomiarów, nie ocena płynności.", "These are measurements, not a smoothness verdict."
        try:
            from core.game_verdict import last as _last, tell as _tell, watch as _watch
            from core.game_detect import display_name as _dn
            v = _watch.now(summary["exe"])
            if v is None:                     # the recorder may have closed it a moment earlier
                v = next((r["verdict"] for r in _last(1) if r["game"] == _dn(summary["exe"])
                          and time.time() - (r.get("end") or 0) < 60), None)
            if v:
                from hck_gpt.actions import button
                end_pl = _tell(v, "pl")["head"] + "\n  " + button("game", "last", "Zobacz, co hamowało grę")
                end_en = _tell(v, "en")["head"] + "\n  " + button("game", "last", "See what held the game back")
        except Exception:
            pass
        if self._lang == "pl":
            msg = (f"hck_GPT: Sesja {summary['label']} zakończona · {duration_m} min. "
                   f"Średnie z próbek: {facts}. {end_pl}")
        else:
            msg = (f"hck_GPT: {summary['label']} session ended · {duration_m} min. "
                   f"Sample averages: {facts}. {end_en}")
        if self._dispatch_candidate(
                "game_recap", msg, {"game_session": summary}, relevance=0.92):
            try:
                from hck_gpt.memory.session_memory import session_memory
                session_memory.record_event("game_end", summary["exe"])
                session_memory.record_response_data("gaming_session", summary)
            except Exception:
                pass

    # ── Push helper ───────────────────────────────────────────────────────────

    def _push(self, msg: str) -> None:
        if self._push_fn:
            try:
                self._push_fn(msg)
            except Exception:
                pass


# ── Singleton ─────────────────────────────────────────────────────────────────
proactive_monitor = ProactiveMonitor()
