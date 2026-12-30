
#!/usr/bin/env python3
"""Count GLB 3D model files across all owned GitHub repositories."""

import os
import json
import html
import time
import urllib.parse
import urllib.request
import urllib.error
from pathlib import Path

USERNAME = os.environ.get("GITHUB_USERNAME", "Mohak-Mittal")
TOKEN = os.environ.get("LANGUAGE_SCAN_TOKEN", "").strip()
OUTPUT = Path("all_languages.svg")

API = "https://api.github.com"
PER_PAGE = 100


def api_get(path):
    url = API + path
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {TOKEN}",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "GitHub-3D-Model-Counter"
        }
    )

    for attempt in range(4):
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return json.loads(response.read().decode())

        except urllib.error.HTTPError as error:
            if error.code in (403, 429, 500, 502, 503, 504) and attempt < 3:
                wait = 10 * (attempt + 1)
                print(f"GitHub API error {error.code}. Retrying in {wait}s...")
                time.sleep(wait)
            else:
                raise RuntimeError(
                    f"GitHub API error {error.code}: "
                    f"{error.read().decode(errors='replace')[:300]}"
                )

    raise RuntimeError("GitHub API request failed after retries.")


def get_repositories():
    repositories = []
    page = 1

    while True:
        params = urllib.parse.urlencode({
            "visibility": "all",
            "affiliation": "owner",
            "per_page": PER_PAGE,
            "page": page,
            "sort": "full_name"
        })

        batch = api_get("/user/repos?" + params)

        if not batch:
            break

        repositories.extend(batch)

        print(f"Repository page {page}: {len(batch)} repositories")

        if len(batch) < PER_PAGE:
            break

        page += 1

    return repositories


def count_glb_files(owner, repo, branch):
    """Count GLB files, including files in large repository trees."""

    base = (
        f"/repos/{urllib.parse.quote(owner)}/"
        f"{urllib.parse.quote(repo)}/git/trees/"
    )

    encoded_branch = urllib.parse.quote(branch, safe="")

    result = api_get(base + encoded_branch + "?recursive=1")

    # Normal repositories: one recursive tree request.
    if not result.get("truncated"):
        return sum(
            1 for item in result.get("tree", [])
            if item.get("type") == "blob"
            and item.get("path", "").lower().endswith(".glb")
        )

    # Large repositories: traverse directory trees individually.
    print(f"Large repository detected: {owner}/{repo}")

    branch_info = api_get(
        f"/repos/{urllib.parse.quote(owner)}/"
        f"{urllib.parse.quote(repo)}/branches/{encoded_branch}"
    )

    root_sha = branch_info["commit"]["commit"]["tree"]["sha"]

    pending = [root_sha]
    visited = set()
    total = 0

    while pending:
        sha = pending.pop()

        if sha in visited:
            continue

        visited.add(sha)

        tree = api_get(base + urllib.parse.quote(sha, safe=""))

        if tree.get("truncated"):
            raise RuntimeError("A directory tree was truncated by GitHub.")

        for item in tree.get("tree", []):
            if item["type"] == "blob":
                if item["path"].lower().endswith(".glb"):
                    total += 1

            elif item["type"] == "tree":
                pending.append(item["sha"])

    return total


