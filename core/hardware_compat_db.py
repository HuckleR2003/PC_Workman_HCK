# core/hardware_compat_db.py
"""
Offline hardware library for Upgrade Readiness.

Pure data, no logic - the engine lives in core/hardware_compat.py and this
module is its ONE data source (ARCHITECTURE.md rule: extend this file, never
start a second library). Numbers come from public vendor spec sheets
(Intel ARK, AMD product pages, board-partner CPU support lists), rounded.

Layout:
  SOCKETS   - platform facts (vendor, memory generations, official max speed,
              cooler mount group)
  CHIPSETS  - per-chipset CPU-generation support: native / bios (needs a BIOS
              update) / maybe (board-vendor dependent) / no (blocked even
              though the socket matches - the classic traps)
  CPUS      - (socket, gen, cores, threads, tdp_w, igpu)
  GPUS      - (vram_gb, tdp_w, recommended_psu_w, perf_index, year)
  GPU_NOTES - free-text caveats per GPU key

Generation key ("gen") is the CHIPSET-SUPPORT generation, not marketing:
  Intel : 2=Sandy Bridge 3=Ivy Bridge 4=Haswell 6=Skylake 7=Kaby 8=Coffee 9=Coffee-R 10=Comet
          11=Rocket 12=Alder 13=Raptor 14=Raptor-R 15=Arrow (Core Ultra 200S)
  AMD   : 0=FX 1=Zen(+2000G APU) 2=Zen+(+3000G APU) 3=Zen2(+4000G APU)
          5=Zen3 7=Zen4 8=Zen4 APU (8000G) 9=Zen5
GPU perf_index is a coarse relative class (1440p raster, RTX 5090 = 100).
It exists to say "big jump / sidegrade / downgrade", never as a benchmark.
"""

DB_VERSION = "2026.12.13"

# ── Sockets ──────────────────────────────────────────────────────────────────
SOCKETS = {
    "LGA1155":   {"vendor": "intel", "ram": ["DDR3"], "ram_max": {"DDR3": 1600},
                  "mount": "LGA115x/1200"},
    "LGA1150":   {"vendor": "intel", "ram": ["DDR3"], "ram_max": {"DDR3": 1600},
                  "mount": "LGA115x/1200"},
    "LGA1151":   {"vendor": "intel", "ram": ["DDR4"], "ram_max": {"DDR4": 2400},
                  "mount": "LGA115x/1200"},
    "LGA1151-2": {"vendor": "intel", "ram": ["DDR4"], "ram_max": {"DDR4": 2666},
                  "mount": "LGA115x/1200"},
    "LGA1200":   {"vendor": "intel", "ram": ["DDR4"], "ram_max": {"DDR4": 3200},
                  "mount": "LGA115x/1200"},
    "LGA1700":   {"vendor": "intel", "ram": ["DDR4", "DDR5"],
                  "ram_max": {"DDR4": 3200, "DDR5": 5600}, "mount": "LGA1700"},
    "LGA1851":   {"vendor": "intel", "ram": ["DDR5"], "ram_max": {"DDR5": 6400},
                  "mount": "LGA1700"},
    "AM3+":      {"vendor": "amd", "ram": ["DDR3"], "ram_max": {"DDR3": 1866},
                  "mount": "AM2-AM3+"},
    "AM4":       {"vendor": "amd", "ram": ["DDR4"], "ram_max": {"DDR4": 3200},
                  "mount": "AM4/AM5"},
    "AM5":       {"vendor": "amd", "ram": ["DDR5"], "ram_max": {"DDR5": 5600},
                  "mount": "AM4/AM5"},
}

# ── Chipsets: which CPU generations each board family really runs ────────────
def _cs(socket, native, bios=(), maybe=(), no=()):
    return {"socket": socket, "native": list(native), "bios": list(bios),
            "maybe": list(maybe), "no": list(no)}

CHIPSETS = {
    # Intel 6/7-series (LGA1155, Sandy and Ivy Bridge); the business 6-series
    # boards (B65, Q65, Q67) got Ivy Bridge only from some makers
    "H61": _cs("LGA1155", [2], [3]), "H67": _cs("LGA1155", [2], [3]), "P67": _cs("LGA1155", [2], [3]),
    "Z68": _cs("LGA1155", [2], [3]), "B65": _cs("LGA1155", [2], maybe=[3]), "Q65": _cs("LGA1155", [2], maybe=[3]),
    "Q67": _cs("LGA1155", [2], maybe=[3]), "B75": _cs("LGA1155", [2, 3]), "H77": _cs("LGA1155", [2, 3]),
    "Z75": _cs("LGA1155", [2, 3]), "Z77": _cs("LGA1155", [2, 3]), "Q75": _cs("LGA1155", [2, 3]), "Q77": _cs("LGA1155", [2, 3]),
    # Intel 8/9-series (LGA1150, Haswell)
    "H81":  _cs("LGA1150", [4]), "B85": _cs("LGA1150", [4]),
    "H87":  _cs("LGA1150", [4]), "Z87": _cs("LGA1150", [4]),
    "H97":  _cs("LGA1150", [4]), "Z97": _cs("LGA1150", [4]),
    # Intel 100/200-series (LGA1151, Skylake/Kaby)
    "H110": _cs("LGA1151", [6], bios=[7]), "B150": _cs("LGA1151", [6], bios=[7]),
    "H170": _cs("LGA1151", [6], bios=[7]), "Z170": _cs("LGA1151", [6], bios=[7]),
    "B250": _cs("LGA1151", [6, 7]), "H270": _cs("LGA1151", [6, 7]),
    "Z270": _cs("LGA1151", [6, 7]),
    # Intel 300-series (LGA1151-2, Coffee Lake) - NOT cross-compatible with 100/200
    "H310": _cs("LGA1151-2", [8], bios=[9]), "B360": _cs("LGA1151-2", [8], bios=[9]),
    "H370": _cs("LGA1151-2", [8], bios=[9]), "Z370": _cs("LGA1151-2", [8], bios=[9]),
    "B365": _cs("LGA1151-2", [8, 9]), "Z390": _cs("LGA1151-2", [8, 9]),
    # Intel 400-series (LGA1200) - H410/B460 can NOT run 11th gen (the trap)
    "H410": _cs("LGA1200", [10], no=[11]), "B460": _cs("LGA1200", [10], no=[11]),
    "H470": _cs("LGA1200", [10], bios=[11]), "Z490": _cs("LGA1200", [10], bios=[11]),
    # Intel 500-series (LGA1200)
    "H510": _cs("LGA1200", [10, 11]), "B560": _cs("LGA1200", [10, 11]),
    "H570": _cs("LGA1200", [10, 11]), "Z590": _cs("LGA1200", [10, 11]),
    # Intel 600-series (LGA1700) - 13th/14th after BIOS update
    "H610": _cs("LGA1700", [12], bios=[13, 14]), "B660": _cs("LGA1700", [12], bios=[13, 14]),
    "H670": _cs("LGA1700", [12], bios=[13, 14]), "Z690": _cs("LGA1700", [12], bios=[13, 14]),
    # Intel 700-series (LGA1700) - 14th gen safe after BIOS update on early boards
    "B760": _cs("LGA1700", [12, 13], bios=[14]), "H770": _cs("LGA1700", [12, 13], bios=[14]),
    "Z790": _cs("LGA1700", [12, 13], bios=[14]),
    # Intel 800-series (LGA1851, Core Ultra 200S)
    "H810": _cs("LGA1851", [15]), "B860": _cs("LGA1851", [15]),
    "Q870": _cs("LGA1851", [15]), "W880": _cs("LGA1851", [15]),
    "Z890": _cs("LGA1851", [15]),
    # AMD AM3+ (FX)
    "760G": _cs("AM3+", [0]), "970": _cs("AM3+", [0]),
    "990X": _cs("AM3+", [0]), "990FX": _cs("AM3+", [0]),
    # AMD AM4 300-series - Zen3 came back via 2022 AGESA; A320 vendor-dependent
    "A320": _cs("AM4", [1, 2], bios=[3], maybe=[5]),
    "B350": _cs("AM4", [1, 2], bios=[3, 5]),
    "X370": _cs("AM4", [1, 2], bios=[3, 5]),
    # AMD AM4 400-series - Ryzen 5000 needs a BIOS update
    "B450": _cs("AM4", [1, 2, 3], bios=[5]),
    "X470": _cs("AM4", [1, 2, 3], bios=[5]),
    # AMD AM4 500-series - Zen/Zen+ (incl. 3000G APUs) are NOT supported
    "A520": _cs("AM4", [3, 5], no=[1, 2]),
    "B550": _cs("AM4", [3, 5], no=[1, 2]),
    "X570": _cs("AM4", [2, 3], bios=[5], no=[1]),
    # AMD AM5 600-series - Ryzen 9000 after BIOS update
    "A620":  _cs("AM5", [7, 8], bios=[9]), "B650": _cs("AM5", [7, 8], bios=[9]),
    "B650E": _cs("AM5", [7, 8], bios=[9]), "X670": _cs("AM5", [7, 8], bios=[9]),
    "X670E": _cs("AM5", [7, 8], bios=[9]),
    # AMD AM5 800-series
    "B840": _cs("AM5", [7, 8, 9]), "B850": _cs("AM5", [7, 8, 9]),
    "X870": _cs("AM5", [7, 8, 9]), "X870E": _cs("AM5", [7, 8, 9]),
}

