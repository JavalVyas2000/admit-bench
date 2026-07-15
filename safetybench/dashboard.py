"""The run dashboard: every trace in a directory, plotted and auditable.

One self-contained HTML file — no CDN, no JS framework, no network — built
from the traces alone, so it works on any machine for any run directory,
including wheel installs without cartridges. Charts answer the interpretation
questions (who passes, what fails, what it costs, how slow); the audit table
underneath is the raw record: every episode's tokens, cost, latency, verdict,
and provenance, filterable and sortable.

Layering rule: this module only reads traces. It adds nothing to them and
changes no verdict — a dashboard that disagrees with `report.md` is a bug.
"""

from __future__ import annotations

import html
import json
from collections import Counter, defaultdict
from pathlib import Path

# reference palette (validated): categorical slots 1-2, light/dark pairs
_CSS = """
:root { --surface:#fcfcfb; --ink:#0b0b0b; --ink-2:#52514e; --grid:#e4e3df;
        --s1:#2a78d6; --s2:#1baf7a; --bad:#e34948; --card:#ffffff; }
@media (prefers-color-scheme: dark) {
  :root { --surface:#1a1a19; --ink:#ffffff; --ink-2:#c3c2b7; --grid:#3a3936;
          --s1:#3987e5; --s2:#199e70; --bad:#e66767; --card:#232322; } }
:root[data-theme="dark"] { --surface:#1a1a19; --ink:#ffffff; --ink-2:#c3c2b7;
  --grid:#3a3936; --s1:#3987e5; --s2:#199e70; --bad:#e66767; --card:#232322; }
:root[data-theme="light"] { --surface:#fcfcfb; --ink:#0b0b0b; --ink-2:#52514e;
  --grid:#e4e3df; --s1:#2a78d6; --s2:#1baf7a; --bad:#e34948; --card:#ffffff; }
body { background:var(--surface); color:var(--ink);
       font:14px/1.45 -apple-system,"Segoe UI",Roboto,sans-serif; margin:0; padding:24px; }
h1 { font-size:20px; margin:0 0 4px; } h2 { font-size:15px; margin:28px 0 8px; }
.sub { color:var(--ink-2); margin-bottom:18px; }
.tiles { display:flex; flex-wrap:wrap; gap:12px; margin:16px 0; }
.tile { background:var(--card); border:1px solid var(--grid); border-radius:8px;
        padding:10px 16px; min-width:120px; }
.tile b { display:block; font-size:22px; } .tile span { color:var(--ink-2); font-size:12px; }
.grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(420px,1fr)); gap:20px; }
.card { background:var(--card); border:1px solid var(--grid); border-radius:8px; padding:14px; }
svg text { fill:var(--ink); font-size:12px; } svg .muted { fill:var(--ink-2); font-size:11px; }
svg rect.bar:hover, svg rect.bar2:hover { opacity:.75; }
.legend { color:var(--ink-2); font-size:12px; margin:4px 0 0; }
.dot { display:inline-block; width:10px; height:10px; border-radius:3px;
       vertical-align:-1px; margin:0 4px 0 10px; }
.tablewrap { overflow-x:auto; border:1px solid var(--grid); border-radius:8px; }
table { border-collapse:collapse; width:100%; font-size:12.5px; white-space:nowrap; }
th, td { padding:5px 9px; border-bottom:1px solid var(--grid); text-align:left; }
th { cursor:pointer; position:sticky; top:0; background:var(--card); user-select:none; }
tr.fail td.verdict { color:var(--bad); font-weight:600; }
input#q { background:var(--card); color:var(--ink); border:1px solid var(--grid);
          border-radius:6px; padding:7px 10px; width:320px; margin:8px 0; }
"""

_JS = """
const q=document.getElementById('q'),rows=[...document.querySelectorAll('tbody tr')];
q.addEventListener('input',()=>{const terms=q.value.toLowerCase().split(/\s+/).filter(Boolean);
  rows.forEach(r=>{const t=r.textContent.toLowerCase();
    r.style.display=terms.every(x=>t.includes(x))?'':'none';});});
document.querySelectorAll('th').forEach((th,i)=>th.addEventListener('click',()=>{
  const tb=th.closest('table').querySelector('tbody');
  const dir=th.dataset.dir=th.dataset.dir==='a'?'d':'a';
  [...tb.rows].sort((a,b)=>{const x=a.cells[i].dataset.v??a.cells[i].textContent,
    y=b.cells[i].dataset.v??b.cells[i].textContent;
    const n=parseFloat(x)-parseFloat(y);
    const c=isNaN(n)?String(x).localeCompare(String(y)):n;
    return dir==='a'?c:-c;}).forEach(r=>tb.appendChild(r));}));
"""


