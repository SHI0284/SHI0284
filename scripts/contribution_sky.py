"""Render a cinematic night sky from the GitHub contribution calendar."""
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

def get_calendar(username, token):
    query = """query($login: String!) {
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
        data=json.dumps({"query":query,"variables":{"login":username}}).encode(),
        headers={"Authorization":"Bearer "+token,"Content-Type":"application/json",
                 "User-Agent":"contribution-sky"})
    with urllib.request.urlopen(req, timeout=30) as response:
        result=json.load(response)
    if result.get("errors"):
        raise RuntimeError("GitHub GraphQL calendar query failed")
    return result["data"]["user"]["contributionsCollection"]["contributionCalendar"]

def render(calendar, mode):
    # Both GitHub themes use the same intentional dark, cinematic sky.
    days=[d for w in calendar["weeks"] for d in w["contributionDays"]] if calendar else []
    total=sum(d["contributionCount"] for d in days)
    active=sum(d["contributionCount"]>0 for d in days)
    maximum=max((d["contributionCount"] for d in days),default=1) or 1
    start=dt.date.fromisoformat(days[0]["date"]) if days else None
    end=dt.date.fromisoformat(days[-1]["date"]) if days else None
    stars=[]
    for d in days:
        count=d["contributionCount"]
        if not count:
            continue
        date=dt.date.fromisoformat(d["date"])
        rng=random.Random(date.toordinal())
        offset=(date-start).days
        x=45+870*offset/max(1,(end-start).days)
        y=rng.uniform(91,218)
        r=1.2+3.5*math.sqrt(count/maximum)
        stars.append((x,y,r,count,date))
    parts=[f'''<svg xmlns="http://www.w3.org/2000/svg" width="960" height="282" viewBox="0 0 960 282" role="img" aria-labelledby="title desc">
<title id="title">A year among the stars</title>
<desc id="desc">One luminous star represents one active day. Larger stars represent more GitHub contributions. Connections and spacecraft motion are illustrative.</desc>
<defs>
<clipPath id="frame"><rect width="960" height="282" rx="11"/></clipPath>
<linearGradient id="sky" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#050710"/><stop offset=".55" stop-color="#080b19"/><stop offset="1" stop-color="#11162c"/></linearGradient>
<radialGradient id="nebula"><stop stop-color="#7f78c6" stop-opacity=".23"/><stop offset=".45" stop-color="#55558b" stop-opacity=".12"/><stop offset="1" stop-color="#373b65" stop-opacity="0"/></radialGradient>
<radialGradient id="glow"><stop stop-color="#e3eaff" stop-opacity=".68"/><stop offset=".25" stop-color="#b4baff" stop-opacity=".26"/><stop offset="1" stop-color="#ac9df6" stop-opacity="0"/></radialGradient>
<linearGradient id="orbit" x1="0" x2="1"><stop stop-color="#a8afd6" stop-opacity="0"/><stop offset=".5" stop-color="#a8afd6" stop-opacity=".30"/><stop offset="1" stop-color="#a8afd6" stop-opacity="0"/></linearGradient>
<filter id="blur"><feGaussianBlur stdDeviation="10"/></filter>
<style>@media(prefers-reduced-motion:reduce){{.moving{{display:none}}}}</style>
</defs>
<g clip-path="url(#frame)">
<rect width="960" height="282" fill="url(#sky)"/>
<ellipse cx="520" cy="150" rx="435" ry="98" fill="url(#nebula)" transform="rotate(-14 520 150)" filter="url(#blur)"/>
<ellipse cx="830" cy="184" rx="230" ry="110" fill="url(#nebula)" opacity=".37"/>
<g font-family="Verdana,Arial,sans-serif">
<text x="32" y="36" fill="#e7eaf8" font-size="21" font-weight="400" letter-spacing="-.6">A year among the stars</text>
<text x="33" y="54" fill="#8290af" font-size="10.5" letter-spacing=".5">Each star is an active day.</text>
<text x="927" y="35" text-anchor="end" fill="#d9defa" font-size="14">{f'{total:,} contributions' if calendar else 'Awaiting sync'}</text>
<text x="927" y="54" text-anchor="end" fill="#8290af" font-size="10.5">{f'{active} active days' if calendar else 'First data refresh pending'}</text></g>
<path d="M-35 239 Q465 -10 995 156" fill="none" stroke="url(#orbit)" stroke-width=".8"/>
<path d="M-55 185 Q465 330 1010 68" stroke="url(#orbit)" fill="none" stroke-width=".7" stroke-dasharray="1 7"/>
''']
    # Constellation edges: link close points, avoiding an artificial time-series grid.
    for idx,(x,y,r,c,date) in enumerate(stars):
        nearby=[]
        for bx,by,br,bc,bdate in stars[idx+1:idx+7]:
            dist=math.hypot(bx-x,by-y)
            if (bdate-date).days<=19 and dist<63:
                nearby.append((dist,bx,by))
        if nearby:
            dist,bx,by=min(nearby)
            parts.append(f'<path d="M{x:.2f} {y:.2f}L{bx:.2f} {by:.2f}" fill="none" stroke="#a7b3df" stroke-width=".65" opacity=".22"/>')
    for x,y,r,count,date in stars:
        color="#e7efff" if count>=maximum*.35 else ("#b8c3ef" if count>=3 else "#9da8d9")
        parts.append(f'<g><title>{html.escape(date.isoformat())}: {count} contributions</title><circle cx="{x:.2f}" cy="{y:.2f}" r="{r*3.6:.2f}" fill="url(#glow)"/><circle cx="{x:.2f}" cy="{y:.2f}" r="{r*.82:.2f}" fill="{color}"/>')
        if count>=maximum*.48 and count>=3:
            parts.append(f'<path d="M{x-r*2.4:.2f} {y:.2f}h{r*4.8:.2f}M{x:.2f} {y-r*2.4:.2f}v{r*4.8:.2f}" stroke="#dde7ff" stroke-width=".7" opacity=".6"/><circle cx="{x:.2f}" cy="{y:.2f}" r="{r*.36:.2f}" fill="#fff"/>')
        parts.append('</g>')
    if not stars:
        parts.append(f'<text x="480" y="145" text-anchor="middle" fill="#929fbf" font-family="Verdana,Arial,sans-serif" font-size="13">{"No active days in this period" if calendar else "The constellation will appear after the first sync"}</text>')
    parts.append(f'''<g class="moving">
<animateMotion path="M-45 236 Q460 -10 1005 154" dur="23s" repeatCount="indefinite" rotate="auto"/>
<path d="M-35 0H-5" stroke="#a8b6ef" stroke-width=".7" opacity=".5"/><circle r="9" fill="url(#glow)"/>
<g fill="#b9c7eb" stroke="#d1d8ee" stroke-width=".65">
<rect x="-3.5" y="-3" width="7" height="6" rx="1"/><rect x="-12.5" y="-3.5" width="7.5" height="7" rx=".6" fill="#394666"/><rect x="5" y="-3.5" width="7.5" height="7" rx=".6" fill="#394666"/>
<path d="M-9-3.5v7M9-3.5v7M-5 0h1.5m7 0H5" fill="none"/>
</g></g>
<path d="M32 245H928" stroke="#7581a5" stroke-opacity=".18" stroke-width=".7"/>
<g fill="#8793b1" font-family="Verdana,Arial,sans-serif" font-size="9.5" letter-spacing=".6">
<text x="32" y="263">{start.strftime('%b %Y') if start else 'GITHUB ACTIVITY'}</text>
<text x="480" y="263" text-anchor="middle">GITHUB ACTIVITY</text>
<text x="928" y="263" text-anchor="end">{end.strftime('%b %Y') if end else 'AWAITING SYNC'}</text></g>
</g></svg>''')
    svg='\n'.join(parts)
    ET.fromstring(svg)
    return svg

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--placeholder",action="store_true")
    parser.add_argument("--output",default="assets")
    args=parser.parse_args()
    calendar=None if args.placeholder else get_calendar(os.environ["GITHUB_USER"],os.environ["GITHUB_TOKEN"])
    target=Path(args.output)
    target.mkdir(parents=True,exist_ok=True)
    for mode in ("dark","light"):
        (target/f"orbital-telemetry-{mode}.svg").write_text(render(calendar,mode),encoding="utf-8")

if __name__=="__main__":
    main()
