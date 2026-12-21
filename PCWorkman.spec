# -*- mode: python ; coding: utf-8 -*-
# PCWorkman.spec — build configuration
import os
import re
block_cipher = None
project_root = os.path.dirname(os.path.abspath(SPEC))

# ── ONE version source ────────────────────────────────────────────────────────
# The dist folder name follows utils/app_version.py automatically - bump the
# version there and the build renames itself. Read by regex (not import) so
# the spec stays independent of the project's import state.
with open(os.path.join(project_root, 'utils', 'app_version.py'),
          encoding='utf-8') as _vf:
    APP_VERSION = re.search(r'APP_VERSION\s*=\s*["\']([^"\']+)["\']',
                            _vf.read()).group(1)

# ── Data files bundled into the exe package ───────────────────────────────────
datas = [
    (os.path.join(project_root, 'data', 'icons'),            os.path.join('data', 'icons')),
    # only the three empty pattern files (2026-11-28): the whole folder also
    # shipped process_statistics.json, the developer's own process stats from
    # August. The app keeps its statistics in the user's folder (APP_DIR).
    (os.path.join(project_root, 'data', 'process_info', 'process_patterns.json'), os.path.join('data', 'process_info')),
    (os.path.join(project_root, 'data', 'process_info', 'processes_today.json'), os.path.join('data', 'process_info')),
    (os.path.join(project_root, 'data', 'process_info', 'suspicious_flags.json'), os.path.join('data', 'process_info')),
    (os.path.join(project_root, 'data', 'services_config.json'), 'data'),
    (os.path.join(project_root, 'data', 'process_library.json'), 'data'),
    (os.path.join(project_root, 'data', 'games.json'), 'data'),
    (os.path.join(project_root, 'data', 'game_requirements.json'), 'data'),
    (os.path.join(project_root, 'data', 'knowledge_cards.txt'), 'data'),
    (os.path.join(project_root, 'data', 'guides.json'), 'data'),
    *([
        (os.path.join(project_root, 'assets'), 'assets')
    ] if os.path.isdir(os.path.join(project_root, 'assets')) else []),
    # Only the two DEFAULT settings files tracked in git (2026-11-15). The
    # whole folder used to be bundled, which shipped the developer's own
    # network.json (telemetry ON, his install_id, no consent date),
    # user_prefs.json, fan curves and TURBO state to every user. Nothing reads
    # settings from the bundle anyway: they live next to the exe (APP_DIR).
    *[
        (os.path.join(project_root, 'settings', _f), 'settings')
        for _f in ('config.json', 'paths.json')
        if os.path.isfile(os.path.join(project_root, 'settings', _f))
    ],
    # Inter font (optional — bundled if present, graceful fallback to Segoe UI)
    *([
        (os.path.join(project_root, 'data', 'fonts'), os.path.join('data', 'fonts'))
    ] if os.path.isdir(os.path.join(project_root, 'data', 'fonts')) else []),
    # locales
    *([
        (os.path.join(project_root, 'locales'), 'locales')
    ] if os.path.isdir(os.path.join(project_root, 'locales')) else []),
]

