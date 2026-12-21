# Security Policy

## Overview

PC_Workman is system monitoring software that reads hardware sensors and, when you ask it to, changes startup entries, services and power plans. Some of those actions need administrative privileges. This level of access demands rigorous, verifiable security practices.
This document describes what is in place today, how to report vulnerabilities, and how anyone can verify a release without trusting the author's word. Every claim below links to something you can check.

A public summary of the same evidence is at <https://pcworkman.dev/trust/>.

---

## Privacy & Data Collection

PC_Workman is **local-first**: all system-monitoring data, learned baselines, the offline hck_GPT assistant, and your history stay on your device (local SQLite), with no account and no cloud sync.

The only data that can leave your machine is an **anonymous hardware & usage snapshot** used to test PC_Workman against real-world hardware and fix incompatibilities. It contains a random install ID, your component **models** (CPU / GPU / RAM / motherboard / disks), Windows version, region (from your language setting, never your IP), app version and session length, and **never** your name, IP address, files, or the processes you run. It is on by default since v1.8.0 and controllable in **Settings**; with Network Access off, the app makes **zero** outbound connections (verifiable with a firewall or Wireshark).

Full details, including the exact payload and how to turn it off, are in the **[Privacy Policy](PRIVACY.md)** (also published at <https://pcworkman.dev/privacy_en.html>).

---

## Security Measures

### On GitHub

- **CodeQL code scanning** - GitHub's security analysis runs every week and on every pull request to `main` ([workflow](.github/workflows/codeql.yml)).
- **Automated tests** - more than 1,000 test functions in [`tests/`](tests/), run by the [tests workflow](.github/workflows/tests.yml).
- **Private Vulnerability Reporting** - a secure channel for security researchers ([Security tab](https://github.com/HuckleR2003/PC_Workman_HCK/security)).
- **Security Advisories** - public disclosure when issues are found and fixed.

### Every release, from v1.9.8 on

- **Sigstore signature** - the release ZIP is signed with [Sigstore](https://www.sigstore.dev/) and the bundle (`PC_Workman_HCK_<version>.zip.sigstore.json`) is attached to the GitHub release. The signature is recorded in Sigstore's public transparency log (Rekor), so it cannot be silently replaced.
- **SHA-256 hash** - published in the release notes.
- **VirusTotal** - the exact release ZIP is scanned and the result, with a link to the public report, is published in the release notes.
- **Tagged source** - every release is tagged, so the code behind each build can be read and rebuilt.
- **Microsoft Store** - the Store version additionally passes Microsoft's certification before it is published.

Releases before v1.9.8 do not have a signature bundle attached to the GitHub release. Earlier builds (from v1.6.3, January 2026) were signed individually; see the [security update log](#security-update-log).

### Signing identity

Releases are signed by the author, Marcin Firmuga:

| | |
|---|---|
| Identity | `firmuga.marcin.s@gmail.com` |
| OIDC issuer | `https://accounts.google.com` |

A valid signature must show exactly this identity and issuer. Anything else means the file did not come from the author.

### OpenSSF Best Practices Badge

**Status:** In progress ([project 11812](https://www.bestpractices.dev/projects/11812))
**Target:** "passing" level by v2.x

**Done:**
- Public version control (GitHub)
- Public issue tracker
- Contribution policy ([CONTRIBUTING.md](CONTRIBUTING.md))
- Security reporting mechanism (this document, [security.txt](https://pcworkman.dev/.well-known/security.txt))
- License declaration (GPL-3.0-only from 1.9.3; MIT up to 1.9.2)
- Automated test suite and CodeQL scanning
- Signed releases with a public transparency log entry (from v1.9.8)

**In progress:**
- Keeping the tests workflow green on every change to `main`
- Automated dependency update checks
- Security-focused code review guidelines

---

## Supported Versions

Only the latest stable version receives active security support.

| Version | Supported | Security Updates | Notes |
|---------|-----------|------------------|-------|
| 1.9.x (latest stable) | Yes | Full | Current release |
| 1.8.x | Limited | Critical only | Upgrade recommended |
| < 1.8 | No | None | End of life |

---

## Reporting a Vulnerability

### Reporting Channels

**Primary: GitHub Private Vulnerability Reporting**

1. Navigate to the [Security tab](https://github.com/HuckleR2003/PC_Workman_HCK/security)
2. Click "Report a vulnerability"
3. Provide detailed information:
   - Affected version(s)
   - Reproduction steps
   - Potential impact assessment
   - Proof of concept (if applicable)
   - Suggested fix (if known)

**Alternative: Direct Email**

If GitHub reporting is not accessible:
- Email: `firmuga.marcin.s@gmail.com`
- Subject: `[SECURITY] PC_Workman Vulnerability Report`
- Include all details listed above

English and Polish are both fine.

### What NOT to Do

- Do not open public issues for security vulnerabilities
- Do not disclose vulnerabilities publicly before patches are available
- Do not test exploits on systems you do not own or have permission to test

### Response Timeline

PC_Workman is maintained by one person, so these are commitments, not an SLA:

**Within 72 hours:**
- Acknowledgment of the report
- Initial severity assessment, or a request for more information

**Within 7 days:**
- A fix or mitigation for critical vulnerabilities (CVSS 7.0+), where technically possible
- A timeline for less critical issues

**After Fix:**
- Patched version released
- Security advisory published
- Reporter credited (unless anonymity requested)
- CVE requested where applicable

### Severity Classification

Vulnerabilities are classified using CVSS v3.1:

- **Critical (9.0-10.0):** Remote code execution, privilege escalation
- **High (7.0-8.9):** Authentication bypass, data exposure
- **Medium (4.0-6.9):** Denial of service, information disclosure
- **Low (0.1-3.9):** Minor information leaks, configuration issues

---

## Security Best Practices for Users

### Download from Official Sources Only

**Official Distribution Channels:**
- Microsoft Store: [apps.microsoft.com/detail/9PGW6WS2N50V](https://apps.microsoft.com/detail/9PGW6WS2N50V)
- GitHub Releases: [github.com/HuckleR2003/PC_Workman_HCK/releases](https://github.com/HuckleR2003/PC_Workman_HCK/releases)
- Project Website: [pcworkman.dev](https://pcworkman.dev/download/)
- SourceForge: [sourceforge.net/projects/pc-workman-hck](https://sourceforge.net/projects/pc-workman-hck/)

Copies from third-party download sites, file sharing platforms, torrents, or messages (email, Discord) should be considered untrusted.

### Verify the Signature

Download the ZIP and its `.sigstore.json` bundle from the same GitHub release, then:

```bash
pip install sigstore

sigstore verify identity PC_Workman_HCK_<version>.zip \
  --bundle PC_Workman_HCK_<version>.zip.sigstore.json \
  --cert-identity firmuga.marcin.s@gmail.com \
  --cert-oidc-issuer https://accounts.google.com
```

Expected output ends with `OK`. If verification fails, do not run the program and report it.

### Verify the Hash

Compare the SHA-256 of your download with the hash in the release notes.

**Windows PowerShell:**
```powershell
Get-FileHash PC_Workman_HCK_<version>.zip -Algorithm SHA256
```

**Linux/macOS:**
```bash
sha256sum PC_Workman_HCK_<version>.zip
```

### Check VirusTotal

Open the VirusTotal link from the release notes, or search the SHA-256 hash at [virustotal.com](https://www.virustotal.com). v1.9.8 scored **0/65**.

Programs packed with PyInstaller occasionally trigger a heuristic detection in one or two engines. Any detection by a major engine on an official release should be reported.

### Review Source Code

PC_Workman is open source. Anyone can audit the code before use:

```bash
git clone https://github.com/HuckleR2003/PC_Workman_HCK.git
cd PC_Workman_HCK
git checkout tags/v<version>
```

---

## Security Implementation Details

### Before every release

1. **Code review** of all changes since the last release, with attention to privilege escalation, input validation and secrets.
2. **Automated checks:** the test suite and CodeQL.
3. **Trials on virtual machines** (from v2.0.0): the finished program on Windows 11 in Hyper-V, with power cuts, a full disk, damaged files and every change taken back. Details: [How PC Workman is tested](https://pcworkman.dev/how-pc-workman-is-tested/).
4. **Binary checks:** VirusTotal scan of the exact release file.
5. **Signing:** Sigstore signature, bundle attached to the release, transparency log entry.
6. **Documentation:** changelog, release notes with hash and VirusTotal link, this file when practices change.

### Dependency Management

PC_Workman uses third-party libraries documented in `requirements.txt` and [DEPENDENCIES.md](docs/DEPENDENCIES.md). Security advisories for these dependencies are monitored and vulnerable versions are updated with priority.

**Dependencies with security implications:**
- `psutil` - system monitoring
- `Tkinter` - GUI toolkit (Python standard library, no third-party GUI runtime)
- `pystray` / `Pillow` - tray icon and image handling
- `LibreHardwareMonitor` (optional) - hardware sensors, loaded only if present

---

## Security Update Log

### v1.9.8 (December 07, 2026)

- Release ZIP signed with Sigstore; bundle `PC_Workman_HCK_1.9.8.zip.sigstore.json` attached to the GitHub release
- SHA-256: `ad07dffc38590966a7703aafe3d410fd85d6ceec99cebd4bdd9b6290c0b5c40f`
- VirusTotal: **0/65** ([report](https://www.virustotal.com/gui/file/ad07dffc38590966a7703aafe3d410fd85d6ceec99cebd4bdd9b6290c0b5c40f))
- This policy corrected to match practice: CodeQL runs weekly and on pull requests; signature bundles are attached to every release from now on

### v1.9.3 (November 24, 2026)

- VirusTotal: 2/71
- License changed to GPL-3.0-only

### v1.9.0 (November 17, 2026)

- VirusTotal: 3/71

### v1.8.X (July 06, 2026)

- Sigstore signature renewed for the 1.8.0 stable build
- VirusTotal scan: 0/70
- Dependency note corrected: the GUI is Tkinter (Python stdlib), not a third-party framework

### v1.6.4 (January 24, 2026)

- Sigstore signature renewed
- VirusTotal scan: 0/70
- SECURITY.md published and linked in README
- Private vulnerability reporting enabled on GitHub

### v1.6.3 (January 23, 2026)

- First release with a Sigstore digital signature
- CodeQL automated scanning enabled
- GitHub Security Advisories configured
- VirusTotal testing introduced
- Security policy documented

---

## Security Researcher Information

### Scope

**In Scope:**
- PC_Workman application code (Python source)
- Release builds (ZIP, Microsoft Store package)
- Build and release process
- Dependencies and supply chain

**Out of Scope:**
- Third-party services (GitHub, VirusTotal, Microsoft Store, etc.)
- The user's local environment or system configuration
- Social engineering attacks
- Physical security

### Testing Guidelines

**Permitted:**
- Source code review and static analysis
- Sandboxed testing of release builds
- Dependency vulnerability research
- Build process verification

**Not Permitted:**
- Testing on systems you do not own or have permission to test
- Attacks targeting GitHub or other infrastructure
- Unauthorized access to development systems
- DoS attacks against any infrastructure

### Recognition

Security researchers who report valid vulnerabilities will be:
- Acknowledged in release notes (unless anonymity requested)
- Credited in this file
- Given early access to fixes for verification

---

## Frequently Asked Questions

### Why should PC_Workman be trusted with administrative access?

It should not be trusted blindly. Everything is verifiable:
- Source code is public and auditable (GPL-3.0)
- Releases are signed with Sigstore and logged publicly (from v1.9.8 the bundle is attached to every release)
- Each release ZIP is scanned on VirusTotal and the report is linked
- The Microsoft Store version passes Microsoft's certification

Verify these before granting administrative access.

### What data does PC_Workman collect or transmit?

All system-monitoring data, CPU/GPU/RAM usage, temperatures, process info, is stored **locally on your device**. It is never your files, keystrokes, browsing, or any personal content.

The only thing that can be sent is the **anonymous hardware & usage snapshot** described above: a random install ID, component models, Windows version, region (from your locale), app version and session length; never your name, IP, files, or process names. Every outbound connection passes through a single network gate you control in **Settings**; turn Network Access off and the program makes **zero** outbound connections. See the **[Privacy Policy](PRIVACY.md)**.

### Does PC_Workman require internet access?

No. Monitoring, fan control, performance tracking and the offline hck_GPT assistant run without the internet. Network access is on by default since v1.8.0, only for the anonymous snapshot, and can be switched off in Settings at any time.

### What happens if development stops?

The repository stays public. The GPL-3.0 license permits forking and continuing development, and commercial or non-commercial use, as long as the source of every distributed version stays open under GPL-3.0.

### Is there a bug bounty program?

Not currently. PC_Workman is developed by a single person without funding. All reports are taken seriously, researchers are publicly credited, and fixes are prioritized by severity.

---

## Contact Information

**Security Vulnerabilities:**
GitHub Private Vulnerability Reporting (preferred) or email `firmuga.marcin.s@gmail.com`

**Machine-readable contact:** <https://pcworkman.dev/.well-known/security.txt>

**Developer:**
Marcin Firmuga
- GitHub: [@HuckleR2003](https://github.com/HuckleR2003)
- X/Twitter: [@hck_lab](https://x.com/hck_lab)
- LinkedIn: [/marcinfirmuga](https://linkedin.com/in/marcinfirmuga)
- ORCID: [0009-0005-4138-587X](https://orcid.org/0009-0005-4138-587X)

---

## Policy Updates

**Last Updated:** December 07, 2026
**Version:** 1.6

Changes to this policy are tracked in the git history and noted in release notes.

---

**PC_Workman Security Policy**
Maintained by Marcin Firmuga | HCK_Labs
GPL-3.0 | Open Source | Transparent by Design
