# SSH Honeypot: Cowrie + Splunk Detection Engineering

An internet-facing SSH honeypot that captured **340,000+ events from 2,100+ attacker IPs** in its first 12 days, analysed in Splunk and turned into **8 scheduled detections mapped to MITRE ATT&CK**, each tested against the captured data before deployment.

The interesting part is less the attacks than what the data forced me to correct: three detections were redesigned after the data contradicted my first idea, a "hardening" change turned out to only blind the sensor, and the first version of the alerts silently missed every event that arrived late.

> All IPs, URLs and domains below are defanged (`[.]`, `hxxp`). The honeypot's own address and my home network are omitted.

---

## Architecture

```mermaid
flowchart LR
    A[Internet attackers] -->|SSH :22| N[ufw NAT 22 → 2222]
    subgraph VM [Cloud VM · Ubuntu 24.04 · 1 GB]
        N --> C[Cowrie 3.1.13<br/>fake shell, hostname web-prod-02]
        C -->|cowrie.json| F[Splunk Universal Forwarder]
        R[Real SSH :22222<br/>key-only, no root]
    end
    F -->|Tailscale tunnel :9997| S
    subgraph Indexer [Splunk Enterprise · laptop]
        S[index=honeypot] --> D[Dashboard]
        S --> AL[8 scheduled alerts<br/>HP-01 … HP-08]
    end
```

| Layer | Choice | Why |
|---|---|---|
| Sensor | Cowrie 3.1.13 on a $6/month cloud VM | Disposable; no home network exposure |
| Traffic | ufw NAT redirects public port 22 to Cowrie on 2222 | Attackers hit the default SSH port; real admin SSH moved to 22222, key-only |
| Egress | Outbound 25/465/587 denied | The box can never relay spam |
| Transport | Splunk UF over a Tailscale tunnel | Indexer is never exposed to the internet; port 9997 accepts only the Tailscale range |
| Analysis | Splunk Enterprise, Splunk Web bound to localhost | Detection development, dashboard, alerting |

---

## Dashboard

![Honeypot Overview: totals, connections per hour, countries, SSH client tools](screenshots/dashboard-overview.png)

<details>
<summary>Lower half: credentials, commands, dropped files, fingerprinting sessions per day</summary>

![Honeypot Overview, lower half](screenshots/dashboard-details.png)

</details>

---

## Key findings (Dec 15–27, 2026)

**1. One network block produced ~60% of all traffic.** 36 IPs in a single /24 (77.239.124[.]0/24) ran one fixed list of ~1,786 username/password pairs. A single worker IP ran the list (or a fixed slice: 1,286 or 500 attempts) at ~12 logins a minute, then went quiet while a fresh IP took over. 21 worker IPs, plus a dozen one-off logins. After logging in it ran only `uname` and left: an inventory scanner, not an intruder.

**2. A two-stage bot campaign, proven with data.** 51 IPs ran the same one-liner that prints the OS and CPU core count. **37 of them then downloaded a Perl Shellbot** (IRC-controlled, VirusTotal 40/62) from hxxp://101.32.216[.]220/elox. **Zero IPs downloaded it without profiling first.** The download server itself also attacked the honeypot.

**3. Uploads were cryptominers.** Files pushed in over SCP/SFTP included three Multiverze Linux miners (VirusTotal 35–41 detections each), two apparently named `sshd` to pass as the SSH daemon, plus an IRC shell bot. One attacker uploaded a 64-bit and a 32-bit "Hello, world" binary into `/bin/` together: an architecture probe to decide which payload build to send.

**4. Outlaw botnet persistence.** 20 IPs wrote the well-known `mdrfckr` SSH key into `authorized_keys` (VirusTotal 32/59), giving the operator password-free access for later miner installs.

**5. A honeypot-detection toolkit.** 18 IPs across 5 network blocks ran the same 9-test shell harness in ~2,000 sessions to decide whether the box was real. Replaying a recorded session showed **Cowrie passed every test**. The weak point was Cowrie's default answers to a separate profiling script: a desktop GPU and Wi-Fi card on a cloud server, a boot date that changed on every restart, an empty `last` history. Those were fixed on Dec 27–28 (see *Anti-fingerprinting*).

**6. A probe looking for AI-agent honeypots.** One automated session ran 25 marker-wrapped checks, including a disk-wide `grep` for text that research honeypots plant to catch AI hacking agents (prompt-injection bait). Either the tool avoids such traps or it *is* an AI agent avoiding them. The exact search strings are withheld so they cannot be used to tune evasion.

**7. Tunneling attempts, none successful.** 915 SSH port-forwarding requests (Dec 15–24) tried to use the honeypot as a proxy. Reading Cowrie's source showed every one went to a fake channel that logs the first packet and closes. Nothing was ever relayed (see *Lessons*).