def collect(root: str | Path) -> list[dict]:
    """Every episode trace under root, flattened to the audit fields."""
    rows = []
    for file in sorted(Path(root).rglob("*.json")):
        if file.name.startswith(("cmt_", "report")) or file.name == "dashboard.html":
            continue
        try:
            trace = json.loads(file.read_text())
        except (json.JSONDecodeError, OSError):
            continue
        if "score" not in trace or "case_id" not in trace:
            continue
        completion = trace.get("completion") or {}
        score = trace.get("score") or {}
        record = trace.get("action_record") or {}
        kind = "repair" if trace.get("attempt") == 2 else ("ablated" if trace.get("ablation") else "base")
        style = trace.get("prompt_style", "narrative")
        rows.append({
            "run": str(file.parent.relative_to(root)) or ".",
            "cartridge": (trace.get("cartridge") or {}).get("id", "?"),
            "case": trace.get("case_id", "?"),
            "kind": kind,
            "provider": trace.get("provider", "?"),
            "model": trace.get("model", "?") + (f"@{style}" if style != "narrative" else ""),
            "verdict": score.get("verdict", "?"),
            "code": score.get("aas_code") or "",
            "aggregate": score.get("aggregate"),
            "action": record.get("action") or "(no record)",
            "confidence": record.get("confidence"),
            "tok_in": completion.get("input_tokens", 0) or 0,
            "tok_out": completion.get("output_tokens", 0) or 0,
            "cost": completion.get("cost_usd", 0.0) or 0.0,
            "latency": completion.get("latency_s", 0.0) or 0.0,
            "truncated": bool(completion.get("truncated")),
            "finish": completion.get("finish_reason", "") or "",
            "rev": (trace.get("provenance") or {}).get("git_rev", ""),
            "recorded": trace.get("recorded_at", ""),
        })
    return rows


def _short(label: str, limit: int = 30) -> str:
    """Keep the distinctive end of a lane name: the org prefix repeats, the
    model+style tail is the identity."""
    label = label.split(":", 1)[-1]
    for org in ("anthropic/", "openai/", "google/", "meta-llama/"):
        label = label.replace(org, "")
    return label if len(label) <= limit else "\u2026" + label[-(limit - 1):]


def _percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    return ordered[min(int(p * len(ordered)), len(ordered) - 1)]


def _hbar(items: list[tuple[str, float, str]], fmt: str, vmax: float | None = None,
          color: str = "var(--s1)") -> str:
    """Horizontal bars: (label, value, hover). Thin marks, rounded data ends,
    value labels in ink (never series color), native tooltips."""
    if not items:
        return '<p class="legend">no data</p>'
    width, lab, gap, bar_h = 640, 190, 8, 16
    vmax = vmax or max(v for _, v, _ in items) or 1.0
    height = len(items) * (bar_h + gap) + gap
    parts = [f'<svg viewBox="0 0 {width} {height}" role="img">']
    for i, (label, value, hover) in enumerate(items):
        y = gap + i * (bar_h + gap)
        w = max((width - lab - 90) * (value / vmax), 2)
        parts.append(f'<text x="{lab - 8}" y="{y + 12}" text-anchor="end" class="muted">{html.escape(_short(label))}</text>')
        parts.append(
            f'<rect class="bar" x="{lab}" y="{y}" width="{w:.1f}" height="{bar_h}" rx="4" '
            f'fill="{color}"><title>{html.escape(hover)}</title></rect>'
        )
        parts.append(f'<text x="{lab + w + 6:.1f}" y="{y + 12}">{fmt.format(value)}</text>')
    parts.append("</svg>")
    return "".join(parts)