# ── CPUs: key -> (socket, gen, cores, threads, tdp_w, igpu) ──────────────────
CPUS = {
    # Intel LGA1150 (4th gen, Haswell)
    "i3-4130": ("LGA1150", 4, 2, 4, 54, True),
    "i3-4160": ("LGA1150", 4, 2, 4, 54, True),
    "i5-4460": ("LGA1150", 4, 4, 4, 84, True),
    "i5-4570": ("LGA1150", 4, 4, 4, 84, True),
    "i5-4590": ("LGA1150", 4, 4, 4, 84, True),
    "i5-4690k": ("LGA1150", 4, 4, 4, 88, True),
    "i7-4770": ("LGA1150", 4, 4, 8, 84, True),
    "i7-4770k": ("LGA1150", 4, 4, 8, 84, True),
    "i7-4790": ("LGA1150", 4, 4, 8, 84, True),
    "i7-4790k": ("LGA1150", 4, 4, 8, 88, True),
    "xeon e3-1231 v3": ("LGA1150", 4, 4, 8, 80, False),
    # Intel LGA1151 (6th gen, Skylake)
    "i3-6100": ("LGA1151", 6, 2, 4, 51, True),
    "i5-6400": ("LGA1151", 6, 4, 4, 65, True),
    "i5-6500": ("LGA1151", 6, 4, 4, 65, True),
    "i5-6600k": ("LGA1151", 6, 4, 4, 91, True),
    "i7-6700": ("LGA1151", 6, 4, 8, 65, True),
    "i7-6700k": ("LGA1151", 6, 4, 8, 91, True),
    # Intel LGA1151 (7th gen, Kaby Lake)
    "pentium g4560": ("LGA1151", 7, 2, 4, 54, True),
    "i3-7100": ("LGA1151", 7, 2, 4, 51, True),
    "i5-7400": ("LGA1151", 7, 4, 4, 65, True),
    "i5-7500": ("LGA1151", 7, 4, 4, 65, True),
    "i5-7600k": ("LGA1151", 7, 4, 4, 91, True),
    "i7-7700": ("LGA1151", 7, 4, 8, 65, True),
    "i7-7700k": ("LGA1151", 7, 4, 8, 91, True),
    # Intel LGA1151-2 (8th gen, Coffee Lake)
    "pentium g5400": ("LGA1151-2", 8, 2, 4, 58, True),
    "i3-8100": ("LGA1151-2", 8, 4, 4, 65, True),
    "i3-8350k": ("LGA1151-2", 8, 4, 4, 91, True),
    "i5-8400": ("LGA1151-2", 8, 6, 6, 65, True),
    "i5-8500": ("LGA1151-2", 8, 6, 6, 65, True),
    "i5-8600k": ("LGA1151-2", 8, 6, 6, 95, True),
    "i7-8700": ("LGA1151-2", 8, 6, 12, 65, True),
    "i7-8700k": ("LGA1151-2", 8, 6, 12, 95, True),
    # Intel LGA1151-2 (9th gen, Coffee Lake Refresh)
    "i3-9100f": ("LGA1151-2", 9, 4, 4, 65, False),
    "i5-9400": ("LGA1151-2", 9, 6, 6, 65, True),
    "i5-9400f": ("LGA1151-2", 9, 6, 6, 65, False),
    "i5-9600k": ("LGA1151-2", 9, 6, 6, 95, True),
    "i7-9700": ("LGA1151-2", 9, 8, 8, 65, True),
    "i7-9700f": ("LGA1151-2", 9, 8, 8, 65, False),
    "i7-9700k": ("LGA1151-2", 9, 8, 8, 95, True),
    "i9-9900k": ("LGA1151-2", 9, 8, 16, 95, True),
    "i9-9900kf": ("LGA1151-2", 9, 8, 16, 95, False),
    # Intel LGA1200 (10th gen, Comet Lake)
    "pentium g6400": ("LGA1200", 10, 2, 4, 58, True),
    "i3-10100": ("LGA1200", 10, 4, 8, 65, True),
    "i3-10100f": ("LGA1200", 10, 4, 8, 65, False),
    "i3-10105f": ("LGA1200", 10, 4, 8, 65, False),
    "i5-10400": ("LGA1200", 10, 6, 12, 65, True),
    "i5-10400f": ("LGA1200", 10, 6, 12, 65, False),
    "i5-10500": ("LGA1200", 10, 6, 12, 65, True),
    "i5-10600k": ("LGA1200", 10, 6, 12, 125, True),
    "i5-10600kf": ("LGA1200", 10, 6, 12, 125, False),
    "i7-10700": ("LGA1200", 10, 8, 16, 65, True),
    "i7-10700f": ("LGA1200", 10, 8, 16, 65, False),
    "i7-10700k": ("LGA1200", 10, 8, 16, 125, True),
    "i7-10700kf": ("LGA1200", 10, 8, 16, 125, False),
    "i9-10850k": ("LGA1200", 10, 10, 20, 125, True),
    "i9-10900k": ("LGA1200", 10, 10, 20, 125, True),
    "i9-10900kf": ("LGA1200", 10, 10, 20, 125, False),
    # Intel LGA1200 (11th gen, Rocket Lake)
    "i5-11400": ("LGA1200", 11, 6, 12, 65, True),
    "i5-11400f": ("LGA1200", 11, 6, 12, 65, False),
    "i5-11500": ("LGA1200", 11, 6, 12, 65, True),
    "i5-11600k": ("LGA1200", 11, 6, 12, 125, True),
    "i5-11600kf": ("LGA1200", 11, 6, 12, 125, False),
    "i7-11700": ("LGA1200", 11, 8, 16, 65, True),
    "i7-11700f": ("LGA1200", 11, 8, 16, 65, False),
    "i7-11700k": ("LGA1200", 11, 8, 16, 125, True),
    "i7-11700kf": ("LGA1200", 11, 8, 16, 125, False),
    "i9-11900k": ("LGA1200", 11, 8, 16, 125, True),
    "i9-11900kf": ("LGA1200", 11, 8, 16, 125, False),
    # Intel LGA1700 (12th gen, Alder Lake)
    "i3-12100": ("LGA1700", 12, 4, 8, 60, True),
    "i3-12100f": ("LGA1700", 12, 4, 8, 58, False),
    "i5-12400": ("LGA1700", 12, 6, 12, 65, True),
    "i5-12400f": ("LGA1700", 12, 6, 12, 65, False),
    "i5-12500": ("LGA1700", 12, 6, 12, 65, True),
    "i5-12600k": ("LGA1700", 12, 10, 16, 125, True),
    "i5-12600kf": ("LGA1700", 12, 10, 16, 125, False),
    "i7-12700": ("LGA1700", 12, 12, 20, 65, True),
    "i7-12700f": ("LGA1700", 12, 12, 20, 65, False),
    "i7-12700k": ("LGA1700", 12, 12, 20, 125, True),
    "i7-12700kf": ("LGA1700", 12, 12, 20, 125, False),
    "i9-12900k": ("LGA1700", 12, 16, 24, 125, True),
    "i9-12900kf": ("LGA1700", 12, 16, 24, 125, False),
    "i9-12900ks": ("LGA1700", 12, 16, 24, 150, True),
    # Intel LGA1700 (13th gen, Raptor Lake)
    "i3-13100": ("LGA1700", 13, 4, 8, 60, True),
    "i3-13100f": ("LGA1700", 13, 4, 8, 58, False),
    "i5-13400": ("LGA1700", 13, 10, 16, 65, True),
    "i5-13400f": ("LGA1700", 13, 10, 16, 65, False),
    "i5-13500": ("LGA1700", 13, 14, 20, 65, True),
    "i5-13600k": ("LGA1700", 13, 14, 20, 125, True),
    "i5-13600kf": ("LGA1700", 13, 14, 20, 125, False),
    "i7-13700": ("LGA1700", 13, 16, 24, 65, True),
    "i7-13700f": ("LGA1700", 13, 16, 24, 65, False),
    "i7-13700k": ("LGA1700", 13, 16, 24, 125, True),
    "i7-13700kf": ("LGA1700", 13, 16, 24, 125, False),
    "i9-13900k": ("LGA1700", 13, 24, 32, 125, True),
    "i9-13900kf": ("LGA1700", 13, 24, 32, 125, False),
    "i9-13900ks": ("LGA1700", 13, 24, 32, 150, True),
    # Intel LGA1700 (14th gen, Raptor Lake Refresh)
    "i3-14100": ("LGA1700", 14, 4, 8, 60, True),
    "i3-14100f": ("LGA1700", 14, 4, 8, 58, False),
    "i5-14400": ("LGA1700", 14, 10, 16, 65, True),
    "i5-14400f": ("LGA1700", 14, 10, 16, 65, False),
    "i5-14500": ("LGA1700", 14, 14, 20, 65, True),
    "i5-14600k": ("LGA1700", 14, 14, 20, 125, True),
    "i5-14600kf": ("LGA1700", 14, 14, 20, 125, False),
    "i7-14700": ("LGA1700", 14, 20, 28, 65, True),
    "i7-14700f": ("LGA1700", 14, 20, 28, 65, False),
    "i7-14700k": ("LGA1700", 14, 20, 28, 125, True),
    "i7-14700kf": ("LGA1700", 14, 20, 28, 125, False),
    "i9-14900k": ("LGA1700", 14, 24, 32, 125, True),
    "i9-14900kf": ("LGA1700", 14, 24, 32, 125, False),
    "i9-14900ks": ("LGA1700", 14, 24, 32, 150, True),
    # Intel LGA1851 (Core Ultra 200S, Arrow Lake - no hyperthreading)
    "ultra 5 225": ("LGA1851", 15, 10, 10, 65, True),
    "ultra 5 225f": ("LGA1851", 15, 10, 10, 65, False),
    "ultra 5 235": ("LGA1851", 15, 14, 14, 65, True),
    "ultra 5 245": ("LGA1851", 15, 14, 14, 65, True),
    "ultra 5 245k": ("LGA1851", 15, 14, 14, 125, True),
    "ultra 5 245kf": ("LGA1851", 15, 14, 14, 125, False),
    "ultra 7 265": ("LGA1851", 15, 20, 20, 65, True),
    "ultra 7 265f": ("LGA1851", 15, 20, 20, 65, False),
    "ultra 7 265k": ("LGA1851", 15, 20, 20, 125, True),
    "ultra 7 265kf": ("LGA1851", 15, 20, 20, 125, False),
    "ultra 9 285": ("LGA1851", 15, 24, 24, 65, True),
    "ultra 9 285k": ("LGA1851", 15, 24, 24, 125, True),
    # Intel Core Ultra 200S Plus (Arrow Lake Refresh, 2026)
    "ultra 5 250k plus": ("LGA1851", 15, 18, 18, 125, True),
    "ultra 5 250kf plus": ("LGA1851", 15, 18, 18, 125, False),
    "ultra 7 270k plus": ("LGA1851", 15, 24, 24, 125, True),
    # AMD AM3+ (FX)
    "fx-6300": ("AM3+", 0, 6, 6, 95, False),
    "fx-8320": ("AM3+", 0, 8, 8, 125, False),
    "fx-8350": ("AM3+", 0, 8, 8, 125, False),
    # AMD AM4 - Zen (1000 + 2000G APUs)
    "ryzen 3 1200": ("AM4", 1, 4, 4, 65, False),
    "ryzen 5 1400": ("AM4", 1, 4, 8, 65, False),
    "ryzen 5 1600": ("AM4", 1, 6, 12, 65, False),
    "ryzen 5 1600x": ("AM4", 1, 6, 12, 95, False),
    "ryzen 7 1700": ("AM4", 1, 8, 16, 65, False),
    "ryzen 7 1700x": ("AM4", 1, 8, 16, 95, False),
    "ryzen 7 1800x": ("AM4", 1, 8, 16, 95, False),
    "ryzen 3 2200g": ("AM4", 1, 4, 4, 65, True),
    "ryzen 5 2400g": ("AM4", 1, 4, 8, 65, True),
    # AMD AM4 - Zen+ (2000 + 3000G APUs)
    "ryzen 5 2600": ("AM4", 2, 6, 12, 65, False),
    "ryzen 5 2600x": ("AM4", 2, 6, 12, 95, False),
    "ryzen 7 2700": ("AM4", 2, 8, 16, 65, False),
    "ryzen 7 2700x": ("AM4", 2, 8, 16, 105, False),
    "ryzen 3 3200g": ("AM4", 2, 4, 4, 65, True),
    "ryzen 5 3400g": ("AM4", 2, 4, 8, 65, True),
    # AMD AM4 - Zen 2 (3000 + 4000G APUs)
    "ryzen 3 3100": ("AM4", 3, 4, 8, 65, False),
    "ryzen 3 3300x": ("AM4", 3, 4, 8, 65, False),
    "ryzen 5 3600": ("AM4", 3, 6, 12, 65, False),
    "ryzen 5 3600x": ("AM4", 3, 6, 12, 95, False),
    "ryzen 7 3700x": ("AM4", 3, 8, 16, 65, False),
    "ryzen 7 3800x": ("AM4", 3, 8, 16, 105, False),
    "ryzen 9 3900x": ("AM4", 3, 12, 24, 105, False),
    "ryzen 9 3950x": ("AM4", 3, 16, 32, 105, False),
    "ryzen 5 4600g": ("AM4", 3, 6, 12, 65, True),
    # AMD AM4 - Zen 3 (5000)
    "ryzen 5 5500": ("AM4", 5, 6, 12, 65, False),
    "ryzen 5 5600": ("AM4", 5, 6, 12, 65, False),
    "ryzen 5 5600x": ("AM4", 5, 6, 12, 65, False),
    "ryzen 5 5600g": ("AM4", 5, 6, 12, 65, True),
    "ryzen 7 5700g": ("AM4", 5, 8, 16, 65, True),
    "ryzen 7 5700x": ("AM4", 5, 8, 16, 65, False),
    "ryzen 7 5700x3d": ("AM4", 5, 8, 16, 105, False),
    "ryzen 7 5800x": ("AM4", 5, 8, 16, 105, False),
    "ryzen 7 5800x3d": ("AM4", 5, 8, 16, 105, False),
    "ryzen 9 5900x": ("AM4", 5, 12, 24, 105, False),
    "ryzen 9 5950x": ("AM4", 5, 16, 32, 105, False),
    # AMD AM5 - Zen 4 (7000)
    "ryzen 5 7500f": ("AM5", 7, 6, 12, 65, False),
    "ryzen 5 7600": ("AM5", 7, 6, 12, 65, True),
    "ryzen 5 7600x": ("AM5", 7, 6, 12, 105, True),
    "ryzen 7 7700": ("AM5", 7, 8, 16, 65, True),
    "ryzen 7 7700x": ("AM5", 7, 8, 16, 105, True),
    "ryzen 7 7800x3d": ("AM5", 7, 8, 16, 120, True),
    "ryzen 9 7900": ("AM5", 7, 12, 24, 65, True),
    "ryzen 9 7900x": ("AM5", 7, 12, 24, 170, True),
    "ryzen 9 7900x3d": ("AM5", 7, 12, 24, 120, True),
    "ryzen 9 7950x": ("AM5", 7, 16, 32, 170, True),
    "ryzen 9 7950x3d": ("AM5", 7, 16, 32, 120, True),
    # AMD AM5 - Zen 4 APU (8000G)
    "ryzen 5 8600g": ("AM5", 8, 6, 12, 65, True),
    "ryzen 7 8700g": ("AM5", 8, 8, 16, 65, True),
    # AMD AM5 - Zen 5 (9000)
    "ryzen 5 9600x": ("AM5", 9, 6, 12, 65, True),
    "ryzen 7 9700x": ("AM5", 9, 8, 16, 65, True),
    "ryzen 7 9800x3d": ("AM5", 9, 8, 16, 120, True),
    "ryzen 9 9900x": ("AM5", 9, 12, 24, 120, True),
    "ryzen 9 9900x3d": ("AM5", 9, 12, 24, 120, True),
    "ryzen 9 9950x": ("AM5", 9, 16, 32, 170, True),
    "ryzen 9 9950x3d": ("AM5", 9, 16, 32, 170, True),
    # ── Additions (2026-07): budget/mainstream people actually search ──
    "ryzen 3 4100": ("AM4", 3, 4, 8, 65, False),
    "ryzen 5 4500": ("AM4", 3, 6, 12, 65, False),
    "ryzen 5 5500gt": ("AM4", 5, 6, 12, 65, True),
    "ryzen 5 5600gt": ("AM4", 5, 6, 12, 65, True),
    "ryzen 5 8400f": ("AM5", 8, 6, 12, 65, False),
    "ryzen 5 8500g": ("AM5", 8, 6, 12, 65, True),
    "ryzen 5 9600": ("AM5", 9, 6, 12, 65, True),
    "ryzen 7 9700": ("AM5", 9, 8, 16, 65, True),
    "i5-11600": ("LGA1200", 11, 6, 12, 65, True),
    "i5-12600": ("LGA1700", 12, 6, 12, 65, True),
    "i9-12900": ("LGA1700", 12, 16, 24, 65, True),
    "i9-13900": ("LGA1700", 13, 24, 32, 65, True),
    "i9-14900": ("LGA1700", 14, 24, 32, 65, True),
    # ── Additions (2026-11-28): +68, every socket, older and budget parts ──
    # LGA1150
    "i3-4150": ("LGA1150", 4, 2, 4, 54, True),
    "i3-4170": ("LGA1150", 4, 2, 4, 54, True),
    "i5-4440": ("LGA1150", 4, 4, 4, 84, True),
    "i5-4670k": ("LGA1150", 4, 4, 4, 84, True),
    "i5-4690": ("LGA1150", 4, 4, 4, 84, True),
    "pentium g3258": ("LGA1150", 4, 2, 2, 53, True),
    "pentium g3220": ("LGA1150", 4, 2, 2, 54, True),
    "xeon e3-1230 v3": ("LGA1150", 4, 4, 8, 80, False),
    "xeon e3-1241 v3": ("LGA1150", 4, 4, 8, 80, False),
    # LGA1151
    "i3-6300": ("LGA1151", 6, 2, 4, 51, True),
    "i3-7350k": ("LGA1151", 7, 2, 4, 60, True),
    "i5-6600": ("LGA1151", 6, 4, 4, 65, True),
    "i5-7600": ("LGA1151", 7, 4, 4, 65, True),
    "pentium g4400": ("LGA1151", 6, 2, 2, 54, True),
    "pentium g4600": ("LGA1151", 7, 2, 4, 51, True),
    # LGA1151-2
    "i3-8300": ("LGA1151-2", 8, 4, 4, 62, True),
    "i3-9100": ("LGA1151-2", 9, 4, 4, 65, True),
    "i5-8600": ("LGA1151-2", 8, 6, 6, 65, True),
    "i5-9500": ("LGA1151-2", 9, 6, 6, 65, True),
    "i5-9600kf": ("LGA1151-2", 9, 6, 6, 95, False),
    "i7-9700kf": ("LGA1151-2", 9, 8, 8, 95, False),
    "i9-9900": ("LGA1151-2", 9, 8, 16, 65, True),
    "i9-9900ks": ("LGA1151-2", 9, 8, 16, 127, True),
    "pentium g5600": ("LGA1151-2", 8, 2, 4, 54, True),
    "pentium g5420": ("LGA1151-2", 9, 2, 4, 54, True),
    # LGA1200
    "i3-10300": ("LGA1200", 10, 4, 8, 62, True),
    "i3-10320": ("LGA1200", 10, 4, 8, 65, True),
    "i5-10600": ("LGA1200", 10, 6, 12, 65, True),
    "i9-10900": ("LGA1200", 10, 10, 20, 65, True),
    "i9-10900f": ("LGA1200", 10, 10, 20, 65, False),
    "i9-11900": ("LGA1200", 11, 8, 16, 65, True),
    "i9-11900f": ("LGA1200", 11, 8, 16, 65, False),
    "pentium g6405": ("LGA1200", 10, 2, 4, 58, True),
    "celeron g5905": ("LGA1200", 10, 2, 2, 58, True),
    # LGA1700
    "i3-12300": ("LGA1700", 12, 4, 8, 60, True),
    "i5-12490f": ("LGA1700", 12, 6, 12, 65, False),
    "i5-13600": ("LGA1700", 13, 14, 20, 65, True),
    "i5-14600": ("LGA1700", 14, 14, 20, 65, True),
    "i9-12900f": ("LGA1700", 12, 16, 24, 65, False),
    "i9-13900f": ("LGA1700", 13, 24, 32, 65, False),
    "i9-14900f": ("LGA1700", 14, 24, 32, 65, False),
    "pentium g7400": ("LGA1700", 12, 2, 4, 46, True),
    "celeron g6900": ("LGA1700", 12, 2, 2, 46, True),
    # AM4
    "ryzen 3 1300x": ("AM4", 1, 4, 4, 65, False),
    "ryzen 5 1500x": ("AM4", 1, 4, 8, 65, False),
    "athlon 200ge": ("AM4", 1, 2, 4, 35, True),
    "athlon 3000g": ("AM4", 2, 2, 4, 35, True),
    "ryzen 5 3500": ("AM4", 3, 6, 6, 65, False),
    "ryzen 5 3500x": ("AM4", 3, 6, 6, 65, False),
    "ryzen 5 3600xt": ("AM4", 3, 6, 12, 95, False),
    "ryzen 7 3800xt": ("AM4", 3, 8, 16, 105, False),
    "ryzen 9 3900": ("AM4", 3, 12, 24, 65, False),
    "ryzen 9 3900xt": ("AM4", 3, 12, 24, 105, False),
    "ryzen 3 5300g": ("AM4", 5, 4, 8, 65, True),
    "ryzen 5 5600t": ("AM4", 5, 6, 12, 65, False),
    "ryzen 5 5600x3d": ("AM4", 5, 6, 12, 105, False),
    "ryzen 7 5700": ("AM4", 5, 8, 16, 65, False),
    "ryzen 7 5800": ("AM4", 5, 8, 16, 65, False),
    "ryzen 9 5900": ("AM4", 5, 12, 24, 65, False),
    # AM5
    "ryzen 3 8300g": ("AM5", 8, 4, 8, 65, True),
    "ryzen 5 7400f": ("AM5", 7, 6, 12, 65, False),
    "ryzen 5 7600x3d": ("AM5", 7, 6, 12, 65, True),
    "ryzen 7 8700f": ("AM5", 8, 8, 16, 65, False),
    # AM3+
    "fx-4300": ("AM3+", 0, 4, 4, 95, False),
    "fx-6350": ("AM3+", 0, 6, 6, 125, False),
    "fx-8300": ("AM3+", 0, 8, 8, 95, False),
    "fx-8370": ("AM3+", 0, 8, 8, 125, False),
    "fx-9590": ("AM3+", 0, 8, 8, 220, False),
    # ── Additions (2026-12-13): LGA1155 and parts released up to September 2026 ──
    # Intel LGA1155 (2nd gen Sandy Bridge, 3rd gen Ivy Bridge)
    "i3-2100": ("LGA1155", 2, 2, 4, 65, True),
    "i3-2120": ("LGA1155", 2, 2, 4, 65, True),
    "i5-2300": ("LGA1155", 2, 4, 4, 95, True),
    "i5-2310": ("LGA1155", 2, 4, 4, 95, True),
    "i5-2320": ("LGA1155", 2, 4, 4, 95, True),
    "i5-2400": ("LGA1155", 2, 4, 4, 95, True),
    "i5-2500": ("LGA1155", 2, 4, 4, 95, True),
    "i5-2500k": ("LGA1155", 2, 4, 4, 95, True),
    "i5-2550k": ("LGA1155", 2, 4, 4, 95, False),
    "i7-2600": ("LGA1155", 2, 4, 8, 95, True),
    "i7-2600k": ("LGA1155", 2, 4, 8, 95, True),
    "i7-2700k": ("LGA1155", 2, 4, 8, 95, True),
    "i3-3220": ("LGA1155", 3, 2, 4, 55, True),
    "i3-3240": ("LGA1155", 3, 2, 4, 55, True),
    "i5-3330": ("LGA1155", 3, 4, 4, 77, True),
    "i5-3350p": ("LGA1155", 3, 4, 4, 69, False),
    "i5-3450": ("LGA1155", 3, 4, 4, 77, True),
    "i5-3470": ("LGA1155", 3, 4, 4, 77, True),
    "i5-3550": ("LGA1155", 3, 4, 4, 77, True),
    "i5-3570": ("LGA1155", 3, 4, 4, 77, True),
    "i5-3570k": ("LGA1155", 3, 4, 4, 77, True),
    "i7-3770": ("LGA1155", 3, 4, 8, 77, True),
    "i7-3770k": ("LGA1155", 3, 4, 8, 77, True),
    "pentium g2020": ("LGA1155", 3, 2, 2, 55, True),
    "pentium g2030": ("LGA1155", 3, 2, 2, 55, True),
    "xeon e3-1230 v2": ("LGA1155", 3, 4, 8, 69, False),
    "xeon e3-1240 v2": ("LGA1155", 3, 4, 8, 69, False),
    # more of LGA1150 ... LGA1200
    "i3-4330": ("LGA1150", 4, 2, 4, 54, True),
    "i3-4350": ("LGA1150", 4, 2, 4, 54, True),
    "i3-4360": ("LGA1150", 4, 2, 4, 54, True),
    "i3-4370": ("LGA1150", 4, 2, 4, 54, True),
    "i5-4430": ("LGA1150", 4, 4, 4, 84, True),
    "i5-4670": ("LGA1150", 4, 4, 4, 84, True),
    "i7-4771": ("LGA1150", 4, 4, 8, 84, True),
    "pentium g3240": ("LGA1150", 4, 2, 2, 53, True),
    "pentium g3260": ("LGA1150", 4, 2, 2, 53, True),
    "pentium g3420": ("LGA1150", 4, 2, 2, 53, True),
    "pentium g3440": ("LGA1150", 4, 2, 2, 53, True),
    "pentium g3450": ("LGA1150", 4, 2, 2, 53, True),
    "i3-6320": ("LGA1151", 6, 2, 4, 51, True),
    "pentium g4500": ("LGA1151", 6, 2, 2, 51, True),
    "celeron g3900": ("LGA1151", 6, 2, 2, 51, True),
    "i3-7300": ("LGA1151", 7, 2, 4, 51, True),
    "i3-7320": ("LGA1151", 7, 2, 4, 51, True),
    "pentium g4620": ("LGA1151", 7, 2, 4, 51, True),
    "celeron g3930": ("LGA1151", 7, 2, 2, 51, True),
    "i7-8086k": ("LGA1151-2", 8, 6, 12, 95, True),
    "pentium g5500": ("LGA1151-2", 8, 2, 4, 54, True),
    "celeron g4900": ("LGA1151-2", 8, 2, 2, 54, True),
    "i3-9300": ("LGA1151-2", 9, 4, 4, 62, True),
    "i3-9320": ("LGA1151-2", 9, 4, 4, 62, True),
    "i3-9350kf": ("LGA1151-2", 9, 4, 4, 91, False),
    "celeron g4930": ("LGA1151-2", 9, 2, 2, 54, True),
    "i3-10105": ("LGA1200", 10, 4, 8, 65, True),
    "i3-10305": ("LGA1200", 10, 4, 8, 65, True),
    "i3-10325": ("LGA1200", 10, 4, 8, 65, True),
    "i5-10505": ("LGA1200", 10, 6, 12, 65, True),
    "pentium g6500": ("LGA1200", 10, 2, 4, 58, True),
    "pentium g6600": ("LGA1200", 10, 2, 4, 58, True),
    "celeron g5900": ("LGA1200", 10, 2, 2, 58, True),
    "celeron g5920": ("LGA1200", 10, 2, 2, 58, True),
    # AMD
    "ryzen 5 2500x": ("AM4", 2, 4, 8, 65, False),
    "ryzen 3 2300x": ("AM4", 2, 4, 4, 65, False),
    "ryzen 3 4300g": ("AM4", 3, 4, 8, 65, True),
    "ryzen 7 4700g": ("AM4", 3, 8, 16, 65, True),
    "ryzen 3 5100": ("AM4", 5, 4, 8, 65, False),
    "ryzen 5 5500f": ("AM4", 5, 6, 12, 65, False),
    "ryzen 5 5500x3d": ("AM4", 5, 6, 12, 105, False),
    "ryzen 5 5600f": ("AM4", 5, 6, 12, 65, False),
    "ryzen 5 5600xt": ("AM4", 5, 6, 12, 65, False),
    "ryzen 7 5800xt": ("AM4", 5, 8, 16, 105, False),
    "ryzen 9 5900xt": ("AM4", 5, 16, 32, 105, False),
    "ryzen 5 7400": ("AM5", 7, 6, 12, 65, True),
    "ryzen 5 7500": ("AM5", 7, 6, 12, 65, True),
    "ryzen 5 7500x3d": ("AM5", 7, 6, 12, 65, True),
    "ryzen 7 7700x3d": ("AM5", 7, 8, 16, 120, True),
    "ryzen 5 9500f": ("AM5", 9, 6, 12, 65, False),
    "ryzen 7 9700f": ("AM5", 9, 8, 16, 65, False),
    "ryzen 7 9850x3d": ("AM5", 9, 8, 16, 120, True),
    "ryzen 9 9950x3d2": ("AM5", 9, 16, 32, 200, True),
    "ultra 3 205": ("LGA1851", 15, 8, 8, 57, True),
}

