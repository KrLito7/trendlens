"""Build a self-contained static demo bundle for GitHub Pages and HF Static Spaces."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.services.analyzer import rule_based_analysis
from app.services.github_sync import DEMO_REPOS


def build_static(out_dir: Path) -> None:
    static_src = ROOT / "app" / "static"
    if out_dir.exists():
        shutil.rmtree(out_dir)
    shutil.copytree(static_src, out_dir)

    items = []
    for raw in DEMO_REPOS:
        entry = dict(raw)
        entry["analysis"] = rule_based_analysis(entry)
        items.append(entry)

    demo_payload = {"items": items}
    (out_dir / "demo-data.json").write_text(
        json.dumps(demo_payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    html_path = out_dir / "index.html"
    html = html_path.read_text(encoding="utf-8")
    html = html.replace('href="/static/', 'href="./')
    html = html.replace('src="/static/', 'src="./')
    html = html.replace(
        '<script src="./app.js"></script>',
        '<script src="./static-demo.js"></script>\n  <script src="./app.js"></script>',
    )
    html_path.write_text(html, encoding="utf-8")
    (out_dir / ".nojekyll").write_text("", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build TrendLens static demo directory")
    parser.add_argument("--out", default="dist", help="Output directory path")
    args = parser.parse_args()
    out_path = Path(args.out)
    if not out_path.is_absolute():
        out_path = ROOT / out_path
    build_static(out_path)
    print(f"Built static TrendLens demo at {out_path}")


if __name__ == "__main__":
    main()
