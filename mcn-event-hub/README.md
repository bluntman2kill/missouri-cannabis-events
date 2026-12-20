# Missouri Cannabis Network — Event Hub (starter project)

A dark, mobile-responsive Missouri cannabis event calendar, plus a scheduled public-event discovery script.

## What works now
- Calendar/list toggle, search, region/category/sector filters, details, and organizer links.
- Loads `data/events.json` at runtime; newly verified events appear without editing the embed.
- `discover.py` searches via an optional Brave Search API key, respects robots.txt, finds structured schema.org Event listings, filters for Missouri/cannabis, deduplicates, and adds new candidates to `data/review-queue.json`.
- GitHub Actions schedules morning discovery and commits updated JSON files.

**Important:** The public feed starts empty, not with fabricated events. New discoveries go to a review queue and are NOT automatically published. To publish a candidate, verify its original organizer listing, copy the entry from review-queue.json to events.json, set status to `verified`, commit. For truly automatic publication, add a stronger organizer-domain allowlist, ongoing cancellation checks and a trusted source integration; the included script deliberately errs on accuracy.

## Deploy
1. Create a GitHub repository and upload these project files, including the hidden `.github/workflows/update-events.yml` directory.
2. In repository **Settings → Secrets and variables → Actions**, add `BRAVE_SEARCH_API_KEY` from an active Brave Search API account. Search costs/rate limits vary. Without the key, the existing public feed is retained.
3. In **Settings → Pages**, configure deployment from your main branch, root `/`. After deployment the calendar has a URL like `https://YOUR-USERNAME.github.io/YOUR-REPO/`.
4. In GoDaddy Websites + Marketing editor, select your Events page → Add Section → HTML → Custom Code. Paste the snippet below, replacing the example URL with your GitHub Pages URL. Publish. The GoDaddy embedded section may have to be set tall enough for the full calendar.

```html
<iframe src="https://YOUR-USERNAME.github.io/YOUR-REPO/" title="Missouri Cannabis Events" loading="lazy" style="width:100%;height:1050px;border:0;border-radius:16px;display:block" referrerpolicy="no-referrer"></iframe>
```

5. Run **Actions → Update Missouri Event Feed → Run workflow** to test. Review the queue. Check the public event feed after approving a listing.

## Event schema
Public `data/events.json` format:
```json
{"updated_at":"2026-12-20T14:00:00Z","events":[{"id":"example-only","title":"Example Event — replace with verified real event","start":"2027-02-12T18:00:00-06:00","end":"","city":"Kansas City","state":"MO","venue":"","region":"Kansas City","category":"Community","sector":"Nonprofit","organizer":"","description":"","url":"https://EXAMPLE-REAL-ORGANIZER-LINK","status":"verified"}]}
```
The example is for documentation ONLY and is not included in the public feed.

## Production improvements before claiming comprehensive coverage
- Add organizer-submission form, human review dashboard, domain allowlist, source provenance, recurring event support, change/cancellation alerts, geocoding, event expiration, timezone normalization, and duplicate clustering across sources.
- Brave Search returns discovered web pages, not guaranteed complete event coverage. Many event pages do not expose structured Event data; adding platform APIs and curated source-specific adapters increases coverage.
- Follow site robots.txt, source terms, API quotas, and avoid pages that require login. Do not store personal attendee information.
- Scheduler runs at 13:19 UTC (7:19 a.m. CST / 8:19 a.m. CDT), and GitHub jobs may be delayed. For consistent 7:00 a.m. Central year-round, use a timezone-aware scheduler.
- The email address `events@missouricannabisnetwork.com` is a placeholder assumption; change to your real submissions inbox in index.html before publishing.
