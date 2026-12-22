"""Render a themed contribution sky from GitHub's contribution calendar."""
import argparse
import datetime as dt
import html
import json
import math
import os
from pathlib import Path
import random
import urllib.request
import xml.etree.ElementTree as ET

PALETTES = {
    "dark": ("#0D1426", "#171F36", "#E3E9FA", "#9DAAC9", "#ADB4F1", "#54618C"),
    "light": ("#F2F4FA", "#E2E7F4", "#273151", "#576481", "#5A5B89", "#A5AFD1"),
}

def get_calendar(username, token):
    query = """
    query($login: String!) {
      user(login: $login) {
        contributionsCollection {
          contributionCalendar {
            totalContributions
            weeks { contributionDays { date contributionCount } }
          }
        }
      }
    }"""
    req = urllib.request.Request("https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": {"login": username}}).encode(),
        headers={"Authorization": "Bearer " + token, "Content-Type": "application/json",
                 "User-Agent": "contribution-sky"})
    with urllib.request.urlopen(req, timeout=30) as response:
        result = json.load(response)
    if result.get("errors"):
        raise RuntimeError("GitHub GraphQL calendar query failed")
    return result["data"]["user"]["contributionsCollection"]["contributionCalendar"]

def render(calendar, mode):
    bg, panel, ink, muted, accent, line = PALETTES[mode]
    weeks = calendar["weeks"] if calendar else []
    days = [d for w in weeks for d in w["contributionDays"]]
    total = sum(d["contributionCount"] for d in days)
    active = sum(d["contributionCount"] > 0 for d in days)
    most = max((d["contributionCount"] for d in days), default=1) or 1
    rng = random.Random(284)
    stars = []
    date_start = dt.date.fromisoformat(days[0]["date"]) if days else None
    date_end = dt.date.fromisoformat(days[-1]["date"]) if days else None
    for idx, day in enumerate(days):
        count = day["contributionCount"]
        date = dt.date.fromisoformat(day["date"])
        offset = (date-date_start).days
        # Horizontal position is chronological. Vertical jitter is decorative.
        x = 45 + 870 * offset / max(1, (date_end-date_start).days)
        y = 112 + (offset % 7)*22 + rng.uniform(-10,10)
        if count:
            radius = 1.6 + 4.8 * math.sqrt(count/most)
            stars.append((x,y,radius,count,date.isoformat()))
    parts = [f'''<svg xmlns="http://www.w3.org/2000/svg" width="960" height="350" viewBox="0 0 960 350" role="img" aria-labelledby="title desc">
    <title id="title">Contribution constellation</title>
    <desc id="desc">{'GitHub contributions as a night sky. Each star is an active contribution day, and brighter larger stars indicate more activity.' if calendar else 'A contribution constellation awaiting first synchronization.'} Satellite motion is illustrative.</desc>
    <defs>
      <radialGradient id="sky"><stop stop-color="{panel}"/><stop offset="1" stop-color="{bg}"/></radialGradient>
      <radialGradient id="halo"><stop stop-color="{accent}" stop-opacity=".32"/><stop offset="1" stop-color="{accent}" stop-opacity="0"/></radialGradient>
      <style>@media(prefers-reduced-motion:reduce) {{ .moving {{ display:none }} }}</style>
    </defs>
    <rect x="1" y="1" width="958" height="348" rx="18" fill="url(#sky)" stroke="{line}"/>
    <g font-family="Verdana,Arial,sans-serif"><text x="27" y="39" fill="{ink}" font-size="23" font-weight="700">Contribution constellation</text>
    <text x="28" y="60" fill="{muted}" font-size="12">Every active day is a star. Star size reflects contributions.</text>
    <text x="933" y="38" text-anchor="end" fill="{accent}" font-size="15" font-weight="700">{f'{total:,} contributions' if calendar else 'Awaiting sync'}</text>
    <text x="933" y="60" text-anchor="end" fill="{muted}" font-size="12">{f'{active} active days' if calendar else 'GitHub Actions will populate this sky'}</text></g>
    <g class="moving" fill="none" opacity=".22">
      <path d="M30 117 C162 34 277 189 399 111 S671 32 933 143" stroke="{accent}" stroke-width="30" stroke-opacity=".20">
        <animate attributeName="d" dur="14s" repeatCount="indefinite" values="M30 117 C162 34 277 189 399 111 S671 32 933 143;M30 152 C162 199 277 65 399 142 S671 198 933 115;M30 117 C162 34 277 189 399 111 S671 32 933 143"/>
      </path>
      <path d="M30 117 C162 34 277 189 399 111 S671 32 933 143" stroke="{accent}" stroke-width="3" stroke-opacity=".65">
        <animate attributeName="d" dur="14s" repeatCount="indefinite" values="M30 117 C162 34 277 189 399 111 S671 32 933 143;M30 152 C162 199 277 65 399 142 S671 198 933 115;M30 117 C162 34 277 189 399 111 S671 32 933 143"/>
      </path>
      <animate attributeName="opacity" values=".16;.38;.16" dur="14s" repeatCount="indefinite"/>
    </g>
    <path d="M28 76H932M28 292H932" fill="none" stroke="{line}" opacity=".65"/>
    <path d="M28 264 Q395 35 932 129" fill="none" stroke="{accent}" stroke-dasharray="3 8" opacity=".34"/>
    <path d="M28 178 Q400 300 932 95" fill="none" stroke="{line}" stroke-dasharray="2 9" opacity=".38"/>
    ''']
    if stars:
        # Join nearby consecutive active days into subtle constellation segments.
        for a,b in zip(stars, stars[1:]):
            x,y,_,_,_=a
            bx,by,_,_,_=b
            if 0 < bx-x < 22 and abs(by-y)<57:
                parts.append(f'<path d="M{x:.2f} {y:.2f} L{bx:.2f} {by:.2f}" stroke="{line}" stroke-width="0.8" opacity=".46" fill="none"/>')
        for x,y,r,c,date in stars:
            parts.append(f'<g><title>{html.escape(date)}: {c} contributions</title><circle cx="{x:.2f}" cy="{y:.2f}" r="{r*2.3:.2f}" fill="url(#halo)"/><circle cx="{x:.2f}" cy="{y:.2f}" r="{r:.2f}" fill="{accent}" opacity=".95"/>')
            if c >= most*0.6 and c>=3:
                parts.append(f'<path d="M{x-r*1.7:.2f} {y:.2f}h{r*3.4:.2f}M{x:.2f} {y-r*1.7:.2f}v{r*3.4:.2f}" stroke="{accent}" stroke-width=".8" opacity=".75"/>')
            parts.append('</g>')
    else:
        parts.append(f'<text x="480" y="190" text-anchor="middle" fill="{muted}" font-family="Verdana,Arial,sans-serif" font-size="14">{"No active days in this calendar" if calendar else "First data refresh pending"}</text>')
    # Motion is a decorative spacecraft pass, not a live orbit or tracking claim.
    parts.append(f'''<g class="moving">
      <animateMotion path="M28 264 Q395 35 932 129" dur="16s" repeatCount="indefinite" rotate="auto"/>
      <g stroke="{accent}" stroke-width="1.2" fill="none">
        <path d="M-3 12 L-38 73 Q0 91 38 73 Z" fill="{accent}" fill-opacity=".07" stroke-opacity=".23"/>
        <rect x="-8" y="-5" width="16" height="10" rx="2" fill="{accent}"/>
        <rect x="-30" y="-6" width="19" height="12" rx="1" fill="{panel}"/>
        <rect x="11" y="-6" width="19" height="12" rx="1" fill="{panel}"/>
        <path d="M-24-6v12m7-12v12m34-12v12m7-12v12M-30 0h19m22 0h19M-11 0h3m16 0h3"/>
      </g></g>
    <g font-family="monospace" font-size="12" fill="{muted}">
    <text x="28" y="315">{date_start.isoformat() if date_start else 'GITHUB CONTRIBUTION DATA'}</text>
    <text x="932" y="315" text-anchor="end">{date_end.isoformat() if date_end else 'AWAITING FIRST SYNC'}</text>
    <text x="28" y="334" font-size="10">Schematic spacecraft pass · one star per active day</text>
    <text x="932" y="334" font-size="10" text-anchor="end">SHI0284 / DEVELOPMENT TELEMETRY</text></g>
    </svg>''')
    svg = "\n".join(parts)
    ET.fromstring(svg)
    return svg

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--placeholder", action="store_true")
    parser.add_argument("--output", default="assets")
    args = parser.parse_args()
    calendar = None if args.placeholder else get_calendar(os.environ["GITHUB_USER"], os.environ["GITHUB_TOKEN"])
    target = Path(args.output)
    target.mkdir(parents=True, exist_ok=True)
    for mode in PALETTES:
        (target / f"orbital-telemetry-{mode}.svg").write_text(render(calendar, mode), encoding="utf-8")

if __name__ == "__main__":
    main()
