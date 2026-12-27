"""Give each candidate a category and tags, and merge it into data/tools.yaml.

Usage (from the repository root):

    python -m scripts.categorize candidates.yaml [-o data/tools.yaml]

A record already present in the output keeps its curated fields (name,
category, tags, description, homepage); only its ``auto`` block is refreshed.
New records get a first-pass category and tags to be reviewed by hand.
Repositories that no longer exist, or that data/excluded.yaml lists, are not
added.
"""

import argparse
import re
import sys
from pathlib import Path

from scripts.lib import norm

MAX_TAGS = 8
WEIGHT_TOPIC, WEIGHT_NAME, WEIGHT_DESCRIPTION = 3, 2, 1

# category id -> keywords. A keyword matches whole words; "-" and "_" in the
# text are read as spaces, so "sql injection" also matches "sql-injection".
RULES = {
    "recon-osint": [
        "osint", "recon", "reconnaissance", "information gathering", "dork", "dorks", "dorking",
        "shodan", "censys", "wayback", "attack surface", "asset discovery", "screenshot",
        "screenshots", "crawler", "crawling", "spider", "secrets", "secret", "endpoints",
        "linkfinder", "github search", "footprinting", "favicon", "asn", "whois",
    ],
    "subdomain-dns": [
        "subdomain", "subdomains", "subdomain enumeration", "subdomain takeover", "dns",
        "dnssec", "zone transfer", "vhost", "virtual host", "virtual hosts",
        "certificate transparency", "crt sh", "resolver", "resolvers",
    ],
    "scanning-enum": [
        "scanner", "scanning", "port scanner", "port scan", "portscan", "nmap", "masscan",
        "enumeration", "vulnerability scanner", "vulnerability scanning", "nuclei",
        "fingerprint", "fingerprinting", "smb", "snmp", "cms", "wordpress", "wpscan", "drupal",
        "joomla", "ssl", "tls",
    ],
    "web-app": [
        "xss", "cross site scripting", "sqli", "sql injection", "sqlmap", "nosql", "ssrf",
        "csrf", "cors", "ssti", "template injection", "xxe", "lfi", "rfi", "open redirect",
        "crlf", "request smuggling", "smuggling", "burp", "burpsuite", "burp suite",
        "burp extension", "burp extensions", "jwt", "graphql", "web cache", "cache poisoning",
        "deserialization", "command injection", "prototype pollution", "waf", "403",
        "path traversal", "directory traversal", "websocket", "oauth", "saml", "idor",
        "race condition", "web application security", "websecurity", "file upload", "aem",
        "http", "intercepting proxy", "host header",
    ],
    "fuzzing": [
        "fuzz", "fuzzer", "fuzzing", "ffuf", "content discovery", "directory brute",
        "directory bruteforce", "dirbuster", "dirsearch", "directory scanner",
        "parameter discovery", "hidden parameters", "path brute", "web fuzzer",
    ],
    "exploitation": [
        "exploit", "exploits", "exploitation", "exploitation framework", "metasploit", "rce",
        "remote code execution", "poc", "cve",
    ],
    "post-exploitation-c2": [
        "c2", "command and control", "post exploitation", "reverse shell", "revshell",
        "reverse shells", "webshell", "web shell", "backdoor", "rat", "implant", "beacon",
        "cobalt strike", "cobaltstrike", "aggressor", "persistence", "lateral movement",
        "tunnel", "tunneling", "pivoting", "pivot", "exfiltration", "bind shell", "shell",
    ],
    "priv-esc": [
        "privilege escalation", "privesc", "potato", "uac", "uac bypass", "suid", "linpeas",
        "winpeas", "local privilege escalation", "lpe", "escalation",
    ],
    "active-directory": [
        "active directory", "activedirectory", "kerberos", "kerberoasting", "ldap",
        "bloodhound", "ntlm", "domain controller", "adcs", "gpo", "dcsync", "domain admin",
        "ad", "windows domain",
    ],
    "credentials": [
        "password", "passwords", "credential", "credentials", "hash", "hashes", "cracking",
        "cracker", "hashcat", "bruteforce", "brute force", "brute forcing", "mimikatz", "lsass",
        "password spraying", "spraying", "keylogger", "phishing", "token", "tokens", "mfa",
        "2fa", "stealer", "default credentials", "login",
    ],
    "wireless": [
        "wifi", "wi fi", "wireless", "bluetooth", "ble", "wpa", "wpa2", "rfid", "nfc", "sdr",
        "802 11", "deauth",
    ],
    "network-mitm": [
        "mitm", "man in the middle", "sniffer", "sniffing", "packet", "packets", "arp",
        "spoofing", "spoof", "pcap", "voip", "sip", "icmp", "llmnr", "poisoner", "ipv6",
        "network security", "network", "tcp", "udp", "cisco", "router",
    ],
    "cloud-container": [
        "aws", "azure", "gcp", "s3", "bucket", "buckets", "cloud", "kubernetes", "k8s",
        "docker", "container", "containers", "m365", "o365", "office 365", "microsoft 365",
        "entra", "lambda", "iam", "firebase", "cloud security",
    ],
    "mobile": [
        "android", "ios", "apk", "mobile", "frida", "ipa", "mobile security",
    ],
    "reversing-binary": [
        "reverse engineering", "disassembler", "decompiler", "debugger", "ghidra", "radare2",
        "binary analysis", "malware analysis", "rop", "pwn", "binary", "firmware",
        "static analysis",
    ],
    "forensics-ir": [
        "forensics", "forensic", "incident response", "dfir", "volatility", "yara",
        "threat hunting", "blue team", "detection", "siem", "threat intelligence", "logs",
        "honeypot", "integrity",
    ],
    "payloads-evasion": [
        "obfuscation", "obfuscator", "obfuscate", "obfuscated", "evasion", "av bypass",
        "antivirus", "edr", "amsi", "shellcode", "loader", "packer", "crypter",
        "payload generator", "dropper", "process injection", "syscalls", "macro", "bypass av",
        "defender", "applocker",
    ],
    "wordlists": [
        "wordlist", "wordlists", "seclists", "payload list", "dictionary", "dictionaries",
        "payloads", "wordlist generator",
    ],
}