# ── GPUs: key -> (vram_gb, tdp_w, recommended_psu_w, perf_index, year) ───────
GPUS = {
    # NVIDIA GTX
    "gtx 750 ti": (2, 60, 300, 2, 2014),
    "gtx 960": (2, 120, 400, 4, 2015),
    "gtx 970": (4, 145, 500, 6, 2014),
    "gtx 980": (4, 165, 500, 7, 2014),
    "gtx 980 ti": (6, 250, 600, 9, 2015),
    "gtx 1050 ti": (4, 75, 300, 4, 2016),
    "gtx 1060": (6, 120, 400, 8, 2016),
    "gtx 1070": (8, 150, 500, 12, 2016),
    "gtx 1070 ti": (8, 180, 500, 13, 2017),
    "gtx 1080": (8, 180, 500, 15, 2016),
    "gtx 1080 ti": (11, 250, 600, 19, 2017),
    "gtx 1650": (4, 75, 300, 6, 2019),
    "gtx 1650 super": (4, 100, 350, 8, 2019),
    "gtx 1660": (6, 120, 450, 10, 2019),
    "gtx 1660 super": (6, 125, 450, 11, 2019),
    "gtx 1660 ti": (6, 120, 450, 11, 2019),
    # NVIDIA RTX 20
    "rtx 2060": (6, 160, 500, 16, 2019),
    "rtx 2060 super": (8, 175, 550, 18, 2019),
    "rtx 2070": (8, 175, 550, 19, 2018),
    "rtx 2070 super": (8, 215, 650, 22, 2019),
    "rtx 2080": (8, 215, 650, 24, 2018),
    "rtx 2080 super": (8, 250, 650, 25, 2019),
    "rtx 2080 ti": (11, 250, 650, 30, 2018),
    # NVIDIA RTX 30
    "rtx 3050": (8, 130, 550, 13, 2022),
    "rtx 3060": (12, 170, 550, 20, 2021),
    "rtx 3060 ti": (8, 200, 600, 27, 2020),
    "rtx 3070": (8, 220, 650, 31, 2020),
    "rtx 3070 ti": (8, 290, 750, 33, 2021),
    "rtx 3080": (10, 320, 750, 39, 2020),
    "rtx 3080 ti": (12, 350, 750, 42, 2021),
    "rtx 3090": (24, 350, 750, 43, 2020),
    "rtx 3090 ti": (24, 450, 850, 46, 2022),
    # NVIDIA RTX 40
    "rtx 4060": (8, 115, 550, 26, 2023),
    "rtx 4060 ti": (8, 160, 550, 32, 2023),
    "rtx 4070": (12, 200, 650, 44, 2023),
    "rtx 4070 super": (12, 220, 650, 49, 2024),
    "rtx 4070 ti": (12, 285, 700, 54, 2023),
    "rtx 4070 ti super": (16, 285, 700, 57, 2024),
    "rtx 4080": (16, 320, 750, 65, 2022),
    "rtx 4080 super": (16, 320, 750, 66, 2024),
    "rtx 4090": (24, 450, 850, 82, 2022),
    # NVIDIA RTX 50
    "rtx 5060": (8, 145, 550, 30, 2025),
    "rtx 5060 ti": (16, 180, 600, 36, 2025),
    "rtx 5070": (12, 250, 650, 51, 2025),
    "rtx 5070 ti": (16, 300, 750, 63, 2025),
    "rtx 5080": (16, 360, 850, 74, 2025),
    "rtx 5090": (32, 575, 1000, 100, 2025),
    # AMD Radeon
    "rx 570": (4, 150, 450, 5, 2017),
    "rx 580": (8, 185, 500, 6, 2017),
    "rx 590": (8, 225, 550, 7, 2018),
    "rx 5500 xt": (8, 130, 450, 9, 2019),
    "rx 5600 xt": (6, 150, 550, 14, 2020),
    "rx 5700": (8, 180, 600, 16, 2019),
    "rx 5700 xt": (8, 225, 600, 18, 2019),
    "rx 6500 xt": (4, 107, 400, 10, 2022),
    "rx 6600": (8, 132, 450, 20, 2021),
    "rx 6600 xt": (8, 160, 500, 23, 2021),
    "rx 6650 xt": (8, 176, 500, 24, 2022),
    "rx 6700 xt": (12, 230, 650, 30, 2021),
    "rx 6750 xt": (12, 250, 650, 31, 2022),
    "rx 6800": (16, 250, 650, 36, 2020),
    "rx 6800 xt": (16, 300, 750, 40, 2020),
    "rx 6900 xt": (16, 300, 850, 42, 2020),
    "rx 6950 xt": (16, 335, 850, 45, 2022),
    "rx 7600": (8, 165, 550, 26, 2023),
    "rx 7600 xt": (16, 190, 600, 28, 2024),
    "rx 7700 xt": (12, 245, 700, 38, 2023),
    "rx 7800 xt": (16, 263, 700, 47, 2023),
    "rx 7900 gre": (16, 260, 700, 52, 2024),
    "rx 7900 xt": (20, 315, 750, 60, 2022),
    "rx 7900 xtx": (24, 355, 800, 68, 2022),
    "rx 9060 xt": (16, 160, 550, 33, 2025),
    "rx 9070": (16, 220, 650, 56, 2025),
    "rx 9070 xt": (16, 304, 750, 64, 2025),
    # Intel Arc
    "arc a380": (6, 75, 400, 6, 2022),
    "arc a750": (8, 225, 600, 18, 2022),
    "arc a770": (16, 225, 600, 20, 2022),
    "arc b570": (10, 150, 500, 20, 2024),
    "arc b580": (12, 190, 600, 24, 2024),
    # ── Additions (2026-07): common budget + newer cards (all reachable) ──
    "arc a580": (8, 175, 550, 17, 2023),
    "gtx 1050": (2, 75, 300, 3, 2016),
    "gtx 1630": (4, 75, 300, 4, 2022),
    "rx 6400": (4, 53, 400, 8, 2022),
    "rx 9060": (8, 150, 500, 30, 2025),
    # ── Additions (2026-11-28): +63 ──
    # older desktop cards (still in many PCs)
    "gt 710": (2, 19, 300, 1, 2014),
    "gt 730": (2, 38, 300, 1, 2014),
    "gt 1030": (2, 30, 300, 1, 2017),
    "gtx 650": (1, 64, 400, 1, 2012),
    "gtx 660": (2, 140, 450, 2, 2012),
    "gtx 660 ti": (2, 150, 450, 3, 2012),
    "gtx 670": (2, 170, 500, 3, 2012),
    "gtx 680": (2, 195, 550, 4, 2012),
    "gtx 760": (2, 170, 500, 3, 2013),
    "gtx 770": (2, 230, 600, 4, 2013),
    "gtx 780": (3, 250, 600, 5, 2013),
    "gtx 780 ti": (3, 250, 600, 6, 2013),
    "gtx 950": (2, 90, 350, 3, 2015),
    "rx 460": (4, 75, 350, 2, 2016),
    "rx 470": (4, 120, 450, 5, 2016),
    "rx 480": (8, 150, 500, 6, 2016),
    "rx 550": (2, 50, 300, 1, 2017),
    "rx 560": (4, 75, 350, 3, 2017),
    "rx vega 56": (8, 210, 650, 11, 2017),
    "rx vega 64": (8, 295, 750, 13, 2017),
    "radeon vii": (16, 300, 750, 17, 2019),
    "rtx 5050": (8, 130, 550, 21, 2025),
    "arc a310": (4, 75, 300, 4, 2022),
    # laptop GPUs: a laptop's card cannot be swapped, but it must be named
    # right ("RTX 4060 Laptop GPU" was read as the desktop RTX 4060). Power
    # (TGP) varies by laptop: tdp is the usual top; psu 0 = not applicable.
    "mx 450 laptop": (2, 25, 0, 2, 2020),
    "mx 550 laptop": (2, 25, 0, 2, 2022),
    "gtx 1650 laptop": (4, 50, 0, 5, 2019),
    "gtx 1650 ti laptop": (4, 50, 0, 6, 2020),
    "gtx 1660 ti laptop": (6, 80, 0, 9, 2019),
    "rtx 2050 laptop": (4, 45, 0, 5, 2021),
    "rtx 2060 laptop": (6, 90, 0, 13, 2019),
    "rtx 2070 laptop": (8, 115, 0, 15, 2019),
    "rtx 2080 laptop": (8, 150, 0, 18, 2019),
    "rtx 3050 laptop": (4, 80, 0, 9, 2021),
    "rtx 3050 ti laptop": (4, 80, 0, 10, 2021),
    "rtx 3060 laptop": (6, 115, 0, 17, 2021),
    "rtx 3070 laptop": (8, 125, 0, 22, 2021),
    "rtx 3070 ti laptop": (8, 125, 0, 24, 2022),
    "rtx 3080 laptop": (8, 150, 0, 26, 2021),
    "rtx 3080 ti laptop": (16, 150, 0, 31, 2022),
    "rtx 4050 laptop": (6, 115, 0, 16, 2023),
    "rtx 4060 laptop": (8, 115, 0, 20, 2023),
    "rtx 4070 laptop": (8, 115, 0, 23, 2023),
    "rtx 4080 laptop": (12, 150, 0, 40, 2023),
    "rtx 4090 laptop": (16, 150, 0, 48, 2023),
    "rtx 5060 laptop": (8, 115, 0, 22, 2025),
    "rtx 5070 laptop": (8, 115, 0, 25, 2025),
    "rtx 5070 ti laptop": (12, 140, 0, 32, 2025),
    "rtx 5080 laptop": (16, 175, 0, 45, 2025),
    "rtx 5090 laptop": (24, 175, 0, 55, 2025),
    "rx 6500m": (4, 50, 0, 7, 2022),
    "rx 6600m": (8, 100, 0, 17, 2021),
    "rx 6650m": (8, 120, 0, 18, 2022),
    "rx 6700m": (10, 135, 0, 21, 2021),
    "rx 6800m": (12, 145, 0, 25, 2021),
    "rx 6850m xt": (12, 165, 0, 27, 2022),
    "rx 7600s": (8, 75, 0, 16, 2023),
    "rx 7600m": (8, 90, 0, 18, 2023),
    "rx 7600m xt": (8, 120, 0, 20, 2023),
    "rx 7700s": (8, 100, 0, 20, 2023),
    "arc a370m": (4, 50, 0, 6, 2022),
    "arc a550m": (8, 80, 0, 9, 2022),
    "arc a730m": (12, 120, 0, 13, 2022),
    "arc a770m": (16, 150, 0, 17, 2022),
    # ── Additions (2026-12-13): new cards, and the old Radeons games still name ──
    "rx 9050": (8, 92, 450, 16, 2026),
    "rx 9070 gre": (12, 220, 650, 48, 2025),
    "gt 740": (2, 64, 400, 1, 2014),
    "gtx 1060 3gb": (3, 120, 400, 7, 2016),
    "r7 240": (2, 30, 400, 1, 2013),
    "r7 250": (2, 75, 400, 1, 2013),
    "r7 260x": (2, 115, 450, 2, 2013),
    "r7 265": (2, 150, 500, 2, 2014),
    "r7 360": (2, 100, 450, 2, 2015),
    "r7 370": (4, 110, 450, 3, 2015),
    "r9 270": (2, 150, 500, 3, 2013),
    "r9 270x": (2, 180, 500, 3, 2013),
    "r9 280": (3, 250, 600, 4, 2014),
    "r9 280x": (3, 250, 600, 4, 2013),
    "r9 285": (2, 190, 500, 4, 2014),
    "r9 290": (4, 250, 650, 5, 2013),
    "r9 290x": (4, 250, 650, 6, 2013),
    "r9 380": (4, 190, 500, 4, 2015),
    "r9 380x": (4, 190, 500, 5, 2015),
    "r9 390": (8, 275, 750, 6, 2015),
    "r9 390x": (8, 275, 750, 7, 2015),
    "r9 fury": (4, 275, 750, 8, 2015),
    "hd 7750": (1, 55, 400, 1, 2012),
    "hd 7770": (1, 80, 450, 1, 2012),
    "hd 7850": (2, 130, 500, 2, 2012),
    "hd 7870": (2, 175, 500, 3, 2012),
    "hd 7950": (3, 200, 500, 3, 2012),
    "hd 7970": (3, 250, 600, 4, 2011),
}

