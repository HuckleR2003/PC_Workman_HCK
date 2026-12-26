"""Outside sources the Central pages may cite. Every entry was read at its address on the date in CHECKED,
and "says" holds only what that page itself says (no study numbers we did not read).

Rules:
  * a page cites a source only for what "says" holds; a new claim means reading the source again;
  * before citing a standard as something Central follows, check the code follows it (see "central");
  * new entries: read the page first, note the date, keep quotes under 15 words."""

from __future__ import annotations

import html

CHECKED = "2026-12-25"

S = {
    "rfc6238": dict(
        name="TOTP: Time-Based One-Time Password Algorithm (RFC 6238)", publisher="IETF", date="2011-05",
        url="https://www.rfc-editor.org/rfc/rfc6238",
        says="Recommends a 30-second time step, and at most one time step allowed as network delay.",
        central="totp.py: STEP = 30, accepts the current step and one either side, remembers the last used step."),
    "rfc8032": dict(
        name="Edwards-Curve Digital Signature Algorithm (EdDSA) (RFC 8032)", publisher="IETF", date="2017-01",
        url="https://www.rfc-editor.org/rfc/rfc8032",
        says="Defines Ed25519 and Ed448 signatures.",
        central="ed25519.py: Ed25519 in plain Python, used for offline licence files."),
    "rfc9846": dict(
        name="The Transport Layer Security (TLS) Protocol Version 1.3 (RFC 9846)", publisher="IETF", date="2026-07",
        url="https://www.rfc-editor.org/rfc/rfc9846",
        says="Current TLS 1.3 specification; obsoletes RFC 8446 and RFC 5246 (TLS 1.2). Client certificate authentication is optional in the protocol.",
        central="TLS is planned (config.py, server.py say so): cite only as the planned standard, never as done."),
    "rfc8018": dict(
        name="PKCS #5: Password-Based Cryptography Specification Version 2.1 (RFC 8018)", publisher="IETF", date="2017-01",
        url="https://www.rfc-editor.org/rfc/rfc8018",
        says="Defines PBKDF2 (section 5.2).",
        central="accounts.py and backup.py: PBKDF2-HMAC-SHA256."),
    "owasp_pw": dict(
        name="Password Storage Cheat Sheet", publisher="OWASP Cheat Sheet Series", date="",
        url="https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html",
        says="Lists Argon2id first; for PBKDF2-HMAC-SHA256 recommends 600,000 iterations.",
        central="accounts.py and backup.py: PBKDF2-HMAC-SHA256 with 600,000 iterations and a random 16-byte salt (since 25.12.2026; older hashes are recomputed at the next correct sign-in)."),
    "nist63b": dict(
        name="SP 800-63B-4, Digital Identity Guidelines: Authentication and Authenticator Management", publisher="NIST", date="2025-07",
        url="https://csrc.nist.gov/pubs/sp/800/63/b/4/final",
        says="Limit consecutive failed attempts to no more than 100 (lower limits allowed). Inactivity timeout: no more than 1 hour at AAL2, 15 minutes at AAL3.",
        central="screenlock.py: default idle lock 15 minutes (choices 0, 5, 15, 30). accounts.py: wrong tries counted per account, apart at the Central PC and from the network; from the 5th in a row a wait of 30 s doubling to 15 min; after 100 the account stops at that place until cleared on the Central PC (tests/test_signin_security.py)."),
    "sre_monitoring": dict(
        name="Monitoring Distributed Systems (Site Reliability Engineering, chapter 6), Rob Ewaschuk", publisher="Google / O'Reilly", date="2017",
        url="https://sre.google/sre-book/monitoring-distributed-systems/",
        says="\"Every page should be actionable.\" Good alerting has good signal and very low noise.",
        central="Problems open only when a reading lasts; one short list of tasks instead of a stream of alerts."),
    "nagios_flap": dict(
        name="Detection and Handling of State Flapping (Nagios Core 4 documentation)", publisher="Nagios", date="",
        url="https://assets.nagios.com/downloads/nagioscore/docs/nagioscore/4/en/flapping.html",
        says="Flapping is a state changing too often, causing a storm of problem and recovery notifications; detection uses separate high and low thresholds.",
        central="Problems that do not flap: open when it lasts, close when the fix holds."),
    "wcag22": dict(
        name="Web Content Accessibility Guidelines (WCAG) 2.2", publisher="W3C Recommendation", date="2024-12-12",
        url="https://www.w3.org/TR/WCAG22/",
        says="The W3C standard for accessible web content (Recommendation, 12 December 2024). It includes Success Criterion 1.4.10 Reflow.",
        central="Cite only for what an accessibility check of the Central UI actually measured; narrow-layout tests may cite 1.4.10 Reflow by name only."),
    "gdpr_art5": dict(
        name="Regulation (EU) 2016/679 (GDPR), Article 5(1)(c)", publisher="European Union, EUR-Lex", date="2016-04-27",
        url="https://eur-lex.europa.eu/eli/reg/2016/679/oj",
        says="Data minimisation: personal data adequate, relevant and limited to what is necessary for the purposes.",
        central="Hardware readings only, no screens or keystrokes; retention 7 to 365 days."),
    "cisa_backup": dict(
        name="Data Backup Options, Paul Ruggiero and Matthew A. Heckathorn (Carnegie Mellon University)", publisher="US-CERT / CISA", date="2012",
        url="https://www.cisa.gov/sites/default/files/publications/data_backup_options.pdf",
        says="The 3-2-1 rule: 3 copies (1 primary, 2 backups), on 2 different media types, 1 stored offsite.",
        central="backup.py: an encrypted backup file the admin keeps elsewhere."),
    "webauthn3": dict(
        name="Web Authentication: An API for accessing Public Key Credentials, Level 3", publisher="W3C Recommendation", date="2026-08-25",
        url="https://www.w3.org/TR/webauthn-3/",
        says="Web applications create and use strong, scoped public key credentials; a credential is scoped to one Relying Party and its origins.",
        central="real/webauthn.py: Windows Hello and security keys (needs https)."),
    "rfc5280": dict(
        name="Internet X.509 Public Key Infrastructure Certificate and Certificate Revocation List (CRL) Profile (RFC 5280)", publisher="IETF", date="2008-05",
        url="https://www.rfc-editor.org/rfc/rfc5280",
        says="The profile of X.509 certificates used on the internet.",
        central="real/x509.py: the school CA and server and agent certificates."),
    "rfc8314": dict(
        name="Cleartext Considered Obsolete: Use of TLS for Email Submission and Access (RFC 8314)", publisher="IETF", date="2018-01",
        url="https://www.rfc-editor.org/rfc/rfc8314",
        says="Recommends Implicit TLS for SMTP submission; clients and servers should implement STARTTLS on port 587 and Implicit TLS on port 465.",
        central="real/mail_smtp.py: plain-text connections refused, only STARTTLS or TLS."),
    "ms_oauth_smtp": dict(
        name="Authenticate an IMAP, POP or SMTP connection using OAuth", publisher="Microsoft Learn", date="2025-10-17",
        url="https://learn.microsoft.com/en-us/exchange/client-developer/legacy-protocols/how-to-authenticate-an-imap-pop-smtp-application-by-using-oauth",
        says="SMTP connections to Microsoft 365 can sign in with OAuth: AUTH XOAUTH2 with a token.",
        central="real/mail_smtp.py: Microsoft 365 and Google with OAuth tokens instead of a password."),
    "ms_firewall": dict(
        name="Windows Firewall", publisher="Microsoft Learn", date="2026-11-17",
        url="https://learn.microsoft.com/en-us/windows/security/operating-system-security/network-security/windows-firewall/",
        says="Three network profiles: domain, private and public; public is the default for unidentified networks.",
        central="guides.py and real/netprofile.py: the rule limited to Domain and Private and the local subnet; Public is flagged."),
    "ms_event41": dict(
        name="Event ID 41: The system has rebooted without cleanly shutting down first", publisher="Microsoft Learn", date="2026-02-19",
        url="https://learn.microsoft.com/en-us/troubleshoot/windows-client/performance/event-id-41-restart",
        says="Event 41 (Kernel-Power) reports that something unexpected prevented Windows from shutting down correctly.",
        central="real/collectors.py and real/history_db.py: restarts read from the System event log."),
    "cabf_br": dict(
        name="Baseline Requirements for TLS Server Certificates, version 2.3.2", publisher="CA/Browser Forum", date="2026-12-03",
        url="https://cabforum.org/working-groups/server/baseline-requirements/requirements/",
        says="Publicly trusted server certificates: at most 200 days from 15 March 2026, 100 days from 15 March 2027, 47 days from 15 March 2029.",
        central="HOLD: applies to publicly trusted CAs; Central uses its own school CA with 397-day certificates. Do not cite as compliance."),
}

YEAR = lambda d: d[:4] if d else ""


def items(keys, lang: str) -> str:
    """The "Sources" list: name, publisher, year, link. Refuses held sources."""
    rows = []
    for k in keys:
        s = S[k]
        if s["central"].startswith("HOLD"):
            raise ValueError(f"source {k} is on hold: {s['central']}")
        yr = YEAR(s["date"]) or ("accessed " if lang == "en" else "dostęp ") + CHECKED
        rows.append(f'<li><a href="{s["url"]}" rel="noopener">{html.escape(s["name"])}</a>, {html.escape(s["publisher"])}, {yr}.</li>')
    return '<ol class="ct-sources">' + "".join(rows) + "</ol>" if rows else ""


def ld(keys) -> list:
    """schema.org citation entries for the TechArticle."""
    out = []
    for k in keys:
        s = S[k]
        e = {"@type": "CreativeWork", "name": s["name"], "url": s["url"], "publisher": {"@type": "Organization", "name": s["publisher"]}}
        if s["date"]:
            e["datePublished"] = s["date"]
        out.append(e)
    return out
