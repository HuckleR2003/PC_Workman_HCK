# hck_gpt/process_library.py
"""
Process Library - Loads and queries process information
"""

import json
import os


class ProcessLibrary:
    """Loads process definitions from JSON and provides lookups"""
    
    def __init__(self):
        self.processes = {}
        self._load_library()
    
    def _load_library(self):
        """Load process_library.json"""
        try:
            # Path relative to project root
            lib_path = os.path.join(
                os.path.dirname(__file__), 
                '..', 
                'data', 
                'process_library.json'
            )
            
            if os.path.exists(lib_path):
                with open(lib_path, 'r', encoding='utf-8') as f:
                    self.processes = json.load(f)
                # one entry for many makers (an "Archive Program"): no maker to name
                for v in self.processes.values():
                    if v.get("vendor") in ("Various", "Unknown"):
                        v["vendor"] = ""
                print(f"[ProcessLibrary] Loaded {len(self.processes)} process definitions")
            else:
                print(f"[ProcessLibrary] Warning: {lib_path} not found")
        
        except Exception as e:
            print(f"[ProcessLibrary] Load error: {e}")
            self.processes = {}
    
    def get_process_info(self, process_name):
        """
        Get process information by name (case-insensitive)
        
        Args:
            process_name: e.g. "chrome.exe", "python.exe"
        
        Returns:
            dict or None: Process info if found
        """
        # Normalize name
        # Exact file name first, then the forms the program shows elsewhere
        # (2026-11-28): "PC Workman HCK.exe" was found, "PC Workman HCK" (the
        # Dashboard's program name) and "chrome" were not, so hck_GPT called
        # PC Workman unknown. Then the folder-less name, the name with ".exe",
        # and last the library's own display name ("Google Chrome").
        key = (process_name or "").lower().strip().strip('"')
        if not key:
            return None
        hit = self.processes.get(key)
        if hit is not None:
            return hit
        base = key.replace("/", "\\").rsplit("\\", 1)[-1]
        for cand in (base, base + ".exe" if not base.endswith(".exe") else None):
            if cand and cand in self.processes:
                return self.processes[cand]
        if not hasattr(self, "_by_name"):
            self._by_name = {}
            for k, v in self.processes.items():
                nm = str(v.get("name", "")).lower().strip()
                if nm and nm not in self._by_name:
                    self._by_name[nm] = v
        return self._by_name.get(base[:-4] if base.endswith(".exe") else base)
    
    def format_tooltip_text(self, process_name):
        """
        Format tooltip text for display
        
        Returns:
            str: Formatted tooltip or None if process not found
        """
        info = self.get_process_info(process_name)
        
        if not info:
            return None
        
        # tooltip text
        lines = []
        lines.append(f" {info['name']}")
        if info["vendor"]:
            lines.append(f" {info['vendor']}")
        lines.append("")
        lines.append(f" {info['description']}")
        lines.append("")
        lines.append(f" Power: {info['power_usage'].replace('_', ' ').title()}")
        lines.append(f" Safety: {info['safety'].title()}")
        # programs added in 2.0.0 carry no invented "typical" load
        for label, key in (("CPU", "typical_cpu"), ("RAM", "typical_ram")):
            if info.get(key):
                lines.append(f" {label}: {info[key]}")
        
        return "\n".join(lines)


# Singleton instance
process_library = ProcessLibrary()