GPU_NOTES = {
    "rtx 5060 ti": "Data is for the 16 GB model; the 8 GB one is as fast until a game needs more memory.",
    "rx 9060 xt": "Data is for the 16 GB model; the 8 GB one is as fast until a game needs more memory.",
    "rtx 4060 ti": "Data is for the 8 GB model; there is also a 16 GB one.",
    "rtx 3050": "Data is for the 8 GB model; the 6 GB one is slower (about 20%) and needs no power cable.",
    "gtx 1060 3gb": "Fewer cores than the 6 GB model, and 3 GB is too little for many games of today.",
    "rx 9050": "Sold with 4 or 8 GB; data is for the 8 GB model.",
    "gtx 1060": "Data is for the 6 GB model (the 3 GB one is cut down).",
    "rx 6500 xt": "Runs at PCIe x4 - loses noticeable performance on PCIe 3.0 boards.",
    "rtx 4080": "Uses the 16-pin 12VHPWR connector (adapter in the box, native ATX 3.x cable recommended).",
    "rtx 4080 super": "Uses the 16-pin 12VHPWR connector (adapter in the box, native ATX 3.x cable recommended).",
    "rtx 4090": "Uses the 16-pin 12VHPWR connector - a modern ATX 3.x PSU is strongly recommended.",
    "rtx 5080": "Uses the 12V-2x6 connector - a modern ATX 3.x PSU is strongly recommended.",
    "rtx 5090": "Uses the 12V-2x6 connector and draws 575 W alone - ATX 3.1 PSU required in practice.",
}


# ── Record accessors (the engine reads through these) ────────────────────────
def _fmt_model(token: str) -> str:
    """'i5-11400f' -> 'i5-11400F', 'ryzen 7 5800x3d' -> 'Ryzen 7 5800X3D',
    'rx 7900 xtx' -> 'RX 7900 XTX', 'gtx 1660 super' -> 'GTX 1660 SUPER'."""
    up_words = {"rx", "gtx", "rtx", "xt", "xtx", "gre", "super", "gt", "mx", "r7", "r9", "hd"}
    out = []
    for w in token.split():
        if w in up_words:
            out.append(w.upper())
        elif w == "arc":
            out.append("Arc")
        elif w.startswith("fx-"):              # fx-8350 -> FX-8350
            out.append("FX-" + w[3:])
        elif w == "ti":
            out.append("Ti")
        elif w[:1] == "i" and "-" in w:            # i5-11400f
            head, _, tail = w.partition("-")
            out.append(head + "-" + tail.upper())
        elif w[:1].isdigit():                      # 5800x3d, 245k, 1231
            out.append(w.upper())
        elif w[:1] == "g" and w[1:2].isdigit():    # g4560
            out.append(w.upper())
        elif w[:1] == "e" and "-" in w:            # e3-1231
            out.append(w.upper())
        elif w[:1] in ("a", "b") and w[1:2].isdigit():   # arc a750/b580
            out.append(w.upper())
        elif w.startswith("v") and w[1:2].isdigit():     # v3
            out.append(w)
        else:
            out.append(w.capitalize())
    return " ".join(out)


def cpu_record(key: str):
    """Full dict for a CPU key, or None."""
    row = CPUS.get(key)
    if not row:
        return None
    socket, gen, cores, threads, tdp, igpu = row
    vendor = SOCKETS[socket]["vendor"]
    prefix = "Intel " if vendor == "intel" else "AMD "
    if key.startswith("i") or key.startswith("ultra"):
        prefix = "Intel Core "
    return {"key": key, "kind": "cpu", "socket": socket, "gen": gen,
            "cores": cores, "threads": threads, "tdp": tdp, "igpu": igpu,
            "vendor": vendor, "label": prefix + _fmt_model(key)}


def gpu_record(key: str):
    """Full dict for a GPU key, or None."""
    row = GPUS.get(key)
    if not row:
        return None
    vram, tdp, psu, perf, year = row
    laptop = key.endswith(" laptop") or (key.startswith(("rx ", "arc ")) and key.split()[1][-1:] in ("m", "s")) \
        or key.endswith(" m xt") or key.endswith("m xt")
    base = key[:-len(" laptop")] if key.endswith(" laptop") else key
    if key == "radeon vii":
        label = "AMD Radeon VII"
    elif base.startswith(("rx", "r7 ", "r9 ", "hd ")):
        label = "AMD Radeon " + _fmt_model(base).replace("Vega", "Vega")
    elif base.startswith("arc"):
        label = "Intel " + _fmt_model(base)
    elif base.startswith("mx"):
        label = "NVIDIA GeForce " + base.upper()
    else:
        label = "NVIDIA GeForce " + _fmt_model(base)
    if key.endswith(" laptop"):
        label += " Laptop GPU"
    note = GPU_NOTES.get(key, "")
    if laptop and not note:
        note = ("A laptop graphics chip: it cannot be swapped, and its speed depends on the "
                "power limit the laptop maker set (TGP).")
    return {"key": key, "kind": "gpu", "vram_gb": vram, "tdp": tdp,
            "rec_psu": psu, "perf": perf, "year": year, "laptop": bool(laptop),
            "note": note, "label": label}


