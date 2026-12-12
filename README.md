# Sand Munk Fantsay
Starter website. No real data imported yet. Obtain league members' consent before publishing team names and scores from a private league.

1. Create a GitHub repository and upload these files including the hidden .github folder (use git or GitHub Desktop). A public repository supports free GitHub Pages; the sanitized data will also be public. Never commit credentials.
2. In a desktop browser log in to ESPN, open developer tools > Application (Chrome) > Cookies > ESPN domains. Find SWID and espn_s2. Copy their values privately into repository Settings > Secrets and variables > Actions > New repository secret, named ESPN_SWID and ESPN_S2 respectively. Keep braces on SWID. Never share them in chat. Use only your own authorized account.
3. Settings > Pages > Source > GitHub Actions. In Actions select Sync ESPN and publish > Run workflow. Check the run and the Pages URL. Hourly schedules are best effort, may be delayed or disabled after inactivity. Re-run manually after stat corrections.
4. If authentication fails, renew the secrets. Failed sync leaves prior data intact. API is unofficial and not verified against this private league. Check historical champions, owner mapping and matchup classification against ESPN before sharing. Current season champion is intentionally withheld until the following season is recognized. Co-owners are not merged. Team names are public, raw member IDs and cookies are not published. Drafts, trades, payouts and manual awards are not yet implemented.

Local preview: run `python -m http.server 8000 --directory site` and open http://localhost:8000. Python 3 standard library only. For a local import set ESPN_SWID and ESPN_S2 securely in your environment and run python sync.py from repository root.