# Topic synonyms folded into one tag.
SYNONYMS = {
    "bug-bounty": "bugbounty", "bugbounty-tool": "bugbounty", "bug-bounty-tools": "bugbounty",
    "bugbountytips": "bugbounty", "bugcrowd": "bugbounty", "hackerone": "bugbounty",
    "pentest": "pentesting", "penetration-testing": "pentesting",
    "reconnaissance": "recon", "information-gathering": "recon",
    "red-team": "redteam", "red-teaming": "redteam", "redteaming": "redteam",
    "redteam-tools": "redteam",
    "subdomain": "subdomain-enumeration", "subdomains": "subdomain-enumeration",
    "subdomain-scanner": "subdomain-enumeration", "subdomain-finder": "subdomain-enumeration",
    "fuzz": "fuzzing", "fuzzer": "fuzzing",
    "sql-injection": "sqli", "sqlinjection": "sqli",
    "cross-site-scripting": "xss", "xss-scanner": "xss", "xss-detection": "xss",
    "burp": "burpsuite", "burp-extensions": "burpsuite", "burp-plugin": "burpsuite",
    "burpsuite-extender": "burpsuite", "burp-extension": "burpsuite",
    "osint-tool": "osint", "osint-python": "osint",
    "port-scanner": "port-scanning", "portscanner": "port-scanning",
    "vulnerability-scanners": "vulnerability-scanner",
    "brute-force": "bruteforce", "privesc": "privilege-escalation",
    "activedirectory": "active-directory", "wi-fi": "wifi",
    "exploits": "exploit", "exploitation": "exploit", "payloads": "payload",
    "command-and-control": "c2", "post-exploitation": "postexploitation",
    "reverse-shells": "reverse-shell", "web-shell": "webshell",
}

# Topics that say nothing about what a tool does.
NOISE = {
    "security", "security-tools", "security-tool", "hacking", "hacking-tool", "hacking-tools",
    "infosec", "cybersecurity", "cyber-security", "python", "python3", "python2", "golang",
    "go", "rust", "javascript", "typescript", "nodejs", "bash", "shell", "powershell", "ruby",
    "java", "csharp", "c", "cpp", "php", "perl", "hacktoberfest", "tool", "tools", "cli",
    "pentest-tool", "pentest-tools", "pentesting-tools", "penetration-testing-tools",
    "offensive-security", "security-audit", "security-automation", "security-vulnerability",
    "security-testing", "security-research", "ethical-hacking", "hack", "hacker", "hackers",
    "awesome", "awesome-list", "kali-linux", "kali", "automation", "framework", "web",
    "vulnerability", "vulnerabilities", "application-security", "appsec", "testing",
    "command-line", "command-line-tool", "open-source", "opensource", "script", "scripts",
    "oscp", "ctf", "ctf-tools", "network-security", "information-security", "docker",
}