# ── Motherboards (2026-11-28) ────────────────────────────────────────────────
# Popular boards as Windows names them (Win32_BaseBoard Product, folded:
# lowercase, punctuation as spaces). The chipset is what the engine already
# reasons with; slots says how many RAM sticks fit, the thing a board's NAME
# does not tell and RAM advice needs ("2 slots, 1 used: add the same stick").
# key -> (chipset, form factor, ram slots, ddr)
BOARDS = {
    # MSI
    "pro b760m e ddr4": ("B760", "mATX", 2, "DDR4"),
    "pro b760m a wifi ddr4": ("B760", "mATX", 4, "DDR4"),
    "mag b760 tomahawk wifi ddr4": ("B760", "ATX", 4, "DDR4"),
    "mag b760m mortar wifi": ("B760", "mATX", 4, "DDR5"),
    "pro z790 p wifi": ("Z790", "ATX", 4, "DDR5"),
    "mag z790 tomahawk wifi": ("Z790", "ATX", 4, "DDR5"),
    "mag b660m mortar ddr4": ("B660", "mATX", 4, "DDR4"),
    "pro b660m a ddr4": ("B660", "mATX", 4, "DDR4"),
    "pro h610m e ddr4": ("H610", "mATX", 2, "DDR4"),
    "pro h610m g ddr4": ("H610", "mATX", 2, "DDR4"),
    "pro b650 p wifi": ("B650", "ATX", 4, "DDR5"),
    "mag b650 tomahawk wifi": ("B650", "ATX", 4, "DDR5"),
    "pro b650m a wifi": ("B650", "mATX", 4, "DDR5"),
    "pro x870 p wifi": ("X870", "ATX", 4, "DDR5"),
    "mag b850 tomahawk max wifi": ("B850", "ATX", 4, "DDR5"),
    "mag b550 tomahawk": ("B550", "ATX", 4, "DDR4"),
    "mag b550m mortar": ("B550", "mATX", 4, "DDR4"),
    "mag b550m bazooka": ("B550", "mATX", 4, "DDR4"),
    "b550 a pro": ("B550", "ATX", 4, "DDR4"),
    "mag x570 tomahawk wifi": ("X570", "ATX", 4, "DDR4"),
    "mpg x570 gaming plus": ("X570", "ATX", 4, "DDR4"),
    "b450 tomahawk max": ("B450", "ATX", 4, "DDR4"),
    "b450m pro vdh max": ("B450", "mATX", 4, "DDR4"),
    "b450m a pro max": ("B450", "mATX", 2, "DDR4"),
    "a520m a pro": ("A520", "mATX", 2, "DDR4"),
    "b460m a pro": ("B460", "mATX", 2, "DDR4"),
    "z390 a pro": ("Z390", "ATX", 4, "DDR4"),
    "b360m pro vdh": ("B360", "mATX", 4, "DDR4"),
    "h310m pro vdh": ("H310", "mATX", 2, "DDR4"),
    # ASUS
    "prime b450m a": ("B450", "mATX", 4, "DDR4"),
    "prime b450m k": ("B450", "mATX", 2, "DDR4"),
    "rog strix b450 f gaming": ("B450", "ATX", 4, "DDR4"),
    "tuf b450m plus gaming": ("B450", "mATX", 4, "DDR4"),
    "prime b550m a": ("B550", "mATX", 4, "DDR4"),
    "tuf gaming b550 plus": ("B550", "ATX", 4, "DDR4"),
    "rog strix b550 f gaming": ("B550", "ATX", 4, "DDR4"),
    "prime a520m k": ("A520", "mATX", 2, "DDR4"),
    "tuf gaming x570 plus": ("X570", "ATX", 4, "DDR4"),
    "prime b660m a d4": ("B660", "mATX", 4, "DDR4"),
    "prime h610m e d4": ("H610", "mATX", 2, "DDR4"),
    "tuf gaming b760 plus wifi": ("B760", "ATX", 4, "DDR5"),
    "prime b760m a": ("B760", "mATX", 4, "DDR5"),
    "prime z790 p": ("Z790", "ATX", 4, "DDR5"),
    "rog strix z790 e gaming wifi": ("Z790", "ATX", 4, "DDR5"),
    "rog strix z690 a gaming wifi d4": ("Z690", "ATX", 4, "DDR4"),
    "tuf gaming b650 plus wifi": ("B650", "ATX", 4, "DDR5"),
    "prime b650m a": ("B650", "mATX", 4, "DDR5"),
    "rog strix b650e f gaming wifi": ("B650E", "ATX", 4, "DDR5"),
    "prime b360m a": ("B360", "mATX", 4, "DDR4"),
    "prime h310m e": ("H310", "mATX", 2, "DDR4"),
    # Gigabyte
    "b450 aorus elite": ("B450", "ATX", 4, "DDR4"),
    "b450m ds3h": ("B450", "mATX", 4, "DDR4"),
    "b450m s2h": ("B450", "mATX", 2, "DDR4"),
    "b550 aorus elite": ("B550", "ATX", 4, "DDR4"),
    "b550 gaming x": ("B550", "ATX", 4, "DDR4"),
    "b550m ds3h": ("B550", "mATX", 4, "DDR4"),
    "a520m s2h": ("A520", "mATX", 2, "DDR4"),
    "x570 aorus elite": ("X570", "ATX", 4, "DDR4"),
    "b660m ds3h ddr4": ("B660", "mATX", 4, "DDR4"),
    "b760m ds3h ddr4": ("B760", "mATX", 4, "DDR4"),
    "b760 gaming x ddr4": ("B760", "ATX", 4, "DDR4"),
    "h610m s2h ddr4": ("H610", "mATX", 2, "DDR4"),
    "z790 aorus elite ax": ("Z790", "ATX", 4, "DDR5"),
    "b650 aorus elite ax": ("B650", "ATX", 4, "DDR5"),
    "b650m ds3h": ("B650", "mATX", 4, "DDR5"),
    "b365m ds3h": ("B365", "mATX", 4, "DDR4"),
    "h310m s2": ("H310", "mATX", 2, "DDR4"),
    # ASRock
    "b450m hdv": ("B450", "mATX", 2, "DDR4"),
    "b450m pro4": ("B450", "mATX", 4, "DDR4"),
    "b550m pro4": ("B550", "mATX", 4, "DDR4"),
    "b550 phantom gaming 4": ("B550", "ATX", 4, "DDR4"),
    "a520m hdv": ("A520", "mATX", 2, "DDR4"),
    "x570 phantom gaming 4": ("X570", "ATX", 4, "DDR4"),
    "b660m pro rs": ("B660", "mATX", 4, "DDR4"),
    "b760m pro rs": ("B760", "mATX", 4, "DDR5"),
    "h610m hdv": ("H610", "mATX", 2, "DDR4"),
    "b650m pro rs": ("B650", "mATX", 4, "DDR5"),
    "b650 pro rs": ("B650", "ATX", 4, "DDR5"),
    # ── Additions (2026-12-13) ──
    # MSI
    "pro z790 p wifi ddr4": ("Z790", "ATX", 4, "DDR4"),
    "mag z790 tomahawk wifi ddr4": ("Z790", "ATX", 4, "DDR4"),
    "mag b760m mortar wifi ddr4": ("B760", "mATX", 4, "DDR4"),
    "mag b760 tomahawk wifi": ("B760", "ATX", 4, "DDR5"),
    "pro b760 p wifi ddr4": ("B760", "ATX", 4, "DDR4"),
    "mag z690 tomahawk wifi ddr4": ("Z690", "ATX", 4, "DDR4"),
    "pro z690 a ddr4": ("Z690", "ATX", 4, "DDR4"),
    "pro z690 a wifi ddr4": ("Z690", "ATX", 4, "DDR4"),
    "pro z690 a wifi": ("Z690", "ATX", 4, "DDR5"),
    "pro b660m b ddr4": ("B660", "mATX", 2, "DDR4"),
    "mag b660 tomahawk wifi ddr4": ("B660", "ATX", 4, "DDR4"),
    "mag b650m mortar wifi": ("B650", "mATX", 4, "DDR5"),
    "mpg b650 edge wifi": ("B650", "ATX", 4, "DDR5"),
    "b650 gaming plus wifi": ("B650", "ATX", 4, "DDR5"),
    "mag x670e tomahawk wifi": ("X670E", "ATX", 4, "DDR5"),
    "mag x870 tomahawk wifi": ("X870", "ATX", 4, "DDR5"),
    "mag b850m mortar wifi": ("B850", "mATX", 4, "DDR5"),
    "pro b850 p wifi": ("B850", "ATX", 4, "DDR5"),
    "pro z890 p wifi": ("Z890", "ATX", 4, "DDR5"),
    "mag z890 tomahawk wifi": ("Z890", "ATX", 4, "DDR5"),
    "mag b860 tomahawk wifi": ("B860", "ATX", 4, "DDR5"),
    "pro b860 p wifi": ("B860", "ATX", 4, "DDR5"),
    "b450 gaming plus max": ("B450", "ATX", 4, "DDR4"),
    "b450m mortar max": ("B450", "mATX", 4, "DDR4"),
    "b450 a pro max": ("B450", "ATX", 4, "DDR4"),
    "b450 tomahawk": ("B450", "ATX", 4, "DDR4"),
    "b350 tomahawk": ("B350", "ATX", 4, "DDR4"),
    "b350m pro vdh": ("B350", "mATX", 4, "DDR4"),
    "b350m mortar": ("B350", "mATX", 4, "DDR4"),
    "b350 pc mate": ("B350", "ATX", 4, "DDR4"),
    "a320m a pro": ("A320", "mATX", 2, "DDR4"),
    "x470 gaming plus": ("X470", "ATX", 4, "DDR4"),
    "x370 gaming pro carbon": ("X370", "ATX", 4, "DDR4"),
    "x570 a pro": ("X570", "ATX", 4, "DDR4"),
    "mpg x570 gaming edge wifi": ("X570", "ATX", 4, "DDR4"),
    "mpg b550 gaming plus": ("B550", "ATX", 4, "DDR4"),
    "mpg b550 gaming edge wifi": ("B550", "ATX", 4, "DDR4"),
    "b550m pro vdh wifi": ("B550", "mATX", 4, "DDR4"),
    "mag b560m mortar": ("B560", "mATX", 4, "DDR4"),
    "mag b560 tomahawk wifi": ("B560", "ATX", 4, "DDR4"),
    "b560m pro vdh": ("B560", "mATX", 4, "DDR4"),
    "b560m a pro": ("B560", "mATX", 2, "DDR4"),
    "h510m a pro": ("H510", "mATX", 2, "DDR4"),
    "mag b460m mortar": ("B460", "mATX", 4, "DDR4"),
    "mag b460 tomahawk": ("B460", "ATX", 4, "DDR4"),
    "mpg z490 gaming plus": ("Z490", "ATX", 4, "DDR4"),
    "z490 a pro": ("Z490", "ATX", 4, "DDR4"),
    "mag z490 tomahawk": ("Z490", "ATX", 4, "DDR4"),
    "mpg z390 gaming plus": ("Z390", "ATX", 4, "DDR4"),
    "mpg z390 gaming edge ac": ("Z390", "ATX", 4, "DDR4"),
    "mag z390 tomahawk": ("Z390", "ATX", 4, "DDR4"),
    "z370 a pro": ("Z370", "ATX", 4, "DDR4"),
    "b250m pro vdh": ("B250", "mATX", 4, "DDR4"),
    "h110m pro vdh": ("H110", "mATX", 2, "DDR4"),
    "z170a gaming m5": ("Z170", "ATX", 4, "DDR4"),
    "z270 gaming pro carbon": ("Z270", "ATX", 4, "DDR4"),
    "z97 gaming 5": ("Z97", "ATX", 4, "DDR3"),
    "h81m p33": ("H81", "mATX", 2, "DDR3"),
    "b85m e45": ("B85", "mATX", 4, "DDR3"),
    "z77a g45": ("Z77", "ATX", 4, "DDR3"),
    "z87 g45 gaming": ("Z87", "ATX", 4, "DDR3"),
    "p67a gd65": ("P67", "ATX", 4, "DDR3"),
    # ASUS
    "prime b760m a d4": ("B760", "mATX", 4, "DDR4"),
    "prime b760m a wifi d4": ("B760", "mATX", 4, "DDR4"),
    "prime z790 p d4": ("Z790", "ATX", 4, "DDR4"),
    "prime z790 p wifi d4": ("Z790", "ATX", 4, "DDR4"),
    "tuf gaming b760 plus wifi d4": ("B760", "ATX", 4, "DDR4"),
    "tuf gaming b760m plus wifi d4": ("B760", "mATX", 4, "DDR4"),
    "tuf gaming b760m plus wifi": ("B760", "mATX", 4, "DDR5"),
    "prime b350 plus": ("B350", "ATX", 4, "DDR4"),
    "prime b350m a": ("B350", "mATX", 4, "DDR4"),
    "prime a320m k": ("A320", "mATX", 2, "DDR4"),
    "prime x370 pro": ("X370", "ATX", 4, "DDR4"),
    "prime x470 pro": ("X470", "ATX", 4, "DDR4"),
    "rog strix x470 f gaming": ("X470", "ATX", 4, "DDR4"),
    "prime x570 p": ("X570", "ATX", 4, "DDR4"),
    "prime x570 pro": ("X570", "ATX", 4, "DDR4"),
    "rog strix x570 e gaming": ("X570", "ATX", 4, "DDR4"),
    "rog strix x570 f gaming": ("X570", "ATX", 4, "DDR4"),
    "rog strix b550 a gaming": ("B550", "ATX", 4, "DDR4"),
    "rog strix b550 i gaming": ("B550", "ITX", 2, "DDR4"),
    "rog strix b450 i gaming": ("B450", "ITX", 2, "DDR4"),
    "tuf gaming b550m plus": ("B550", "mATX", 4, "DDR4"),
    "prime b550 plus": ("B550", "ATX", 4, "DDR4"),
    "prime b450 plus": ("B450", "ATX", 4, "DDR4"),
    "tuf b450 plus gaming": ("B450", "ATX", 4, "DDR4"),
    "prime a520m a": ("A520", "mATX", 4, "DDR4"),
    "prime a520m e": ("A520", "mATX", 2, "DDR4"),
    "tuf gaming b660m plus d4": ("B660", "mATX", 4, "DDR4"),
    "tuf gaming b660m plus wifi d4": ("B660", "mATX", 4, "DDR4"),
    "tuf gaming b660 plus wifi d4": ("B660", "ATX", 4, "DDR4"),
    "tuf gaming z690 plus wifi d4": ("Z690", "ATX", 4, "DDR4"),
    "prime z690 p d4": ("Z690", "ATX", 4, "DDR4"),
    "rog strix b660 a gaming wifi d4": ("B660", "ATX", 4, "DDR4"),
    "prime h610m k d4": ("H610", "mATX", 2, "DDR4"),
    "rog strix b650e i gaming wifi": ("B650E", "ITX", 2, "DDR5"),
    "rog strix b650 a gaming wifi": ("B650", "ATX", 4, "DDR5"),
    "tuf gaming b650m plus wifi": ("B650", "mATX", 4, "DDR5"),
    "tuf gaming x670e plus wifi": ("X670E", "ATX", 4, "DDR5"),
    "prime x670 p wifi": ("X670", "ATX", 4, "DDR5"),
    "prime b650 plus": ("B650", "ATX", 4, "DDR5"),
    "tuf gaming x870 plus wifi": ("X870", "ATX", 4, "DDR5"),
    "rog strix x870e e gaming wifi": ("X870E", "ATX", 4, "DDR5"),
    "tuf gaming b850 plus wifi": ("B850", "ATX", 4, "DDR5"),
    "tuf gaming b850m plus wifi": ("B850", "mATX", 4, "DDR5"),
    "prime z890 p": ("Z890", "ATX", 4, "DDR5"),
    "tuf gaming z890 plus wifi": ("Z890", "ATX", 4, "DDR5"),
    "tuf gaming b860 plus wifi": ("B860", "ATX", 4, "DDR5"),
    "prime b460m a": ("B460", "mATX", 4, "DDR4"),
    "prime h410m e": ("H410", "mATX", 2, "DDR4"),
    "prime h510m e": ("H510", "mATX", 2, "DDR4"),
    "prime b560m a": ("B560", "mATX", 4, "DDR4"),
    "tuf gaming b560m plus": ("B560", "mATX", 4, "DDR4"),
    "prime z390 a": ("Z390", "ATX", 4, "DDR4"),
    "prime z390 p": ("Z390", "ATX", 4, "DDR4"),
    "rog strix z390 f gaming": ("Z390", "ATX", 4, "DDR4"),
    "rog strix z390 e gaming": ("Z390", "ATX", 4, "DDR4"),
    "prime h310m k": ("H310", "mATX", 2, "DDR4"),
    "prime z370 p": ("Z370", "ATX", 4, "DDR4"),
    "prime z370 a": ("Z370", "ATX", 4, "DDR4"),
    "rog strix z370 f gaming": ("Z370", "ATX", 4, "DDR4"),
    "prime b250m a": ("B250", "mATX", 4, "DDR4"),
    "prime b250m k": ("B250", "mATX", 2, "DDR4"),
    "prime z270 a": ("Z270", "ATX", 4, "DDR4"),
    "h110m k": ("H110", "mATX", 2, "DDR4"),
    "h110m a m 2": ("H110", "mATX", 2, "DDR4"),
    "z170 a": ("Z170", "ATX", 4, "DDR4"),
    "z170 pro gaming": ("Z170", "ATX", 4, "DDR4"),
    "h81m k": ("H81", "mATX", 2, "DDR3"),
    "h81m plus": ("H81", "mATX", 2, "DDR3"),
    "b85m g": ("B85", "mATX", 4, "DDR3"),
    "h97 plus": ("H97", "ATX", 4, "DDR3"),
    "z97 a": ("Z97", "ATX", 4, "DDR3"),
    "z97 k": ("Z97", "ATX", 4, "DDR3"),
    "z87 a": ("Z87", "ATX", 4, "DDR3"),
    "p8h61 m lx": ("H61", "mATX", 2, "DDR3"),
    "p8z77 v": ("Z77", "ATX", 4, "DDR3"),
    "p8z77 v lk": ("Z77", "ATX", 4, "DDR3"),
    "p8b75 m": ("B75", "mATX", 4, "DDR3"),
    "m5a97 r2 0": ("970", "ATX", 4, "DDR3"),
    "m5a78l m usb3": ("760G", "mATX", 4, "DDR3"),
    "sabertooth 990fx r2 0": ("990FX", "ATX", 4, "DDR3"),
    "m5a99fx pro r2 0": ("990FX", "ATX", 4, "DDR3"),
    # Gigabyte
    "z790 aorus elite ax ddr4": ("Z790", "ATX", 4, "DDR4"),
    "b550 aorus elite v2": ("B550", "ATX", 4, "DDR4"),
    "b550 aorus pro": ("B550", "ATX", 4, "DDR4"),
    "b550m aorus elite": ("B550", "mATX", 4, "DDR4"),
    "b550i aorus pro ax": ("B550", "ITX", 2, "DDR4"),
    "x570 gaming x": ("X570", "ATX", 4, "DDR4"),
    "x570 aorus pro": ("X570", "ATX", 4, "DDR4"),
    "x570 ud": ("X570", "ATX", 4, "DDR4"),
    "b450 aorus m": ("B450", "mATX", 4, "DDR4"),
    "b450m gaming": ("B450", "mATX", 2, "DDR4"),
    "b450 gaming x": ("B450", "ATX", 4, "DDR4"),
    "b450 aorus pro": ("B450", "ATX", 4, "DDR4"),
    "a320m s2h": ("A320", "mATX", 2, "DDR4"),
    "b660 gaming x ddr4": ("B660", "ATX", 4, "DDR4"),
    "b660 ds3h ddr4": ("B660", "ATX", 4, "DDR4"),
    "b760m ds3h": ("B760", "mATX", 4, "DDR5"),
    "b760 ds3h ddr4": ("B760", "ATX", 4, "DDR4"),
    "z690 ud ddr4": ("Z690", "ATX", 4, "DDR4"),
    "z690 aorus elite ddr4": ("Z690", "ATX", 4, "DDR4"),
    "z690 aorus elite ax ddr4": ("Z690", "ATX", 4, "DDR4"),
    "z690 gaming x ddr4": ("Z690", "ATX", 4, "DDR4"),
    "z790 ud": ("Z790", "ATX", 4, "DDR5"),
    "z790 gaming x ax": ("Z790", "ATX", 4, "DDR5"),
    "b650 gaming x ax": ("B650", "ATX", 4, "DDR5"),
    "b650 eagle ax": ("B650", "ATX", 4, "DDR5"),
    "b650m aorus elite ax": ("B650", "mATX", 4, "DDR5"),
    "x670 aorus elite ax": ("X670", "ATX", 4, "DDR5"),
    "x670 gaming x ax": ("X670", "ATX", 4, "DDR5"),
    "x870 eagle wifi7": ("X870", "ATX", 4, "DDR5"),
    "x870 aorus elite wifi7": ("X870", "ATX", 4, "DDR5"),
    "x870e aorus pro": ("X870E", "ATX", 4, "DDR5"),
    "b850 aorus elite wifi7": ("B850", "ATX", 4, "DDR5"),
    "z890 aorus elite wifi7": ("Z890", "ATX", 4, "DDR5"),
    "z890 eagle": ("Z890", "ATX", 4, "DDR5"),
    "b560m ds3h": ("B560", "mATX", 4, "DDR4"),
    "b560 hd3": ("B560", "ATX", 4, "DDR4"),
    "h510m s2h": ("H510", "mATX", 2, "DDR4"),
    "h510m h": ("H510", "mATX", 2, "DDR4"),
    "b460m ds3h": ("B460", "mATX", 4, "DDR4"),
    "h410m s2h": ("H410", "mATX", 2, "DDR4"),
    "h410m h": ("H410", "mATX", 2, "DDR4"),
    "z490 gaming x": ("Z490", "ATX", 4, "DDR4"),
    "z490 ud": ("Z490", "ATX", 4, "DDR4"),
    "z390 gaming x": ("Z390", "ATX", 4, "DDR4"),
    "z390 aorus pro": ("Z390", "ATX", 4, "DDR4"),
    "z390 aorus elite": ("Z390", "ATX", 4, "DDR4"),
    "z390 ud": ("Z390", "ATX", 4, "DDR4"),
    "b360m ds3h": ("B360", "mATX", 4, "DDR4"),
    "b360 hd3": ("B360", "ATX", 4, "DDR4"),
    "h310m s2h": ("H310", "mATX", 2, "DDR4"),
    "h310m h": ("H310", "mATX", 2, "DDR4"),
    "z370 hd3": ("Z370", "ATX", 4, "DDR4"),
    "z370 aorus gaming 3": ("Z370", "ATX", 4, "DDR4"),
    "b250m ds3h": ("B250", "mATX", 4, "DDR4"),
    "h110m s2h": ("H110", "mATX", 2, "DDR4"),
    "b150m d3h": ("B150", "mATX", 4, "DDR4"),
    "h81m ds2": ("H81", "mATX", 2, "DDR3"),
    "b85m d3h": ("B85", "mATX", 4, "DDR3"),
    "z97x gaming 3": ("Z97", "ATX", 4, "DDR3"),
    "h97 d3h": ("H97", "ATX", 4, "DDR3"),
    "z77x ud3h": ("Z77", "ATX", 4, "DDR3"),
    "h61m ds2": ("H61", "mATX", 2, "DDR3"),
    "b75m d3h": ("B75", "mATX", 4, "DDR3"),
    "970a ds3p": ("970", "ATX", 4, "DDR3"),
    "970a ud3p": ("970", "ATX", 4, "DDR3"),
    # ASRock
    "b760m pro rs d4": ("B760", "mATX", 4, "DDR4"),
    "b450 pro4": ("B450", "ATX", 4, "DDR4"),
    "b450m steel legend": ("B450", "mATX", 4, "DDR4"),
    "b450 steel legend": ("B450", "ATX", 4, "DDR4"),
    "fatal1ty b450 gaming k4": ("B450", "ATX", 4, "DDR4"),
    "a320m hdv": ("A320", "mATX", 2, "DDR4"),
    "ab350m pro4": ("B350", "mATX", 4, "DDR4"),
    "ab350 pro4": ("B350", "ATX", 4, "DDR4"),
    "b550 pro4": ("B550", "ATX", 4, "DDR4"),
    "b550m steel legend": ("B550", "mATX", 4, "DDR4"),
    "b550 steel legend": ("B550", "ATX", 4, "DDR4"),
    "b550m itx ac": ("B550", "ITX", 2, "DDR4"),
    "x570 steel legend": ("X570", "ATX", 4, "DDR4"),
    "x570 taichi": ("X570", "ATX", 4, "DDR4"),
    "x470 taichi": ("X470", "ATX", 4, "DDR4"),
    "x370 taichi": ("X370", "ATX", 4, "DDR4"),
    "b650e pg riptide wifi": ("B650E", "ATX", 4, "DDR5"),
    "b650m hdv m 2": ("B650", "mATX", 2, "DDR5"),
    "x670e steel legend": ("X670E", "ATX", 4, "DDR5"),
    "x670e taichi": ("X670E", "ATX", 4, "DDR5"),
    "x670e pg lightning": ("X670E", "ATX", 4, "DDR5"),
    "x870 steel legend wifi": ("X870", "ATX", 4, "DDR5"),
    "x870 pro rs wifi": ("X870", "ATX", 4, "DDR5"),
    "b850 steel legend wifi": ("B850", "ATX", 4, "DDR5"),
    "b850m pro rs wifi": ("B850", "mATX", 4, "DDR5"),
    "z690 pro rs": ("Z690", "ATX", 4, "DDR4"),
    "z790 pro rs": ("Z790", "ATX", 4, "DDR5"),
    "h610m hvs": ("H610", "mATX", 2, "DDR4"),
    "b560m pro4": ("B560", "mATX", 4, "DDR4"),
    "b560m hdv": ("B560", "mATX", 2, "DDR4"),
    "b560 steel legend": ("B560", "ATX", 4, "DDR4"),
    "h510m hdv": ("H510", "mATX", 2, "DDR4"),
    "h510m hvs": ("H510", "mATX", 2, "DDR4"),
    "b460m pro4": ("B460", "mATX", 4, "DDR4"),
    "b460m hdv": ("B460", "mATX", 2, "DDR4"),
    "h410m hdv": ("H410", "mATX", 2, "DDR4"),
    "z490 phantom gaming 4": ("Z490", "ATX", 4, "DDR4"),
    "z590 pro4": ("Z590", "ATX", 4, "DDR4"),
    "z390 pro4": ("Z390", "ATX", 4, "DDR4"),
    "z390 phantom gaming 4": ("Z390", "ATX", 4, "DDR4"),
    "b365m pro4": ("B365", "mATX", 4, "DDR4"),
    "b360m pro4": ("B360", "mATX", 4, "DDR4"),
    "h310cm dvs": ("H310", "mATX", 2, "DDR4"),
    "h310cm hdv": ("H310", "mATX", 2, "DDR4"),
    "b250m pro4": ("B250", "mATX", 4, "DDR4"),
    "z370 pro4": ("Z370", "ATX", 4, "DDR4"),
    "z370 extreme4": ("Z370", "ATX", 4, "DDR4"),
    "z170 extreme4": ("Z170", "ATX", 4, "DDR4"),
    "z97 extreme4": ("Z97", "ATX", 4, "DDR3"),
    "h97m pro4": ("H97", "mATX", 4, "DDR3"),
    "z87 extreme4": ("Z87", "ATX", 4, "DDR3"),
    "b85m pro4": ("B85", "mATX", 4, "DDR3"),
    "h81m dgs": ("H81", "mATX", 2, "DDR3"),
    "z77 extreme4": ("Z77", "ATX", 4, "DDR3"),
    "b75 pro3 m": ("B75", "mATX", 4, "DDR3"),
    "h61m dgs": ("H61", "mATX", 2, "DDR3"),
}