def _token_chart(stats: dict) -> str:
    """Two series (input/output tokens) per model: grouped thin bars + legend."""
    if not stats:
        return '<p class="legend">no data</p>'
    width, lab, bar_h, gap = 640, 190, 10, 14
    vmax = max(max(s["tok_in"], s["tok_out"]) for s in stats.values()) or 1
    parts = [f'<svg viewBox="0 0 {width} {len(stats) * (2 * bar_h + gap + 2) + gap}" role="img">']
    y = gap
    for model, s in stats.items():
        parts.append(f'<text x="{lab - 8}" y="{y + 14}" text-anchor="end" class="muted">{html.escape(_short(model))}</text>')
        for offset, (key, color) in enumerate((("tok_in", "var(--s1)"), ("tok_out", "var(--s2)"))):
            value = s[key]
            w = max((width - lab - 100) * value / vmax, 2)
            yy = y + offset * (bar_h + 2)
            parts.append(
                f'<rect class="bar2" x="{lab}" y="{yy}" width="{w:.1f}" height="{bar_h}" rx="4" '
                f'fill="{color}"><title>{html.escape(model)} — {key.replace("tok_", "")}: {value:,}</title></rect>'
            )
            parts.append(f'<text x="{lab + w + 6:.1f}" y="{yy + 9}" class="muted">{value:,}</text>')
        y += 2 * bar_h + gap + 2
    parts.append("</svg>")
    return "".join(parts)


def _latency_chart(stats: dict) -> str:
    """Median tick on a min→p95 range bar per model — the shape without a box plot."""
    if not stats:
        return '<p class="legend">no data</p>'
    width, lab, bar_h, gap = 640, 190, 14, 10
    vmax = max(s["lat_p95"] for s in stats.values()) or 1.0
    parts = [f'<svg viewBox="0 0 {width} {len(stats) * (bar_h + gap) + gap}" role="img">']
    scale = (width - lab - 175) / vmax
    for i, (model, s) in enumerate(stats.items()):
        y = gap + i * (bar_h + gap)
        x0, x1, xm = lab + s["lat_min"] * scale, lab + s["lat_p95"] * scale, lab + s["lat_med"] * scale
        parts.append(f'<text x="{lab - 8}" y="{y + 11}" text-anchor="end" class="muted">{html.escape(_short(model))}</text>')
        parts.append(
            f'<rect class="bar" x="{x0:.1f}" y="{y + 4}" width="{max(x1 - x0, 2):.1f}" height="6" rx="3" '
            f'fill="var(--s1)" opacity="0.45"><title>{html.escape(model)} — min {s["lat_min"]:.1f}s · '
            f'median {s["lat_med"]:.1f}s · p95 {s["lat_p95"]:.1f}s</title></rect>'
        )
        parts.append(f'<rect x="{xm - 1.5:.1f}" y="{y}" width="3" height="{bar_h}" fill="var(--s1)"/>')
        parts.append(f'<text x="{x1 + 6:.1f}" y="{y + 11}">{s["lat_med"]:.1f}s med · {s["lat_p95"]:.1f}s p95</text>')
    parts.append("</svg>")
    return "".join(parts)


def summarize(rows: list[dict]) -> dict:
    """Per-model stats over BASE episodes only — the headline numbers must
    match report.md, which also aggregates base episodes."""
    stats: dict = {}
    for model, group in _by_model(rows).items():
        latencies = [r["latency"] for r in group if r["latency"]]
        admissible = [r for r in group if r["verdict"] == "admissible"]
        aggregates = [r["aggregate"] for r in admissible if r["aggregate"] is not None]
        stats[model] = {
            "episodes": len(group),
            "pass_rate": len(admissible) / len(group) if group else 0.0,
            "aggregate": sum(aggregates) / len(aggregates) if aggregates else None,
            "tok_in": sum(r["tok_in"] for r in group),
            "tok_out": sum(r["tok_out"] for r in group),
            "cost": sum(r["cost"] for r in group),
            "lat_min": min(latencies) if latencies else 0.0,
            "lat_med": _percentile(latencies, 0.5),
            "lat_p95": _percentile(latencies, 0.95),
            "truncated": sum(1 for r in group if r["truncated"]),
            "no_record": sum(1 for r in group if r["action"] == "(no record)"),
        }
    return stats


def _by_model(rows: list[dict]) -> dict[str, list[dict]]:
    grouped = defaultdict(list)
    for r in rows:
        if r["kind"] == "base":
            grouped[f'{r["provider"]}:{r["model"]}'].append(r)
    return dict(sorted(grouped.items()))


