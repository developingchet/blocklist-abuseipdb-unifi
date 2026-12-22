<p align="center">
  <img src=".github/logo.webp" width="208" alt="A stack of synchronized blocklists">
</p>

# blocklist-abuseipdb-unifi

[![Sync](https://github.com/developingchet/blocklist-abuseipdb-unifi/actions/workflows/sync.yml/badge.svg?branch=main)](https://github.com/developingchet/blocklist-abuseipdb-unifi/actions/workflows/sync.yml)
[![Socket](https://github.com/developingchet/blocklist-abuseipdb-unifi/actions/workflows/socket.yml/badge.svg?branch=main)](https://github.com/developingchet/blocklist-abuseipdb-unifi/actions/workflows/socket.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](CONTRIBUTING.md)
[![Code license: MIT](https://img.shields.io/badge/code_license-MIT-yellow.svg)](LICENSE)

An unofficial [borestad/blocklist-abuseipdb](https://github.com/borestad/blocklist-abuseipdb) mirror for UniFi. It is scheduled to check for updates **every hour** and publishes clean TXT/CSV feeds: one IPv4 address or CIDR per line, with **no headers, comments, or ASN annotations**.

**[Browse feeds and copy download URLs →](https://github.com/developingchet/blocklist-abuseipdb-unifi/tree/feeds)**

## UniFi setup

Requires a supported gateway running **UniFi OS 6.0.10+ and Network 11** with External Network Lists. See [Ubiquiti's release notes](https://community.ui.com/releases/UniFi-Network-Application-11-0-97/15662d06-8122-44e2-a1ba-af5d71b8a045).

1. Open the [feed directory](https://github.com/developingchet/blocklist-abuseipdb-unifi/tree/feeds) and choose **one time window**.
2. In **Settings → Networks → Network Lists → Create New**, choose **Type: IP**, **Source: Dynamic**. Create one list for **each UniFi part URL** in that window. Set refresh to **24 hours**.
3. Add those lists to your [firewall policies](https://help.ui.com/hc/en-us/articles/115003173168-Zone-Based-Firewalls-in-UniFi), then check imported counts and refresh status. Importing alone does **not** block traffic.

**Capacity:** This mirror splits feeds into parts of up to **100,000 entries**. That is the mirror's chunk size, not a verified gateway limit. Check your gateway's per-list and total capacity before importing; publishing a complete window does not guarantee it will fit. Ubiquiti describes external Network Lists in its [Network 11 overview](https://blog.ui.com/article/introducing-unifi-network-11), but that page does not specify numeric capacity limits. Choose one window; [borestad recommends 30 days or less](https://github.com/borestad/blocklist-abuseipdb#readme).

## Available feeds

All **10 windows** are published together on the first successful run:

`1d` · `3d` · `7d` · `14d` · `30d` · `60d` · `90d` · `120d` · `180d` · `365d`

| File | Contents |
| --- | --- |
| `abuseipdb-s100-<days>d.txt` | Complete window |
| `abuseipdb-s100-<days>d.csv` | Same entries, one column, no header |
| `abuseipdb-s100-<days>d-unifi-01.txt`, `-02.txt`, … | Parts of up to 100,000 entries each |

Parts are filled in order: `-01` holds the first 100,000 entries, `-02` the next 100,000, and so on. The last parts hold what is left, so **part `-02` can be very small**, down to a single entry. A published part URL keeps existing and is never empty when counts shrink; a window that must keep several parts then holds back one entry for each later part.

The feed directory lists every URL and count. **Subscribe to every part of your window, including new ones when it grows**. `manifest.json` records timestamps, hashes, and the upstream commit. Upstream's statistics-only `all` dataset is excluded.

## Host your own mirror

1. Confirm redistribution permission below, then put these files in a **public GitHub repository** with `main` as its default branch. Forks generate URLs for their own repository.
2. Enable Actions and allow the publishing job to [write repository contents](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#permissions). Allow workflow force updates to the generated `feeds` branch.
3. Create the `hourly-sync` environment with a 60-minute [wait timer](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments#wait-timer). It is a repository setting, so copying the files does not create it. With the GitHub CLI, signed in as a repository administrator, replace `OWNER/REPOSITORY` with yours:

   ```sh
   gh api -X PUT repos/OWNER/REPOSITORY/environments/hourly-sync -F wait_timer=60
   ```

   Without the timer, the hourly dispatch chain does not run and syncs depend on GitHub's schedule events.
4. Run **Actions → Sync AbuseIPDB feeds → Run workflow**. After it succeeds, open the `feeds` branch for download URLs.

No personal API key, server, containers, or third-party Python packages are needed.

## Updates

- **Every hour:** a dispatch chain, paced by the `hourly-sync` wait timer, starts the sync once an hour, because GitHub drops many scheduled events; the sync's own :23 and :53 schedule remains as a fallback. Each run checks upstream and downloads and publishes only a new revision. Unchanged runs preserve timestamps.
- **After each sync attempt, and separately at :08 and :38 each hour:** check public feed freshness. Data older than **3 hours** fails the check, and the separate check opens or updates a "Public mirror is overdue" issue. The next passing check closes it.
- A snapshot is refused as a whole if it lists an address that is not public unicast or a network broader than /16, or if a window lost more than half of its published entries or grew more than fivefold.
- Failed conversions preserve the last published feeds. Enable Actions failure notifications and inspect failed runs.

Times are UTC. [GitHub schedules can be delayed, dropped, or disabled](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule). UniFi refreshes separately; hourly mirroring does not change its polling interval. Parts may temporarily contain different revisions during a gateway refresh.

[Local commands, recovery, monitoring, and deployment checks](docs/OPERATIONS.md)

[Report a bug](https://github.com/developingchet/blocklist-abuseipdb-unifi/issues/new/choose) · [Support](SUPPORT.md) · [Contribute](CONTRIBUTING.md) · [Security disclosure](.github/SECURITY.md) · [Code of conduct](CODE_OF_CONDUCT.md)

## Support

Usage questions and setup help go to [SUPPORT.md](SUPPORT.md); bugs and feature
requests use the issue forms. Report vulnerabilities privately as [the security
policy](.github/SECURITY.md) describes. Upstream data errors belong to borestad
or AbuseIPDB, and gateway issues belong to Ubiquiti. Contributors can start with
[AGENTS.md](AGENTS.md).

## Credits and permission

Data comes from [borestad](https://github.com/borestad/blocklist-abuseipdb), [AbuseIPDB](https://www.abuseipdb.com/), [IPinfo](https://ipinfo.io/), and upstream's other sources. This project only converts formats; it adds no independent scoring or addresses and is not affiliated with those projects or Ubiquiti.

**Obtain authorization before publishing a public mirror.** Borestad does not declare a license; its permission to publish does not automatically cover redistribution. See [AbuseIPDB's terms](https://www.abuseipdb.com/legal) and [API documentation](https://docs.abuseipdb.com/).

The converter and project documentation are [MIT licensed](LICENSE). That license does not cover mirrored third-party data or grant redistribution rights to it.

### Data use and removal

The feeds are an unofficial, best-effort convenience copy of data that belongs to its upstream owners. By using them you accept the following:

- **No rights to the data are granted here.** Borestad declares no license for its lists, and no upstream permission to redistribute them has been obtained. Your use of the feed data is governed by the upstream sources' terms, including [AbuseIPDB's terms](https://www.abuseipdb.com/legal), and complying with them is your responsibility. Do not re-publish the feeds.
- **No warranty.** The feeds are provided "as is", without warranty of any kind, including accuracy, completeness, availability or fitness for a particular purpose. Blocklists can contain addresses that should not be blocked. You decide what your firewall blocks, and the maintainer is not liable for any loss, outage or blocked traffic that results from using them.
- **No guarantee of continuity.** Publication can stop, change or be removed at any time without notice.
- **Rights holders:** if you own or license the upstream data and object to this mirror, or want it changed or attributed differently, [open an issue](https://github.com/developingchet/blocklist-abuseipdb-unifi/issues/new/choose) or contact the maintainer through GitHub. The mirror will be changed or taken down promptly on request.