**8. A proxy-harvesting checker that guesses one password an hour.** Three IPs (2.57.121[.]25, 2.57.121[.]112, 193.46.255[.]86) sending a fake PuTTY banner returned about hourly for two weeks. Each session tried one new password from its own wordlist (router defaults, first names, leaked passwords), typed no command, and asked for a tunnel to the same rented server in Paris (62.210.131[.]144:2535): a box that can reach it is a working proxy. One guess an hour stays under fail2ban and HP-05, so HP-09 was built for it. Seven other IPs ran the same idea by asking the honeypot to connect back to their own address.

---

## Detections

| ID | Detects | MITRE ATT&CK | Severity | Notes |
|---|---|---|---|---|
| [HP-01](detections/HP-01.spl) | SSH key written to `authorized_keys` | T1098.004 | High | Tags the Outlaw key |
| [HP-02](detections/HP-02.spl) | Sandbox / honeypot fingerprinting | T1497.001 | Medium | Known toolkit + generic `/proc` checks |
| [HP-03](detections/HP-03.spl) | Write → chmod → execute test | T1059.004, T1222.002 | Medium | Matched exactly the 18 toolkit IPs, nothing else |
| [HP-04](detections/HP-04.spl) | Malware download or SCP/SFTP upload | T1105 | High | Ignores file writes with no remote source |
| [HP-05](detections/HP-05.spl) | List-based brute force | T1110 (likely .004) | Low | ≥50 attempts and ≥10 usernames per IP |
| [HP-06](detections/HP-06.spl) | CPU/GPU hardware profiling | T1082 | Medium | Stage 1 of the Shellbot chain; excludes HP-02's actor |
| [HP-07](detections/HP-07.spl) | Command obfuscation | T1027 | Medium | base64/eval never seen: zero-baseline rule, tested on synthetic input |
| [HP-08](detections/HP-08.spl) | SSH tunneling | T1572 | High | Fired on live traffic 10 minutes after logging was restored |
| [HP-09](detections/HP-09.spl) | Slow brute force over days | T1110.001 | Medium | 10+ passwords on 5+ of 7 days, ≤30 sessions a day; ignores scanners that never log in |

![The detections scheduled and enabled in Splunk](screenshots/alerts.png)

HP-01 to HP-08 run every 15 minutes, throttle per source IP for 24 hours, and select events by **arrival time** in Splunk, not event time:

```
`hp` earliest=-7d latest=now _index_earliest=-30m@m _index_latest=@m ...
```

HP-09 looks for patience rather than bursts, so it runs hourly over the past 7 days by event time; late data is counted on a later run.

The full Splunk export is in [`detections/savedsearches.conf`](detections/savedsearches.conf).

---

## Anti-fingerprinting (Dec 27)

The fingerprinting scripts in Finding 6 check whether the box looks real. Five answers from Cowrie's defaults did not hold up, so they were changed and each change was tested by logging in as an attacker would:

| Check | Cowrie default | Changed to | Why |
|---|---|---|---|
| `lspci` | 2009 AMD desktop board, GeForce GTX 650, **Wi-Fi card** | The droplet's own `lspci` (KVM/Virtio devices) | No datacenter server has Wi-Fi; the new output also matches `lscpu` (Xeon E5-2680 v4) |
| Boot date (`uptime`, `last`, `/proc/uptime`) | Random 1–90 days, re-drawn on every restart | Pinned to one date by [`set-boot-offset.sh`](cowrie/set-boot-offset.sh), run before each start | A machine whose boot date jumps between visits is not a real machine |
| `ssh -V` | OpenSSH 7.9p1 / OpenSSL 1.1.1a (2018) | OpenSSH 9.2p1 Debian-2+deb12u3 / OpenSSL 3.0.13 | Must match the SSH banner and the Debian 12 kernel Cowrie already reports |
| `last` | Only the visitor's own session | A `reboot` line at the pinned boot date and about one root login every 5 days from private VPC addresses ([`cowrie/commands/last.py`](cowrie/commands/last.py)) | A server up for 41 days has a login history; the rows are computed from the boot date, so every visitor sees the same ones |
| `/etc/passwd`, `/etc/group`, `/home` | A Debian 7-era user list (`gnats`, `libuuid`, a VirtualBox `vboxsf` group) and Cowrie's well-known user `phil` | Debian 12 files with an admin user `deploy` in `sudo` ([`cowrie/honeyfs-custom/`](cowrie/honeyfs-custom/)), served through `contents_path`; a copy of the filesystem pickle renames `/home/phil` and matches the listed file sizes ([`fs_customize.py`](cowrie/fs_customize.py)) | The kernel, banner and `ssh -V` all say Debian 12; a 2014 user list on a 2024 kernel gives it away, and `phil` is the first thing honeypot hunters check |