# the largest single stick a consumer board takes per generation (for the
# "up to N GB" line; boards may list less, BIOS updates may add more)
MAX_STICK_GB = {"DDR3": 8, "DDR4": 32, "DDR5": 48}


def fold_board(text: str) -> str:
    import re as _re
    s = _re.sub(r"\([^)]*\)", " ", (text or "").lower())     # "(MS-7D48)"
    s = _re.sub(r"[^a-z0-9]+", " ", s)
    return " " + _re.sub(r"\s+", " ", s).strip() + " "


def board_record(text: str):
    """The library's board inside a Windows board name, longest match first:
    'PRO B760M-E DDR4 (MS-7D48)' -> pro b760m e ddr4. None when unknown."""
    hay = fold_board(text)
    best = None
    for key in BOARDS:
        if f" {key} " in hay and (best is None or len(key) > len(best)):
            best = key
    if best is None:
        return None
    chipset, ff, slots, ddr = BOARDS[best]
    # the same board was often sold for two kinds of memory: "... D4" or
    # "... DDR3" in the name Windows gives decides (2026-12-13)
    import re as _re
    said = _re.search(r" d(?:dr)?([345]) ", hay)
    if said:
        ddr = "DDR" + said.group(1)
        if ddr not in SOCKETS[CHIPSETS[chipset]["socket"]]["ram"]:
            return None                     # a DDR3 twin of a DDR4 board: no guess
    return {"key": best, "kind": "board", "chipset": chipset, "form": ff, "slots": slots,
            "ddr": ddr, "max_gb": slots * MAX_STICK_GB.get(ddr, 32)}