# Tags read from the name and description, for repositories without topics.
KEYWORD_TAGS = {
    "xss": "xss", "sql injection": "sqli", "sqli": "sqli", "ssrf": "ssrf", "csrf": "csrf",
    "cors": "cors", "ssti": "ssti", "xxe": "xxe", "lfi": "lfi", "crlf": "crlf", "jwt": "jwt",
    "graphql": "graphql", "open redirect": "open-redirect", "request smuggling": "http-smuggling",
    "subdomain": "subdomain-enumeration", "subdomains": "subdomain-enumeration",
    "subdomain takeover": "subdomain-takeover", "dns": "dns", "osint": "osint", "recon": "recon",
    "reconnaissance": "recon", "scanner": "scanner", "fuzzer": "fuzzing", "fuzzing": "fuzzing",
    "burp": "burpsuite", "wordlist": "wordlist", "wordlists": "wordlist", "s3": "s3",
    "aws": "aws", "azure": "azure", "gcp": "gcp", "kubernetes": "kubernetes",
    "active directory": "active-directory", "kerberos": "kerberos", "ntlm": "ntlm",
    "c2": "c2", "reverse shell": "reverse-shell", "webshell": "webshell",
    "privilege escalation": "privilege-escalation", "phishing": "phishing",
    "android": "android", "ios": "ios", "wifi": "wifi", "wordpress": "wordpress",
    "secrets": "secrets", "screenshot": "screenshots", "screenshots": "screenshots",
    "shellcode": "shellcode", "obfuscation": "obfuscation", "obfuscator": "obfuscation",
    "password": "passwords", "passwords": "passwords", "bruteforce": "bruteforce",
    "brute force": "bruteforce", "port scanner": "port-scanning", "nmap": "nmap",
    "waf": "waf", "api": "api", "javascript": "javascript-analysis", "github": "github",
    "windows": "windows", "linux": "linux", "macos": "macos",
}


def _flat(text):
    return " " + re.sub(r"[^a-z0-9]+", " ", str(text or "").lower()).strip() + " "


def _has(flat_text, keyword):
    return f" {keyword} " in flat_text


def pick_category(record):
    """Return the best-scoring category id, or ``misc`` when nothing matches."""
    name = _flat(re.sub(r"(?<=[a-z])(?=[A-Z])", " ", record.get("name", "")))
    description = _flat(record.get("description"))
    topics = [_flat(t) for t in (record.get("auto") or {}).get("topics", [])]
    best, best_score = "misc", 0
    for category, keywords in RULES.items():
        score = 0
        for keyword in keywords:
            score += WEIGHT_TOPIC * sum(1 for t in topics if _has(t, keyword))
            score += WEIGHT_NAME * _has(name, keyword)
            score += WEIGHT_DESCRIPTION * _has(description, keyword)
        if score > best_score:
            best, best_score = category, score
    return best


def pick_tags(record):
    """Return up to MAX_TAGS sorted, unique, lower-case tags."""
    tags = set()
    for topic in (record.get("auto") or {}).get("topics", []):
        topic = topic.lower().strip()
        topic = SYNONYMS.get(topic, topic)
        if topic and topic not in NOISE:
            tags.add(topic)
    text = _flat(f"{record.get('name', '')} {record.get('description', '')}")
    for keyword, tag in KEYWORD_TAGS.items():
        if _has(text, keyword):
            tags.add(tag)
    return sorted(tags)[:MAX_TAGS]


def merge(existing, candidates, excluded=()):
    """Return ``(records, review)``: existing records with refreshed ``auto``
    plus categorized new ones, and the names that fell back to ``misc``.
    Repositories listed in ``excluded`` are neither added nor kept."""
    skip = {norm.normalize_repo(e["repo"]) for e in excluded}
    by_key = {
        norm.normalize_repo(r["repo"]): dict(r) for r in existing
        if norm.normalize_repo(r["repo"]) not in skip
    }
    review = []
    for candidate in candidates:
        key = norm.normalize_repo(candidate["repo"])
        if key in skip:
            continue
        auto = candidate.get("auto") or {}
        if key in by_key:
            if auto:
                by_key[key]["auto"] = auto
            continue
        if auto.get("status") == "gone":
            continue
        record = {
            "name": candidate["name"],
            "repo": candidate["repo"],
            "category": pick_category(candidate),
            "description": candidate.get("description", ""),
        }
        if candidate.get("homepage"):
            record["homepage"] = candidate["homepage"]
        record["tags"] = pick_tags(candidate)
        record["sources"] = list(candidate.get("sources", []))
        record["auto"] = auto
        if record["category"] == "misc":
            review.append(record["name"])
        by_key[key] = record
    return list(by_key.values()), review


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("candidates")
    parser.add_argument("-o", "--output", default=str(norm.DATA / "tools.yaml"))
    args = parser.parse_args(argv)
    output = Path(args.output)
    existing = norm.load_yaml(output) if output.exists() else []
    excluded_path = norm.DATA / "excluded.yaml"
    excluded = (norm.load_yaml(excluded_path) or []) if excluded_path.exists() else []
    records, review = merge(existing or [], norm.load_yaml(args.candidates), excluded)
    records = norm.sort_records(records, norm.load_categories())
    norm.dump_yaml(records, output)
    print(f"{len(records)} records -> {output} ({len(records) - len(existing or [])} new)")
    for name in review:
        print(f"review (misc): {name}", file=sys.stderr)


if __name__ == "__main__":
    main()
