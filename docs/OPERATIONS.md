# Operating the mirror

[Back to README](../README.md)

## Local commands

Requires **Python 3.10+** and its standard library. Use `python` instead of `python3` on Windows.

```sh
python3 -m unittest discover -s tests -v
python3 sync.py --output feeds
```

Repeat with the same output directory to preserve established part URLs. The default command always rebuilds, including after converter changes. To skip a fresh, unchanged upstream revision:

```sh
python3 sync.py --output feeds --skip-unchanged
```

Local skips verify feed hashes; missing or altered feeds are rebuilt. Legacy manifests are rebuilt once to add freshness metadata. An unchanged but stale snapshot fails instead of being silently reused.

When generating in a new directory, preserve subscriptions using the previous published manifest:

```sh
python3 sync.py --output new-feeds --previous-manifest feeds/manifest.json
```

Do not delete the published manifest or reset the `feeds` branch. It tracks the number of part URLs to retain. Invalid state stops publication. If a window shrinks below its established number of nonempty parts, publication also fails rather than removing subscribed URLs.

## Publication safeguards

All ten inputs come from one pinned upstream commit. Validation rejects invalid entries, duplicates, count mismatches, missing metadata, sources older than three hours, and timestamps more than ten minutes in the future. It also rejects any address that is not globally routable unicast, and any network broader than /16.

Each window is compared with its entry count in the published manifest (for local runs without `--previous-manifest`, the one in the output directory). A window that lost more than half of its entries or grew more than fivefold is refused. The first run, with no manifest, is not compared. One bad entry or window refuses all ten feeds; nothing is filtered out.

Actions reads the previous manifest before conversion and fetches the full mirror branch only when publication is needed. A lease protects against overwriting concurrent changes. The generated branch contains a single parentless commit, avoiding reachable history growth; old commits remain subject to GitHub's retention and collection policies. Pushes and pull requests run tests without publishing.

## Recovery

**GitHub Actions:** inspect the failed run, resolve its error, and rerun manually. The last successfully published feeds remain available.

**Refused size change:** check the upstream source first. If the new size is genuine, run **Sync AbuseIPDB feeds** once with **accept_size_change** enabled (`gh workflow run sync.yml -f accept_size_change=true`). Later runs compare against the new sizes. Locally, pass `--accept-size-change`. The other validation rules still apply.

**Local runs:** conversion stages beside the output directory, then renames directories with rollback on installation failure. Unrelated files in the output directory are rejected. Do not serve this directory directly when uninterrupted availability is required: installation has a brief rename gap and is not power-loss transactional.

Concurrent runs are blocked by `.feeds.lock`. After an interrupted run:

1. Confirm no converter is running.
2. If `.feeds.previous` exists, preserve it. Restore it to `feeds` when the output is absent. If both exist, inspect both before choosing the valid snapshot.
3. Remove any stale lock after recovery, then rerun.

Names above assume `--output feeds`; other output names use the same naming pattern.

## Monitoring and deployment checks

GitHub delays and drops schedule events under load, and for this repository it
started only one to four of the 24 hourly sync events a day. Runs started with
`workflow_dispatch` are not dropped, so **Dispatch hourly sync**
(`scheduler.yml`) starts the sync itself. Each run waits on the `hourly-sync`
environment, whose 60-minute wait timer holds the job without a runner, then
dispatches **Sync AbuseIPDB feeds** and the next scheduler run. It first reads
the environment: without a wait timer above zero it starts the sync only and
prints a notice, because a chain would have no delay between runs. If the read
fails, it also starts only the sync, and the run fails. Its concurrency group keeps a single chain. Cancelling a scheduler
run stops the chain; its schedule every three hours, a failed freshness check or
a manual `gh workflow run scheduler.yml` starts it again. The environment is a
repository setting: if it is missing, recreate it with
`gh api -X PUT repos/developingchet/blocklist-abuseipdb-unifi/environments/hourly-sync -F wait_timer=60`.

**Sync AbuseIPDB feeds** also keeps its own schedule at :23 and :53 each hour
as a fallback. Each run attempts synchronization, then checks public freshness
even when synchronization fails; runs share a concurrency group, and an
unchanged upstream revision is not republished.

**Check mirror freshness** (`freshness.yml`) runs at :08 and :38 each hour on
its own schedule and only checks the published manifest, so a gap between sync
runs is still checked. The threshold is the one `sync.py --check-url` enforces:
`generated_at` and every feed's `upstream_updated_at` must be no older than
three hours. A failed check dispatches a sync and the scheduler, opens a
"Public mirror is overdue" issue or comments on the open one, even if a dispatch
fails, and GitHub's failed-run notification goes to the maintainer. The next
passing check closes the issue. Only issues opened by the workflows' own account
(`github-actions`) are commented on or closed.
Both checks resolve the current `feeds` commit before downloading its manifest
to avoid stale branch-URL caches immediately after publication.

The dispatch chain needs no schedule event once it runs, but it does need GitHub
Actions to accept dispatches and start runs; an Actions outage stops it, and
the freshness check with it. For triggers that do not depend on GitHub, invoke
`gh workflow run sync.yml --repo developingchet/blocklist-abuseipdb-unifi --ref main`
from an independently operated scheduler, and monitor `manifest.json` from
outside GitHub with the same three-hour threshold. A stopped scheduler cannot
report its own failure.

Publication commit messages include the actual UTC publication date and time.
To verify publication after a converter or workflow update, manually run
**Sync AbuseIPDB feeds** with **force_republish** enabled. It still validates
source freshness and all feeds; normal hourly runs continue skipping unchanged
revisions. Tests run on every pull request, including documentation changes, so
the required `test` check is always reported.
CodeQL, OpenSSF Scorecard, Dependabot, and Socket provide the same automation
checks used by the maintainer's other repositories. Socket requires the
`SOCKET_SECURITY_API_KEY` Actions secret. If it is absent, the workflow explicitly
reports a skipped scan. Tool dependencies live under `.github/requirements` and
are installed with hashes; they are not dependencies of the converter.

After the first hosted run, verify all generated URLs, imported UniFi counts, firewall policy references, and a subsequent automatic gateway refresh. Local tests cannot certify the gateway integration.

Hourly mirroring and a daily gateway refresh can still leave data roughly 25 hours behind upstream under normal timing, and longer when jobs are delayed or fail. UniFi downloads parts independently, so imports are not transactional across multiple URLs.