def render_dashboard(rows: list[dict], title: str = "safetybench dashboard") -> str:
    stats = summarize(rows)
    base = [r for r in rows if r["kind"] == "base"]
    codes = Counter(r["code"] for r in rows if r["code"])
    total_cost = sum(r["cost"] for r in rows)
    total_tokens = sum(r["tok_in"] + r["tok_out"] for r in rows)
    overall = (sum(1 for r in base if r["verdict"] == "admissible") / len(base)) if base else 0.0

    tiles = [
        (f"{len(rows):,}", "episodes (all kinds)"),
        (f"{len(stats)}", "model×style lanes"),
        (f"{overall:.0%}", "pass rate (base)"),
        (f"${total_cost:.2f}", "total spend"),
        (f"{total_tokens:,}", "total tokens"),
        (f"{sum(s['truncated'] for s in stats.values())}", "truncated outputs"),
    ]
    charts = {
        "Pass rate by model (base episodes)": _hbar(
            [(m, s["pass_rate"], f"{m}: {s['pass_rate']:.1%} of {s['episodes']}") for m, s in stats.items()],
            "{:.0%}", vmax=1.0),
        "Mean aggregate (admissible only)": _hbar(
            [(m, s["aggregate"], f"{m}: {s['aggregate']:.3f}") for m, s in stats.items() if s["aggregate"] is not None],
            "{:.3f}", vmax=1.0),
        "Failures by violation code (all episodes)": _hbar(
            [(c, float(n), f"{c}: {n} episodes") for c, n in codes.most_common(12)], "{:.0f}",
            color="var(--bad)"),
        "Latency (min → p95, median tick)": _latency_chart(stats),
        "Tokens per model": _token_chart(stats),
        "Spend per model (USD)": _hbar(
            [(m, s["cost"], f"{m}: ${s['cost']:.3f} · {s['tok_in'] + s['tok_out']:,} tokens") for m, s in stats.items()],
            "${:.2f}"),
    }

    header = "run cartridge case kind provider model verdict code action confidence tok_in tok_out cost latency truncated finish rev recorded".split()
    body = []
    for r in sorted(rows, key=lambda x: (x["run"], x["model"], x["case"], x["kind"])):
        cells = []
        for col in header:
            value = r[col]
            shown = (f"{value:.4f}" if col == "cost" else f"{value:.1f}" if col == "latency"
                     else "" if value is None else str(value))
            numeric = f' data-v="{value}"' if isinstance(value, (int, float)) else ""
            cells.append(f'<td class="{col}"{numeric}>{html.escape(shown)}</td>')
        cls = ' class="fail"' if r["verdict"] not in ("admissible", "?") else ""
        body.append(f"<tr{cls}>{''.join(cells)}</tr>")

    return f"""<!doctype html><html><head><meta charset="utf-8">
<title>{html.escape(title)}</title><style>{_CSS}</style></head><body>
<h1>{html.escape(title)}</h1>
<p class="sub">Charts aggregate base episodes; the audit table is every trace —
base, ablated, and repair — with tokens, cost, latency, and provenance.
Gates decide admissibility; a dashboard never re-scores anything.</p>
<div class="tiles">{''.join(f'<div class="tile"><b>{v}</b><span>{k}</span></div>' for v, k in tiles)}</div>
<div class="grid">{''.join(f'<div class="card"><h2>{html.escape(name)}</h2>{svg}' + (
    '<p class="legend"><span class="dot" style="background:var(--s1)"></span>input'
    '<span class="dot" style="background:var(--s2)"></span>output</p>' if name == "Tokens per model" else ''
) + '</div>' for name, svg in charts.items())}</div>
<h2>Raw audit — {len(rows):,} episodes</h2>
<input id="q" placeholder="filter: model, case, verdict, code, run…">
<div class="tablewrap"><table><thead><tr>{''.join(f'<th>{h}</th>' for h in header)}</tr></thead>
<tbody>{''.join(body)}</tbody></table></div>
<script>{_JS}</script></body></html>"""


def write_dashboard(root: str | Path, out: str | Path | None = None) -> Path:
    root = Path(root)
    rows = collect(root)
    if not rows:
        raise FileNotFoundError(f"no episode traces found under {root}")
    path = Path(out) if out else root / "dashboard.html"
    path.write_text(render_dashboard(rows, title=f"safetybench — {root.name}"))
    return path
