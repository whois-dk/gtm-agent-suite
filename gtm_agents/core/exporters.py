"""Exporters for JSON, CSV, Markdown, executive HTML reports, HubSpot, and Clay."""

from __future__ import annotations

import csv
import html
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence


def export_json(data: Any, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")
    return path


def export_markdown(content: str, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def export_csv(rows: Sequence[dict[str, Any]], path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return path
    fieldnames = list(rows[0].keys())
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: _flatten_cell(row.get(k, "")) for k in fieldnames})
    return path


def _flatten_cell(val: Any) -> str:
    if isinstance(val, (list, tuple)):
        return " | ".join(str(x) for x in val)
    if isinstance(val, dict):
        return json.dumps(val)
    return str(val)


def build_hubspot_note_payload(deal_id: str, title: str, body_md: str) -> dict[str, Any]:
    """Generate a ready-to-POST HubSpot v3 CRM Notes API payload."""
    ts_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
    return {
        "endpoint": "POST https://api.hubapi.com/crm/v3/objects/notes",
        "properties": {
            "hs_timestamp": str(ts_ms),
            "hs_note_body": f"<h3>{html.escape(title)}</h3><pre>{html.escape(body_md)}</pre>",
        },
        "associations": [
            {
                "to": {"id": deal_id},
                "types": [{"associationCategory": "HUBSPOT_DEFINED", "associationTypeId": 214}],
            }
        ],
    }


def build_clay_webhook_payload(agent_name: str, records: list[dict[str, Any]]) -> dict[str, Any]:
    """Generate a Clay-compatible webhook batch payload for enrichment tables."""
    return {
        "source_agent": agent_name,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "record_count": len(records),
        "records": records,
    }


def export_html_report(
    title: str,
    subtitle: str,
    kpis: list[tuple[str, str]],
    sections: list[tuple[str, str]],
    path: Path,
) -> Path:
    """Render a clean, self-contained executive HTML brief."""
    kpi_html = "\n".join(
        f"""<div class="kpi">
            <div class="kpi-label">{html.escape(label)}</div>
            <div class="kpi-value">{html.escape(value)}</div>
        </div>"""
        for label, value in kpis
    )
    sec_html = "\n".join(
        f"""<section class="card">
            <h2>{html.escape(heading)}</h2>
            <div class="body">{body_html}</div>
        </section>"""
        for heading, body_html in sections
    )
    doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>{html.escape(title)}</title>
<style>
  :root {{
    --bg: #0b0f17;
    --surface: #121826;
    --border: #232d42;
    --text: #e6ecf5;
    --muted: #93a3bc;
    --accent: #38bdf8;
    --good: #34d399;
    --warn: #fbbf24;
    --risk: #f87171;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    padding: 32px 20px 64px;
    background: var(--bg);
    color: var(--text);
    font-family: -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", Roboto, sans-serif;
    line-height: 1.55;
  }}
  .wrap {{ max-width: 960px; margin: 0 auto; }}
  header {{ margin-bottom: 24px; border-bottom: 1px solid var(--border); padding-bottom: 18px; }}
  h1 {{ margin: 0 0 6px; font-size: 28px; letter-spacing: -0.02em; }}
  .subtitle {{ color: var(--muted); font-size: 14px; }}
  .kpis {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
    gap: 12px;
    margin: 20px 0 26px;
  }}
  .kpi {{
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 14px 16px;
  }}
  .kpi-label {{ font-size: 11px; text-transform: uppercase; letter-spacing: 0.06em; color: var(--muted); }}
  .kpi-value {{ font-size: 22px; font-weight: 700; margin-top: 4px; color: var(--accent); }}
  .card {{
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 20px 22px;
    margin-bottom: 16px;
  }}
  .card h2 {{ margin: 0 0 12px; font-size: 17px; color: #fff; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
  th, td {{ text-align: left; padding: 9px 10px; border-bottom: 1px solid var(--border); }}
  th {{ color: var(--muted); font-weight: 600; font-size: 11px; text-transform: uppercase; letter-spacing: 0.05em; }}
  pre {{
    white-space: pre-wrap;
    background: #0d1320;
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 14px;
    font-size: 13px;
    line-height: 1.5;
    color: #dbe7f7;
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  }}
  .pill {{
    display: inline-block;
    padding: 2px 8px;
    border-radius: 999px;
    font-size: 11px;
    font-weight: 600;
  }}
  .pill-risk {{ background: rgba(248,113,113,0.16); color: var(--risk); }}
  .pill-warn {{ background: rgba(251,191,36,0.16); color: var(--warn); }}
  .pill-good {{ background: rgba(52,211,153,0.16); color: var(--good); }}
</style>
</head>
<body>
  <div class="wrap">
    <header>
      <h1>{html.escape(title)}</h1>
      <div class="subtitle">{html.escape(subtitle)}</div>
    </header>
    <div class="kpis">{kpi_html}</div>
    {sec_html}
  </div>
</body>
</html>
"""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(doc, encoding="utf-8")
    return path