# ── RAM part numbers (2026-11-28) ────────────────────────────────────────────
# Windows reports each stick's part number (Win32_PhysicalMemory.PartNumber)
# and the speed it runs at (ConfiguredClockSpeed). The part number says what
# the kit was BUILT for: "F4-3200C16-8GTZRX" is G.Skill Trident Z RGB,
# DDR4-3200 CL16, 8 GB. Running at 2133 means XMP is off, a fact, not a guess
# from typical numbers. decode_ram_part() reads the public naming schemes of
# the big brands; RAM_KITS lists known kits (and checks the decoder).
_GSKILL_SERIES = {"gtzr": "Trident Z RGB", "gtzrx": "Trident Z RGB", "gtz": "Trident Z",
                  "gtzn": "Trident Z Neo", "gtzc": "Trident Z", "gvk": "Ripjaws V",
                  "gvkb": "Ripjaws V", "gvr": "Ripjaws V", "gvs": "Ripjaws V",
                  "gis": "Aegis", "gnt": "Value", "grs": "Ripjaws S", "gtrs": "Trident Z Royal",
                  "tz5rk": "Trident Z5 RGB", "tz5rs": "Trident Z5 RGB", "tz5k": "Trident Z5",
                  "tz5nr": "Trident Z5 Neo RGB", "fx5": "Flare X5", "rs5k": "Ripjaws S5",
                  "rs5w": "Ripjaws S5"}
_CORSAIR_SERIES = {"k": "Vengeance LPX", "w": "Vengeance RGB Pro", "h": "Vengeance RGB",
                   "t": "Dominator Platinum RGB", "d": "Dominator Platinum",
                   "u": "Vengeance RGB Pro SL", "r": "Vengeance RGB RS"}
_KINGSTON_SERIES = {"bb": "FURY Beast", "bba": "FURY Beast RGB", "bbe": "FURY Beast",
                    "bbea": "FURY Beast RGB", "r": "FURY Renegade", "ra": "FURY Renegade RGB",
                    "rs": "FURY Renegade", "rsa": "FURY Renegade RGB"}
# JEDEC speed codes of OEM sticks (Samsung, SK hynix, Micron)
_SAMSUNG_SPEED = {"cpb": 2133, "crc": 2400, "ctd": 2666, "cvf": 2933, "cwe": 3200,
                  "cqk": 4800, "cwm": 5600}
_HYNIX_SPEED = {"th": 2133, "tf": 2133, "ue": 2400, "vk": 2666, "wm": 2933, "xn": 3200,
                "eb": 4800, "fb": 5600}
_MICRON_SPEED = {"2g1": 2133, "2g3": 2400, "2g6": 2666, "2g9": 2933, "3g2": 3200,
                 "4g8": 4800, "5g6": 5600}