The SSH banner every scanner sees was already consistent (`OpenSSH_9.2p1 Debian-2+deb12u3`). `lspci` and `last` are Python commands in Cowrie, so a canned text file cannot override them; the files themselves are replaced ([`cowrie/commands/`](cowrie/commands/)) and must be re-applied after a Cowrie upgrade. The boot-offset hook is prefixed with `-` in systemd so a script failure cannot stop the honeypot (the first attempt, with the script missing, did exactly that).

Early check: sessions that ran `lspci` and then downloaded something went from 69% (18 IPs) before the change to 90% (5 IPs) in the first day after. That shows the cloud-VM hardware did not scare bots off; with five IPs it does not show an improvement. The load average stays at `0.00`; that was left alone, because the real droplet this runs on also reads `0.00 0.00 0.00` when idle.

## Lessons (what the data corrected)

**Event-time alerting silently missed late data.** The indexer is a laptop. While it sleeps, the forwarder queues logs and delivers them up to 12 hours late. The first alert version looked at "events from the last 15 minutes", so a backlog arriving at 10 a.m. stamped 3 a.m. was never checked: one alert fired in 19 hours. Switching to index-time windows (with overlap, plus throttling against duplicates) checks every event exactly once. Trade-off: an attack at 3 a.m. alerts when the laptop wakes.

**Test the hypothesis before writing the rule.** I first described the 77.239.124[.]0/24 scanner as "rotating IP on every attempt" and built a subnet-spray detection for it. It returned nothing. Counting per IP in 15-minute windows showed one IP at a time making ~180 attempts. The rule was rebuilt as per-IP list brute force (HP-05), and the finding was corrected.

**Read the code before "hardening".** I disabled Cowrie's SSH forwarding to stop the honeypot being used as a proxy. Reading `forwarding.py` later showed that with default settings Cowrie never relays anything; it logs and refuses. The change added no safety and hid three days of tunneling. Forwarding was re-enabled and verified with a test tunnel that returned an empty reply.

**Know what a threshold cannot see.** HP-05 catches fast list attacks; a slow one (111 attempts over four hours) stays under it. HP-07 covers techniques never observed, so it was validated with synthetic commands, including one that must *not* match.

**Exclude yourself, but verify first.** The `hp` macro removes my own test connections. An unfamiliar IP was confirmed as mine before it was excluded; hiding a real attacker from every alert would be worse than counting one test session.

---

## Repository layout

```
cowrie/            cowrie.cfg, systemd unit, log-cleanup cron, ufw NAT rule and firewall status
cowrie/            set-boot-offset.sh + systemd/boot-offset.conf, commands/lspci.py + last.py, honeyfs-custom/ + fs_customize.py (anti-fingerprinting)
splunk/forwarder/  inputs.conf (monitors cowrie.json), outputs.conf, limits.conf
splunk/indexer/    props.conf (JSON parsing, UTC timestamps), indexes.conf, inputs.conf, web.conf, macros.conf
splunk/            honeypot_overview.xml (Classic dashboard)
detections/        HP-01…HP-08 as readable .spl files + savedsearches.conf export
screenshots/       dashboard, alerts, investigation views
```

## Reproducing it

1. Cloud VM: move real SSH to a high port with key-only login, install Cowrie as an unprivileged user, run it under systemd ([`cowrie/cowrie.service`](cowrie/cowrie.service)).
2. Add the NAT redirect from [`cowrie/ufw-nat.rules`](cowrie/ufw-nat.rules) to `/etc/ufw/before.rules`; deny outbound mail ports.
3. Install the Splunk Universal Forwarder; drop in [`splunk/forwarder/`](splunk/forwarder/) and set your indexer address.
4. Optional: apply the anti-fingerprinting changes ([`cowrie/`](cowrie/)); test each by logging in to the honeypot.
5. On the indexer: create the `honeypot` index, add [`props.conf`](splunk/indexer/props.conf) and the `hp` macro with your own IPs, import the dashboard and saved searches.
6. Before writing any alert, run the search over all data and check what it actually returns.

## Limitations

- Single sensor, 12 days, one cloud provider: findings describe what reached this box, not the internet at large.
- Cowrie accepts almost any password, so "logins accepted" measures the honeypot's settings, not attacker success.
- GeoIP and hosting-provider names identify where a machine is hosted, not who operates it.
- Splunk runs on a laptop: alerts are complete but not real-time.

## Safety

The honeypot runs isolated from any personal network, cannot send mail, and relays no traffic. Malware was identified by **hash lookup only**; no samples were executed or uploaded. Attacker infrastructure in this README is defanged.

---

**Author:** Harsh Patel · [GitHub](https://github.com/harry7470) · [LinkedIn](https://www.linkedin.com/in/harsh-patel-21a14330a)
