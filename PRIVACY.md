# Privacy Policy

**The full, current policy is at [pcworkman.dev/privacy_en](https://pcworkman.dev/privacy_en)** (Polish: [pcworkman.dev/privacy](https://pcworkman.dev/privacy)).
That page is the only authoritative version. This file is a short summary so the repository and the website never say two different things.

**Last updated:** 23 December 2026 · **Applies to:** PC Workman v2.0.0 and later (older versions sent more, see the policy page)

## In short

- **Your data stays on your PC.** Monitoring data, history, learned baselines, settings and every hck_GPT conversation stay local. No account, no cloud sync, no external AI API.
- **One kind of data can leave your PC: an anonymous hardware snapshot.** It holds an install ID (a one-way hash of a random number made on your PC; it stays the same for this install, so reports from the same PC can be counted once, but it is not your name, account or a hardware serial number), the app version, Windows version, region from your Windows language setting (never from your IP) and component models (CPU, GPU, RAM, motherboard, drives, screens). It is sent at most once a day, shortly after the app starts. No usage, no session length.
- **Never collected:** your name, user or computer name, email, IP address, file names or contents, the programs you run, keystrokes, screen contents or browsing.
- **It is on by default and one switch turns it off.** Settings shows the exact snapshot next to the switch. With Network Access off, PC Workman makes zero outbound connections, which you can confirm with a firewall or Wireshark.
- **Where it goes:** a private Cloudflare Worker and storage that only the developer can access. No IP address or request headers are stored, and each report is deleted automatically after 365 days. Results are used only as totals.
- **Deletion:** send your `install_id` (shown in Settings) and every report tied to it will be deleted.
- **What PC Workman changes on your PC** (startup entries, services, power plans, cleanup) happens only after you choose it, and is never reported anywhere. Details are on the policy page.
- **The activity log** (from v2.1.0) stays on your PC. It records what each feature did on its own (an app paused and woken, a service stopped, a cleanup), with program names only: no folders, no user or computer name. Nothing from it goes to telemetry or anywhere else. It keeps 90 days and at most 4 MB, and "Delete my data" removes it. An export to a text file happens only when you click it.

## Check it yourself

The code that builds and sends the snapshot is in [`core/telemetry.py`](core/telemetry.py) and [`core/network.py`](core/network.py), and the receiving Worker is in [`cloudflare/telemetry-worker.js`](cloudflare/telemetry-worker.js).
Your GDPR rights, the legal basis and the complete field table are on [pcworkman.dev/privacy_en](https://pcworkman.dev/privacy_en).

## Contact

- GitHub: [@HuckleR2003](https://github.com/HuckleR2003), or private vulnerability reporting under the Security tab
- Email: `firmuga.marcin.s@gmail.com`

*PC Workman is open source under GPL-3.0 (from v1.9.3).*