def make_svg(results, scanned, total_repos, failed):
    total_models = sum(results.values())

    entries = sorted(
        [(name, count) for name, count in results.items() if count > 0],
        key=lambda x: (-x[1], x[0].lower())
    )

    width = 900
    pad = 40
    inner = width - pad * 2

    rows = max(1, (len(entries) + 1) // 2)
    row_height = 52
    list_top = 190
    height = max(350, list_top + rows * row_height + 56)

    font = "Segoe UI,Helvetica,Arial,sans-serif"
    mono = "Consolas,'Courier New',monospace"

    subtitle = (
        f"{len(entries)} REPOSITORIES WITH GLB FILES"
        f"  //  {scanned}/{total_repos} REPOSITORIES"
    )

    colors = [
        "#6289b5", "#517bab", "#6b8fb9",
        "#4a719d", "#7597be", "#537eae"
    ]

    def get_color(name):
        index = sum(
            (i + 1) * ord(char)
            for i, char in enumerate(name)
        ) % len(colors)

        return colors[index]

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">',

        '<defs>',
        '<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">',
        '<stop offset="0" stop-color="#0f1318"/>',
        '<stop offset="1" stop-color="#171e25"/>',
        '</linearGradient>',

        '<linearGradient id="accent">',
        '<stop offset="0" stop-color="#527cad"/>',
        '<stop offset="1" stop-color="#5881b0"/>',
        '</linearGradient>',

        f'<clipPath id="barclip">'
        f'<rect x="{pad}" y="118" width="{inner}" height="16" rx="8"/>'
        '</clipPath>',

        '<filter id="glow">',
        '<feGaussianBlur stdDeviation="2.5" result="b"/>',
        '<feMerge><feMergeNode in="b"/>'
        '<feMergeNode in="SourceGraphic"/></feMerge>',
        '</filter>',
        '</defs>',

        f'<rect width="{width}" height="{height}" '
        'rx="20" fill="url(#bg)"/>',

        f'<rect x="0.5" y="0.5" width="{width-1}" '
        f'height="{height-1}" rx="20" '
        'fill="none" stroke="#42648c"/>',
    ]

    # Decorative corner brackets.
    for x, y, dx, dy in [
        (14, 14, 1, 1),
        (width-14, 14, -1, 1),
        (14, height-14, 1, -1),
        (width-14, height-14, -1, -1)
    ]:
        svg.append(
            f'<path d="M{x} {y+dy*22} L{x} {y} '
            f'L{x+dx*22} {y}" fill="none" '
            'stroke="#527cad" stroke-opacity="0.55" '
            'stroke-width="2"/>'
        )

    # Header.
    svg += [
        f'<text x="{pad}" y="66" fill="#e6edf3" '
        f'font-family="{font}" font-size="28" '
        'font-weight="800" letter-spacing="2">'
        'ALL REPOSITORY 3D MODELS</text>',

        f'<text x="{pad}" y="92" fill="#658bb7" '
        f'font-family="{mono}" font-size="13" '
        f'letter-spacing="1.5">{html.escape(subtitle)}</text>',

        f'<rect x="{pad}" y="104" width="64" height="3" '
        'rx="2" fill="url(#accent)"/>',

        f'<text x="{width-pad}" y="62" text-anchor="end" '
        f'fill="#e6edf3" font-family="{font}" '
        f'font-size="26" font-weight="800">'
        f'{total_models:,}</text>',

        f'<text x="{width-pad}" y="84" text-anchor="end" '
        f'fill="#658bb7" font-family="{mono}" '
        'font-size="11" letter-spacing="1.5">'
        'TOTAL 3D MODELS</text>',

        f'<rect x="{pad}" y="118" width="{inner}" '
        'height="16" rx="8" fill="#1e2630"/>'
    ]

    # Overview bar.
    if total_models:
        svg.append(
            '<g clip-path="url(#barclip)" filter="url(#glow)">'
        )

        x = float(pad)

        for name, count in entries:
            bar_width = inner * count / total_models

            svg.append(
                f'<rect x="{x:.2f}" y="118" '
                f'width="{bar_width:.2f}" height="16" '
                f'fill="{get_color(name)}"/>'
            )

            x += bar_width

        svg.append('</g>')

        # Repository breakdown.
        col_gap = 40
        col_width = (inner - col_gap) // 2

        for i, (name, count) in enumerate(entries):
            col = i // rows
            row = i % rows

            x = pad + col * (col_width + col_gap)
            y = list_top + row * row_height

            percentage = count / total_models * 100
            color = get_color(name)

            label = html.escape(
                name if len(name) <= 24 else name[:21] + "..."
            )

            fill_width = max(col_width * percentage / 100, 3)

            svg += [
                f'<circle cx="{x+6}" cy="{y-5}" r="5" '
                f'fill="{color}" filter="url(#glow)"/>',

                f'<text x="{x+20}" y="{y}" fill="#f4f6f8" '
                f'font-family="{font}" font-size="16" '
                f'font-weight="600">{label}</text>',

                f'<text x="{x+col_width}" y="{y}" '
                'text-anchor="end" fill="#d8dee4" '
                f'font-family="{mono}" font-size="15" '
                f'font-weight="700">{count:,} '
                f'({percentage:.1f}%)</text>',

                f'<rect x="{x}" y="{y+12}" '
                f'width="{col_width}" height="6" '
                'rx="3" fill="#1e2630"/>',

                f'<rect x="{x}" y="{y+12}" '
                f'width="{fill_width:.2f}" height="6" '
                f'rx="3" fill="{color}"/>'
            ]

    else:
        svg.append(
            f'<text x="{pad}" y="{list_top+20}" '
            'fill="#d5dbe2" font-family="{font}" '
            'font-size="16">No GLB files found.</text>'
        )

    status = (
        "COMPLETE SCAN" if not failed
        else f"{len(failed)} REPOSITORIES FAILED"
    )

    svg.append(
        f'<text x="{width-pad}" y="{height-24}" '
        'text-anchor="end" fill="#4e77a6" '
        f'font-family="{mono}" font-size="11" '
        'letter-spacing="1">'
        f'SOURCE: GITHUB REPOSITORY SCAN // {status} '
        '// AUTO-UPDATED DAILY</text>'
    )

    svg.append('</svg>')

    return "\n".join(svg)


def main():
    if not TOKEN:
        raise RuntimeError(
            "Missing LANGUAGE_SCAN_TOKEN GitHub secret."
        )

    print(f"Authenticating as {USERNAME}...")

    user = api_get("/user")

    if user.get("login", "").lower() != USERNAME.lower():
        raise RuntimeError(
            "GitHub token belongs to a different account."
        )

    repos = get_repositories()

    if not repos:
        raise RuntimeError("No repositories found.")

    results = {}
    failed = []
    scanned = 0

    print(f"Found {len(repos)} owned repositories.")
    print("Starting GLB model scan...\n")

    for repo_data in repos:
        full_name = repo_data["full_name"]
        owner, repo_name = full_name.split("/", 1)
        branch = repo_data.get("default_branch")

        try:
            if not branch:
                count = 0
            else:
                count = count_glb_files(
                    owner, repo_name, branch
                )

            results[full_name] = count
            scanned += 1

            visibility = (
                "PRIVATE" if repo_data.get("private")
                else "PUBLIC"
            )

            print(
                f"[{visibility}] {full_name}: "
                f"{count} GLB models"
            )

        except Exception as error:
            failed.append(full_name)
            print(f"ERROR: {full_name}: {error}")

    if scanned == 0:
        raise RuntimeError(
            "No repositories scanned successfully."
        )

    svg_content = make_svg(
        results,
        scanned,
        len(repos),
        failed
    )

    OUTPUT.write_text(
        svg_content,
        encoding="utf-8"
    )

    total = sum(results.values())

    print("\n================================")
    print("GLB MODEL SCAN COMPLETE")
    print("================================")
    print(f"Total 3D models: {total:,}")
    print(f"Repositories scanned: {scanned}/{len(repos)}")
    print(f"Failed repositories: {len(failed)}")
    print(f"SVG generated: {OUTPUT}")
    print("================================")


if __name__ == "__main__":
    main()