# ── Hidden imports — all dynamic/late imports that PyInstaller misses ─────────
hiddenimports = [
    # Pillow
    'PIL.Image', 'PIL.ImageTk', 'PIL.ImageDraw', 'PIL.ImageFont',
    # pystray
    'pystray._win32',
    # Windows "GPU Engine" counters: GPU load on AMD / Intel (core/gpu_engine_load.py)
    'win32pdh',
    # Windows System log: off / sleep / sudden shutdown in the history (core/power_timeline.py)
    'win32evtlog',
    # matplotlib
    'matplotlib.backends.backend_tkagg',
    'matplotlib.backends.backend_agg',
    # ── Core ──────────────────────────────────────────────────────────────────
    'core',
    'core.monitor',
    'core.logger',
    'core.analyzer',
    'core.app_activity_tracker',
    'core.scheduler',
    'core.thermal_baseline',
    'core.voltage_analyzer',
    'core.process_classifier',
    'core.process_data_manager',
    'core.hardware_sensors',
    'core.hardware_detector',
    'core.fps_monitor',
    'core.network',
    'core.telemetry',
    'core.hibernation_manager',
    'core.protected_processes',
    'core.live_collector',
    'core.fan_sensors',
    'core.auto_optimizer',
    'core.hardware_compat',
    'core.hardware_compat_db',
    # ── Stats Engine ──────────────────────────────────────────────────────────
    'hck_stats_engine',
    'hck_stats_engine.avg_calculator',
    'hck_stats_engine.db_manager',
    'hck_stats_engine.aggregator',
    'hck_stats_engine.process_aggregator',
    'hck_stats_engine.query_api',
    'hck_stats_engine.history',
    'hck_stats_engine.events',
    'hck_stats_engine.constants',
    # ── hck_GPT — AI assistant (all subpackages) ──────────────────────────────
    'hck_gpt',
    'hck_gpt.chat_handler',
    'hck_gpt.insights',
    'hck_gpt.panel',
    'hck_gpt.process_library',
    'hck_gpt.services_manager',
    'hck_gpt.service_setup_wizard',
    'hck_gpt.easter_eggs',
    'hck_gpt.windows_texts',
    'hck_gpt.knowledge',
    'hck_gpt.game_check',
    'hck_gpt.thread',
    'hck_gpt.intents.everyday6_rules',
    'hck_gpt.responses.r_everyday6',
    'hck_gpt.intents.everyday7_rules',
    'hck_gpt.responses.r_everyday7',
    'hck_gpt.talk',
    'hck_gpt.topics',
    'hck_gpt.answer_shape',
    'hck_gpt.panel_view',
    'ui.components.gpt_bar',
    'ui.components.fold',
    'ui.windows.chat_dock',
    'hck_gpt.calc',
    'core.upgrade_advice',
    'ui.components.mypc_home',
    'hck_gpt.intents.windows_rules',
    'hck_gpt.responses.r_windows',
    'core.windows_names',
    'core.windows_state',
    # intents
    'hck_gpt.intents',
    'hck_gpt.intents.parser',
    'hck_gpt.intents.vocabulary',
    'hck_gpt.intents.lang_detect',
    'hck_gpt.intents.ml_classifier',
    'hck_gpt.intents.train_classifier',
    # responses
    'hck_gpt.responses',
    'hck_gpt.responses.builder',
    'hck_gpt.responses.r_upgrade',
    'hck_gpt.responses.r_conversation',
    # memory
    'hck_gpt.memory',
    'hck_gpt.memory.session_memory',
    'hck_gpt.memory.proactive_monitor',
    'hck_gpt.memory.proactive_policy',
    'hck_gpt.memory.game_session',
    'hck_gpt.memory.user_knowledge',
    # context
    'hck_gpt.context',
    'hck_gpt.context.system_context',
    'hck_gpt.context.hardware_scanner',
    # engine (Ollama hybrid)
    'hck_gpt.engine',
    'hck_gpt.engine.hybrid_engine',
    # ── UI — windows ──────────────────────────────────────────────────────────
    'ui',
    'ui.theme',
    'ui.splash_screen',
    'ui.startup_error',
    'ui.diag_window',
    'ui.system_tray',
    'ui.overlay_mini_monitor',
    'ui.windows',
    'ui.windows.main_window',
    'ui.windows.main_window_expanded',
    # ── UI — components ───────────────────────────────────────────────────────
    'ui.components',
    'ui.components.led_bars',
    'ui.components.empty_state',
    'ui.components.process_ref',
    'core.what_is',
    'core.unused_programs',
    'core.clock',
    'ui.components.settings_search',
    'core.review_ask',
    'ui.components.review_line',
    'core.tile_verdict',
    'utils.one_copy',
    'utils.log_trim',
    'ui.components.programs_window',
    'ui.components.fan_curve_editor',
    'ui.components.fan_dashboard',
    'ui.components.pro_info_table',
    'ui.components.pc_map',
    'ui.components.multi_timeline',
    'ui.components.arc_gauge',
    'ui.components.daily_window',
    'ui.pages.monitoring_deck',
    'ui.pages.monitoring_cards',
    'ui.pages.monitoring_volts',
    'ui.pages.monitoring_stability',
    'core.monitor_facts',
    'core.windows_care',
    'core.startup_state',
    'core.oc_unlock',
    'core.gpu_limits',
    'core.clock_map',
    'core.clock_record',
    'ui.components.clock_dial',
    'ui.components.clock_heat',
    'ui.components.update_window',
    'core.guides',
    'core.guide_checks',
    'ui.pages.guides_page',
    'core.finding_info',
    'core.attention',
    'ui.components.app_icons',
    'ui.components.soft_tile',
    'ui.components.quick_search',
    'ui.components.slim_scroll',
    'core.ignored',
    'core.hw_events',
    'ui.components.finding_window',
    'ui.components.sidebar_nav',
    'ui.components.yourpc_page',
    'ui.components.system_toast',
    'ui.components.ingame_overlay',
    # ── UI — pages ────────────────────────────────────────────────────────────
    'ui.pages',
    'ui.pages.optimization_services',
    'ui.pages.monitoring_alerts',
    'ui.pages.stability_tests',
    'ui.pages.benchmark_page',
    'ui.pages.debug_center',
    'ui.components.fan_trial_card',
    'ui.components.fan_live_chart',
    'core.simulation',
    'core.fan_control',
    'core.benchmark',
    'core.bench_state',
    'core.gpu_load',
    'ui.pages.first_setup_drivers',
    'ui.pages.fan_control',
    'ui.pages.fan_control.hardware_info',
    'ui.pages.fan_control.usage_stats',
    'ui.pages.startup_manager',
    'ui.pages.services_manager',
    'ui.pages.upgrade_readiness',
    'ui.pages.activity_memory',
    'ui.pages.overclock_lab',
    # ── Utils ─────────────────────────────────────────────────────────────────
    'utils',
    'utils.app_version',
    'utils.freeze_watchdog',
    'utils.crash_log',
    'utils.diag_console',
    'utils.fonts',
    'utils.i18n',
    'utils.paths',
    # ── hck_gpt.data (DeepMonitor metrics) ───────────────────────────────────
    'hck_gpt.data',
    'hck_gpt.data.metrics_store',
    # ── ui.guide ─────────────────────────────────────────────────────────────
    'ui.guide',
    'ui.guide.live_guide',
    # ── ui.pages extras ───────────────────────────────────────────────────────
    'ui.pages.settings_page',
    # ── Stdlib modules that PyInstaller sometimes misses on Python 3.14 ───────
    'sqlite3',
    'unittest',
    'unittest.mock',
    'ctypes',
    'ctypes.util',
    'ctypes.wintypes',
    'winreg',
    'platform',
    'subprocess',
    # ── Entry point helper ────────────────────────────────────────────────────
    'import_core',
]

a = Analysis(
    [os.path.join(project_root, 'startup.py')],
    pathex=[project_root],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[os.path.join(project_root, 'pyi_rth_subprocess.py')],
    excludes=['pytest', '_pytest'],   # unittest kept — stdlib, needed transitively
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='PC Workman HCK',
    debug=False,
    strip=False,
    upx=False,
    # No console window. Windows 11 opens console apps in Windows Terminal,
    # where a program cannot hide its own window, so the old "hide on success"
    # never worked there. Output goes to data/logs/startup.log, `--console`
    # opens one on request (utils/diag_console.py). test_diag_console guards it.
    console=False,
    icon=os.path.join(project_root, 'data', 'icons', 'PCWorkman.ico'),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    name=f'PC_Workman_HCK_{APP_VERSION}',
)