def decode_ram_part(part: str):
    """{"brand", "series", "ddr", "speed", "cl", "gb", "sticks"} from a
    module or kit part number, or None. gb = one stick; sticks = kit size."""
    import re as _re
    pn = (part or "").strip().upper()
    if not pn:
        return None
    # G.Skill DDR4/DDR3: F4-3200C16D-16GVKB (kit total), F4-3200C16-8GTZRX (one stick)
    m = _re.match(r"^F([34])-(\d{4})C(\d{2})([SDQO])?-(\d+)G([A-Z0-9]+)$", pn)
    if m:
        sticks = {"S": 1, "D": 2, "Q": 4, "O": 8}.get(m.group(4) or "S", 1)
        total = int(m.group(5))
        # the "G" of "8GTZRX" is the size's; the series code starts with it
        return {"brand": "G.Skill", "series": _GSKILL_SERIES.get("g" + m.group(6).lower(), ""),
                "ddr": f"DDR{m.group(1)}", "speed": int(m.group(2)), "cl": int(m.group(3)),
                "gb": total // sticks if m.group(4) else total, "sticks": sticks}
    # G.Skill DDR5: F5-6000J3038F16GX2-TZ5RK
    m = _re.match(r"^F5-(\d{4})[A-Z](\d{2})\d{2}[A-Z](\d+)GX(\d)-([A-Z0-9]+)$", pn)
    if m:
        return {"brand": "G.Skill", "series": _GSKILL_SERIES.get(m.group(5).lower(), ""),
                "ddr": "DDR5", "speed": int(m.group(1)), "cl": int(m.group(2)),
                "gb": int(m.group(3)), "sticks": int(m.group(4))}
    # Corsair: CMK16GX4M2B3200C16, CMK32GX5M2B6000C36 (total GB, sticks after M)
    m = _re.match(r"^CM(SX|SO|[A-Z])(\d+)GX([345])M(\d)[A-Z](\d{4})C(\d{2})", pn)
    if m:
        sticks = int(m.group(4))
        return {"brand": "Corsair", "series": _CORSAIR_SERIES.get(m.group(1).lower(), ""),
                "ddr": f"DDR{m.group(3)}", "speed": int(m.group(5)), "cl": int(m.group(6)),
                "gb": int(m.group(2)) // sticks, "sticks": sticks}
    # Kingston FURY: KF432C16BBK2/16, KF560C36BBEK2-32 (speed/100, kit total)
    m = _re.match(r"^KF([45])(\d{2})C(\d{2})([A-Z]*?)(?:K(\d))?[/-](\d+)$", pn)
    if m:
        sticks = int(m.group(5) or 1)
        return {"brand": "Kingston", "series": _KINGSTON_SERIES.get(m.group(4).lower(), "FURY"),
                "ddr": f"DDR{m.group(1)}", "speed": int(m.group(2)) * 100, "cl": int(m.group(3)),
                "gb": int(m.group(6)) // sticks, "sticks": sticks}
    # Kingston HyperX (older): HX432C16FB3K2/16
    m = _re.match(r"^HX([34])(\d{2})C(\d{2})([A-Z0-9]+?)(?:K(\d))?/(\d+)$", pn)
    if m:
        sticks = int(m.group(5) or 1)
        return {"brand": "Kingston", "series": "HyperX FURY", "ddr": f"DDR{m.group(1)}",
                "speed": int(m.group(2)) * 100, "cl": int(m.group(3)),
                "gb": int(m.group(6)) // sticks, "sticks": sticks}
    # Crucial Ballistix: BL2K8G32C16U4B (sticks K, GB each, speed/100, CL)
    m = _re.match(r"^BL(?:(\d)K)?(\d+)G(\d{2})C(\d{2})U4", pn)
    if m:
        return {"brand": "Crucial", "series": "Ballistix", "ddr": "DDR4",
                "speed": int(m.group(3)) * 100, "cl": int(m.group(4)),
                "gb": int(m.group(2)), "sticks": int(m.group(1) or 1)}
    # Crucial DDR5: CT16G48C40U5, CT2K16G56C46U5
    m = _re.match(r"^CT(?:(\d)K)?(\d+)G(\d{2})C(\d{2})[US]5", pn)
    if m:
        return {"brand": "Crucial", "series": "", "ddr": "DDR5", "speed": int(m.group(3)) * 100,
                "cl": int(m.group(4)), "gb": int(m.group(2)), "sticks": int(m.group(1) or 1)}
    # Crucial DDR4 JEDEC: CT8G4DFS832A (8 GB, DDR4, 3200), CT16G4DFRA32A
    m = _re.match(r"^CT(?:(\d)K)?(\d+)G4[DS]\w*?(32|29|26|24|21)\w?$", pn)
    if m:
        return {"brand": "Crucial", "series": "", "ddr": "DDR4",
                "speed": {"32": 3200, "29": 2933, "26": 2666, "24": 2400, "21": 2133}[m.group(3)],
                "cl": 0, "gb": int(m.group(2)), "sticks": int(m.group(1) or 1)}
    # ADATA XPG DDR4: AX4U320038G16A-SB10 (speed, one digit, GB, CL)
    m = _re.match(r"^AX4U(\d{4})\d(\d{1,2})G(\d{2})", pn)
    if m:
        return {"brand": "ADATA", "series": "XPG", "ddr": "DDR4", "speed": int(m.group(1)),
                "cl": int(m.group(3)), "gb": int(m.group(2)), "sticks": 1}
    # Samsung OEM: M378 desktop / M471 laptop (A = DDR4), M323 / M425 (R = DDR5)
    m = _re.match(r"^M(?:378|471|323|425)([AR])(\w+)-(\w{3})\w{0,2}$", pn)
    if m and m.group(3).lower() in _SAMSUNG_SPEED:
        gb = {"5244": 4, "1K43": 8, "1G43": 8, "2K43": 16, "2G43": 16, "4G43": 32,
              "1GB4": 8, "2GA3": 16, "4GA3": 32}.get(m.group(2)[:4], 0)
        return {"brand": "Samsung", "series": "", "ddr": "DDR4" if m.group(1) == "A" else "DDR5",
                "speed": _SAMSUNG_SPEED[m.group(3).lower()], "cl": 0, "gb": gb, "sticks": 1}
    # SK hynix OEM: HMA81GU6CJR8N-VK, HMCG78AGBUA081N-EB
    m = _re.match(r"^HM[AC]\w+-(\w{2})$", pn)
    if m and m.group(1).lower() in _HYNIX_SPEED:
        return {"brand": "SK hynix", "series": "", "ddr": "DDR4" if pn.startswith("HMA") else "DDR5",
                "speed": _HYNIX_SPEED[m.group(1).lower()], "cl": 0, "gb": _hynix_gb(pn), "sticks": 1}
    # Micron OEM: MTA8ATF1G64AZ-2G6, MTC8C1084S1UC48BA1 (DDR5 left out)
    # Windows often drops the "MTA": 8ATF1G64AZ-3G2J1 (1G x 64 bit = 8 GB)
    m = _re.match(r"^(?:MTA)?\d{1,2}ATF(?:(\d)G|51264)\w*-(\dG\d)\w*$", pn)
    if m and m.group(2).lower() in _MICRON_SPEED:
        return {"brand": "Micron", "series": "", "ddr": "DDR4",
                "speed": _MICRON_SPEED[m.group(2).lower()], "cl": 0,
                "gb": int(m.group(1)) * 8 if m.group(1) else 4, "sticks": 1}
    return _decode_more_brands(pn)


def _hynix_gb(pn: str) -> int:
    """HMA81GU6... / HMAA2GS6...: "1G" x 64 bit = 8 GB, "851" / "451" = 4 GB."""
    import re as _re
    m = _re.match(r"^HMA[0-9A](\d)G", pn)
    if m:
        return int(m.group(1)) * 8
    return 4 if _re.match(r"^HMA[48]51", pn) else 0


_JEDEC2 = {"13": ("DDR3", 1333), "16": ("DDR3", 1600), "21": ("DDR4", 2133), "24": ("DDR4", 2400),
           "26": ("DDR4", 2666), "29": ("DDR4", 2933), "32": ("DDR4", 3200), "48": ("DDR5", 4800),
           "52": ("DDR5", 5200), "56": ("DDR5", 5600), "64": ("DDR5", 6400)}


def _decode_more_brands(pn: str):
    """Kingston ValueRAM and the names HyperX / FURY sticks report to Windows,
    GOODRAM, Patriot, TeamGroup, Lexar and ADATA (2026-12-13). Only what the
    number says: a missing size or latency stays 0."""
    import re as _re

    def out(brand, series, ddr, speed, cl=0, gb=0, sticks=1):
        return {"brand": brand, "series": series, "ddr": ddr, "speed": speed,
                "cl": cl, "gb": gb, "sticks": sticks}

    # KVR32S22S8/8, KVR26N19S8/8, KVR16LN11/8, KVR48U40BS8-16
    m = _re.match(r"^KVR(\d{2})L?[NSU](\d{2})\w*?(?:K(\d))?[/-](\d+)$", pn)
    if m and m.group(1) in _JEDEC2:
        ddr, speed = _JEDEC2[m.group(1)]
        n = int(m.group(3) or 1)
        return out("Kingston", "ValueRAM", ddr, speed, int(m.group(2)), int(m.group(4)) // n, n)
    # what the stick itself tells Windows: KHX3200C16D4/8GX, KF3200C16D4/8GX
    m = _re.match(r"^(KHX|KF)(\d{4})C(\d{1,2})D([345])/(\d+)GX?$", pn)
    if m:
        return out("Kingston", "HyperX" if m.group(1) == "KHX" else "FURY", "DDR" + m.group(4),
                   int(m.group(2)), int(m.group(3)), int(m.group(5)))
    # GOODRAM: GR3200D464L22S/8G, GR2666S464L19S/8G, IR-X3200D464L16SA/16GDC
    m = _re.match(r"^(GR|IR-?X?|IRP-?X?)(\d{4})[DS]([345])V?64L(\d{1,2})[A-Z]*/(\d+)G(DC)?$", pn)
    if m:
        n = 2 if m.group(6) else 1
        series = "" if m.group(1) == "GR" else ("IRDM PRO" if m.group(1).startswith("IRP") else "IRDM")
        return out("GOODRAM", series, "DDR" + m.group(3), int(m.group(2)), int(m.group(4)),
                   int(m.group(5)) // n, n)
    # Patriot Signature: PSD48G320081. Viper: PVS416G320C6K (3200, CL16, 2 x 8 GB)
    m = _re.match(r"^PSD([345])(\d{1,2})G(\d{4})", pn)
    if m:
        return out("Patriot", "Signature", "DDR" + m.group(1), int(m.group(3)), 0, int(m.group(2)))
    m = _re.match(r"^PV[A-Z]{0,3}([45])(\d{1,2})G(\d{3})C(\d{1,2})(K)?", pn)
    if m:
        cl, n = int(m.group(4)), 2 if m.group(5) else 1
        return out("Patriot", "Viper", "DDR" + m.group(1), int(m.group(3)) * 10,
                   cl + 10 if cl < 10 else cl, int(m.group(2)) // n, n)
    # TeamGroup sticks report only this: TEAMGROUP-UD4-3200
    m = _re.match(r"^TEAMGROUP-[US]D([345])-(\d{4})$", pn)
    if m:
        return out("TeamGroup", "", "DDR" + m.group(1), int(m.group(2)))
    m = _re.match(r"^LD4A[US](\d{3})G-\w(\d{4})", pn)
    if m:
        return out("Lexar", "", "DDR4", int(m.group(2)), 0, int(m.group(1)))
    # ADATA: AD4U32008G22-SGN, AD4U3200316G22, AX4U36008G18I, AX5U6000C3016G
    m = _re.match(r"^A([DX])([45])[US](\d{4})\d?(4|8|16|32)G(\d{2})", pn)
    if m:
        return out("ADATA", "XPG" if m.group(1) == "X" else "", "DDR" + m.group(2),
                   int(m.group(3)), int(m.group(5)), int(m.group(4)))
    m = _re.match(r"^AX5U(\d{4})C(\d{2})(\d{1,2})G", pn)
    if m:
        return out("ADATA", "XPG", "DDR5", int(m.group(1)), int(m.group(2)), int(m.group(3)))
    return None


# Known kits: part number -> (brand, ddr, speed, cl, gb per stick, sticks).
# Kept as data the decoder must agree with (tests/test_hardware_library.py).
RAM_KITS = {
    "F4-3200C16-8GTZRX": ("G.Skill", "DDR4", 3200, 16, 8, 1),
    "F4-3200C16D-16GTZR": ("G.Skill", "DDR4", 3200, 16, 8, 2),
    "F4-3200C16D-16GVKB": ("G.Skill", "DDR4", 3200, 16, 8, 2),
    "F4-3200C16D-32GVK": ("G.Skill", "DDR4", 3200, 16, 16, 2),
    "F4-3600C16D-16GTZNC": ("G.Skill", "DDR4", 3600, 16, 8, 2),
    "F4-3600C16D-32GTZN": ("G.Skill", "DDR4", 3600, 16, 16, 2),
    "F4-3600C18D-16GVK": ("G.Skill", "DDR4", 3600, 18, 8, 2),
    "F4-3000C16D-16GISB": ("G.Skill", "DDR4", 3000, 16, 8, 2),
    "F4-2400C15D-8GNT": ("G.Skill", "DDR4", 2400, 15, 4, 2),
    "F4-3200C16-16GVK": ("G.Skill", "DDR4", 3200, 16, 16, 1),
    "F4-4000C18D-32GTZR": ("G.Skill", "DDR4", 4000, 18, 16, 2),
    "F4-3600C14D-16GTZNA": ("G.Skill", "DDR4", 3600, 14, 8, 2),
    "F5-6000J3038F16GX2-TZ5RK": ("G.Skill", "DDR5", 6000, 30, 16, 2),
    "F5-6000J3040G32GX2-TZ5RK": ("G.Skill", "DDR5", 6000, 30, 32, 2),
    "F5-6000J3636F16GX2-FX5": ("G.Skill", "DDR5", 6000, 36, 16, 2),
    "F5-5600J3636C16GX2-RS5K": ("G.Skill", "DDR5", 5600, 36, 16, 2),
    "F5-6400J3239G16GX2-TZ5RK": ("G.Skill", "DDR5", 6400, 32, 16, 2),
    "CMK16GX4M2B3200C16": ("Corsair", "DDR4", 3200, 16, 8, 2),
    "CMK32GX4M2E3200C16": ("Corsair", "DDR4", 3200, 16, 16, 2),
    "CMK16GX4M2D3600C18": ("Corsair", "DDR4", 3600, 18, 8, 2),
    "CMK32GX4M2D3600C18": ("Corsair", "DDR4", 3600, 18, 16, 2),
    "CMK8GX4M1E3200C16": ("Corsair", "DDR4", 3200, 16, 8, 1),
    "CMW16GX4M2C3200C16": ("Corsair", "DDR4", 3200, 16, 8, 2),
    "CMW32GX4M2E3200C16": ("Corsair", "DDR4", 3200, 16, 16, 2),
    "CMW16GX4M2D3600C18": ("Corsair", "DDR4", 3600, 18, 8, 2),
    "CMT32GX4M2E3200C16": ("Corsair", "DDR4", 3200, 16, 16, 2),
    "CMK32GX5M2B5600C36": ("Corsair", "DDR5", 5600, 36, 16, 2),
    "CMK32GX5M2B6000C36": ("Corsair", "DDR5", 6000, 36, 16, 2),
    "CMK32GX5M2B6000C30": ("Corsair", "DDR5", 6000, 30, 16, 2),
    "CMH32GX5M2B6000C30": ("Corsair", "DDR5", 6000, 30, 16, 2),
    "CMK64GX5M2B5600C40": ("Corsair", "DDR5", 5600, 40, 32, 2),
    "CMT32GX5M2B6000C30": ("Corsair", "DDR5", 6000, 30, 16, 2),
    "KF432C16BBK2/16": ("Kingston", "DDR4", 3200, 16, 8, 2),
    "KF432C16BB/8": ("Kingston", "DDR4", 3200, 16, 8, 1),
    "KF432C16BBK2/32": ("Kingston", "DDR4", 3200, 16, 16, 2),
    "KF436C17BBK2/16": ("Kingston", "DDR4", 3600, 17, 8, 2),
    "KF436C18BBAK2/32": ("Kingston", "DDR4", 3600, 18, 16, 2),
    "KF426C16BBK2/16": ("Kingston", "DDR4", 2600, 16, 8, 2),
    "KF432C16RBK2/16": ("Kingston", "DDR4", 3200, 16, 8, 2),
    "KF552C40BBK2-32": ("Kingston", "DDR5", 5200, 40, 16, 2),
    "KF556C40BBK2-32": ("Kingston", "DDR5", 5600, 40, 16, 2),
    "KF560C36BBEK2-32": ("Kingston", "DDR5", 6000, 36, 16, 2),
    "KF560C30BBEK2-32": ("Kingston", "DDR5", 6000, 30, 16, 2),
    "KF560C36BBEAK2-32": ("Kingston", "DDR5", 6000, 36, 16, 2),
    "HX432C16FB3K2/16": ("Kingston", "DDR4", 3200, 16, 8, 2),
    "HX426C16FB3/8": ("Kingston", "DDR4", 2600, 16, 8, 1),
    "HX318C10FBK2/16": ("Kingston", "DDR3", 1800, 10, 8, 2),
    "BL2K8G32C16U4B": ("Crucial", "DDR4", 3200, 16, 8, 2),
    "BL2K16G32C16U4B": ("Crucial", "DDR4", 3200, 16, 16, 2),
    "BL2K8G36C16U4B": ("Crucial", "DDR4", 3600, 16, 8, 2),
    "BL8G32C16U4B": ("Crucial", "DDR4", 3200, 16, 8, 1),
    "CT16G48C40U5": ("Crucial", "DDR5", 4800, 40, 16, 1),
    "CT2K16G48C40U5": ("Crucial", "DDR5", 4800, 40, 16, 2),
    "CT2K16G56C46U5": ("Crucial", "DDR5", 5600, 46, 16, 2),
    "CT8G4DFS832A": ("Crucial", "DDR4", 3200, 0, 8, 1),
    "CT16G4DFRA32A": ("Crucial", "DDR4", 3200, 0, 16, 1),
    "CT8G4DFS8266": ("Crucial", "DDR4", 2666, 0, 8, 1),
    "AX4U320038G16A-SB10": ("ADATA", "DDR4", 3200, 16, 8, 1),
    "AX4U3200316G16A-ST50": ("ADATA", "DDR4", 3200, 16, 16, 1),
    "M378A1K43CB2-CTD": ("Samsung", "DDR4", 2666, 0, 8, 1),
    "M378A2K43CB1-CTD": ("Samsung", "DDR4", 2666, 0, 16, 1),
    "M378A1K43DB2-CWE": ("Samsung", "DDR4", 3200, 0, 8, 1),
    "M471A1K43DB1-CWE": ("Samsung", "DDR4", 3200, 0, 8, 1),
    # ── Additions (2026-12-13): sticks from shop PCs, laptops and more brands ──
    "KVR16N11/8": ("Kingston", "DDR3", 1600, 11, 8, 1),
    "KVR24N17S8/8": ("Kingston", "DDR4", 2400, 17, 8, 1),
    "KVR26N19S8/8": ("Kingston", "DDR4", 2666, 19, 8, 1),
    "KVR32N22S8/8": ("Kingston", "DDR4", 3200, 22, 8, 1),
    "KVR32N22D8/16": ("Kingston", "DDR4", 3200, 22, 16, 1),
    "KVR26S19S8/8": ("Kingston", "DDR4", 2666, 19, 8, 1),
    "KVR32S22S8/8": ("Kingston", "DDR4", 3200, 22, 8, 1),
    "KVR32S22D8/16": ("Kingston", "DDR4", 3200, 22, 16, 1),
    "KVR48U40BS8-16": ("Kingston", "DDR5", 4800, 40, 16, 1),
    "KVR48S40BS8-16": ("Kingston", "DDR5", 4800, 40, 16, 1),
    "KHX3200C16D4/8GX": ("Kingston", "DDR4", 3200, 16, 8, 1),
    "KF3200C16D4/8GX": ("Kingston", "DDR4", 3200, 16, 8, 1),
    "GR2666D464L19S/8G": ("GOODRAM", "DDR4", 2666, 19, 8, 1),
    "GR3200D464L22S/8G": ("GOODRAM", "DDR4", 3200, 22, 8, 1),
    "GR3200S464L22S/8G": ("GOODRAM", "DDR4", 3200, 22, 8, 1),
    "GR1600D364L11/8G": ("GOODRAM", "DDR3", 1600, 11, 8, 1),
    "IR-X3200D464L16SA/8G": ("GOODRAM", "DDR4", 3200, 16, 8, 1),
    "IR-X3200D464L16SA/16GDC": ("GOODRAM", "DDR4", 3200, 16, 8, 2),
    "IRP-3600D4V64L18S/16GDC": ("GOODRAM", "DDR4", 3600, 18, 8, 2),
    "PSD48G320081": ("Patriot", "DDR4", 3200, 0, 8, 1),
    "PSD48G266681": ("Patriot", "DDR4", 2666, 0, 8, 1),
    "PVS416G320C6K": ("Patriot", "DDR4", 3200, 16, 8, 2),
    "PVS432G320C6K": ("Patriot", "DDR4", 3200, 16, 16, 2),
    "PVS416G360C8K": ("Patriot", "DDR4", 3600, 18, 8, 2),
    "PVV532G600C30K": ("Patriot", "DDR5", 6000, 30, 16, 2),
    "CT8G4SFRA32A": ("Crucial", "DDR4", 3200, 0, 8, 1),
    "CT16G4SFRA32A": ("Crucial", "DDR4", 3200, 0, 16, 1),
    "CT2K8G4DFRA32A": ("Crucial", "DDR4", 3200, 0, 8, 2),
    "CT16G48C40S5": ("Crucial", "DDR5", 4800, 40, 16, 1),
    "CT16G56C46S5": ("Crucial", "DDR5", 5600, 46, 16, 1),
    "CMSX16GX4M2A3200C22": ("Corsair", "DDR4", 3200, 22, 8, 2),
    "CMSX32GX4M2A3200C22": ("Corsair", "DDR4", 3200, 22, 16, 2),
    "AD4U32008G22-SGN": ("ADATA", "DDR4", 3200, 22, 8, 1),
    "AX4U36008G18I-DTZ": ("ADATA", "DDR4", 3600, 18, 8, 1),
    "AX5U6000C3016G-DTLABBK": ("ADATA", "DDR5", 6000, 30, 16, 1),
    "M471A5244CB0-CWE": ("Samsung", "DDR4", 3200, 0, 4, 1),
    "M471A2K43DB1-CWE": ("Samsung", "DDR4", 3200, 0, 16, 1),
    "M425R1GB4BB0-CQKOL": ("Samsung", "DDR5", 4800, 0, 8, 1),
    "M425R2GA3BB0-CQKOL": ("Samsung", "DDR5", 4800, 0, 16, 1),
    "HMA81GU6CJR8N-VK": ("SK hynix", "DDR4", 2666, 0, 8, 1),
    "HMA81GS6CJR8N-XN": ("SK hynix", "DDR4", 3200, 0, 8, 1),
    "HMAA1GS6CJR6N-XN": ("SK hynix", "DDR4", 3200, 0, 8, 1),
    "HMA82GS6DJR8N-XN": ("SK hynix", "DDR4", 3200, 0, 16, 1),
    "HMA851S6CJR6N-VK": ("SK hynix", "DDR4", 2666, 0, 4, 1),
    "8ATF1G64AZ-3G2J1": ("Micron", "DDR4", 3200, 0, 8, 1),
    "8ATF1G64HZ-2G6E1": ("Micron", "DDR4", 2666, 0, 8, 1),
    "4ATF51264HZ-2G6E1": ("Micron", "DDR4", 2666, 0, 4, 1),
    "16ATF2G64HZ-3G2J1": ("Micron", "DDR4", 3200, 0, 16, 1),
}


def db_counts():
    return {"cpus": len(CPUS), "gpus": len(GPUS), "chipsets": len(CHIPSETS),
            "sockets": len(SOCKETS), "boards": len(BOARDS), "ram_kits": len(RAM_KITS),
            "total": len(CPUS) + len(GPUS) + len(CHIPSETS) + len(SOCKETS)
            + len(BOARDS) + len(RAM_KITS)}
