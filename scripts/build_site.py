#!/usr/bin/env python3
"""Build the self-contained GitHub Pages static replay (docs/index.html).

Runs all 6 seeded multi-breed clips AND all 7 isolated counterexamples through
the real pipeline and B1-B7 gate, then embeds the deterministic results into
docs/index.html. Pass --check in CI to fail if docs/index.html is stale.
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from barkgate.counterexamples import COUNTEREXAMPLE_DESCRIPTIONS, build_counterexamples
from barkgate.demo import run_demo
from barkgate.gate import check_directory
from barkgate.seed import SEED_SCENARIOS, seed_corpus


def render_html() -> str:
    with tempfile.TemporaryDirectory(prefix="barkgate_site_") as tmp:
        tpath = Path(tmp)
        data_dir = tpath / "data"
        run_dir = tpath / "run"
        cx_dir = tpath / "cx"

        seed_corpus(data_dir)
        run_demo(data_dir, run_dir)
        build_counterexamples(data_dir, cx_dir)

        meta_by_slug = {s["slug"]: s for s in SEED_SCENARIOS}
        demo_records = []
        for pfile in sorted(run_dir.rglob("packet.json")):
            slug = pfile.parent.name
            pkt = json.loads(pfile.read_text(encoding="utf-8"))
            pkt["timestamp_utc"] = "2026-01-01T00:00:00Z"
            verdict = json.loads((pfile.parent / "verdict.json").read_text(encoding="utf-8"))
            demo_records.append(
                {
                    "slug": slug,
                    "title": meta_by_slug[slug]["title"],
                    "description": meta_by_slug[slug]["description"],
                    "packet": pkt,
                    "verdict": verdict,
                }
            )

        cx_verdicts = dict(check_directory(cx_dir, data_dir=data_dir))
        cx_records = []
        for pfile in sorted(cx_dir.rglob("packet.json")):
            slug = pfile.parent.name
            pkt = json.loads(pfile.read_text(encoding="utf-8"))
            pkt["timestamp_utc"] = "2026-01-01T00:00:00Z"
            expected_rule, desc = COUNTEREXAMPLE_DESCRIPTIONS[slug]
            cx_records.append(
                {
                    "slug": slug,
                    "expected_rule": expected_rule,
                    "description": desc,
                    "packet": pkt,
                    "verdict": cx_verdicts[slug].to_dict(),
                }
            )

    payload = json.dumps({"demo": demo_records, "counterexamples": cx_records}, ensure_ascii=False)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>bark-gate — Live Replay</title>
<style>
  :root {{
    --bg:#0d1016; --surface:#151a23; --surface2:#1d2432; --border:#2b3548;
    --text:#e9eef7; --muted:#95a3bc; --accent:#5bb8ff; --pass:#3ddc97; --warn:#ffb454; --fail:#ff6b6b;
  }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif; background:var(--bg); color:var(--text); line-height:1.5; }}
  header {{ padding:22px 28px; border-bottom:1px solid var(--border); display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px; }}
  header h1 {{ margin:0; font-size:20px; }}
  .sub {{ color:var(--muted); font-size:13px; }}
  .tabs {{ display:flex; gap:8px; }}
  .tab {{ padding:7px 14px; border-radius:8px; border:1px solid var(--border); background:var(--surface2); color:var(--text); cursor:pointer; font-size:13px; font-weight:600; }}
  .tab.active {{ border-color:var(--accent); color:var(--accent); }}
  main {{ max-width:1180px; margin:0 auto; padding:22px; display:grid; grid-template-columns:320px 1fr; gap:20px; }}
  @media (max-width:860px) {{ main {{ grid-template-columns:1fr; }} }}
  .card {{ background:var(--surface); border:1px solid var(--border); border-radius:12px; padding:18px; margin-bottom:16px; }}
  .card h2 {{ margin:0 0 12px; font-size:13px; text-transform:uppercase; letter-spacing:.06em; color:var(--muted); }}
  .item-btn {{ width:100%; text-align:left; background:var(--surface2); border:1px solid var(--border); border-radius:9px; padding:10px 12px; color:var(--text); cursor:pointer; margin-bottom:8px; }}
  .item-btn.active, .item-btn:hover {{ border-color:var(--accent); background:#232d40; }}
  .item-btn .t {{ display:block; font-weight:600; font-size:13px; }}
  .item-btn .m {{ display:block; font-size:11px; color:var(--muted); margin-top:2px; }}
  .pill {{ display:inline-block; padding:3px 9px; border-radius:999px; font-size:11px; font-weight:700; border:1px solid var(--border); }}
  .pill.pass {{ color:var(--pass); border-color:rgba(61,220,151,.4); }}
  .pill.fail {{ color:var(--fail); border-color:rgba(255,107,107,.4); }}
  .conf-bar {{ position:relative; height:14px; background:var(--surface2); border-radius:999px; overflow:hidden; margin:8px 0 6px; border:1px solid var(--border); }}
  .conf-range {{ position:absolute; top:0; bottom:0; background:rgba(91,184,255,.35); }}
  .conf-point {{ position:absolute; top:0; bottom:0; width:4px; background:var(--accent); }}
  .conf-cap {{ position:absolute; top:0; bottom:0; left:85%; width:2px; background:var(--warn); }}
  .lang-grid {{ display:grid; grid-template-columns:repeat(auto-fill,minmax(240px,1fr)); gap:10px; }}
  .lang-card {{ background:var(--surface2); border:1px solid var(--border); border-radius:10px; padding:12px; }}
  .lang-hdr {{ display:flex; justify-content:space-between; font-size:11px; color:var(--accent); font-weight:700; text-transform:uppercase; margin-bottom:6px; }}
  .kv-grid {{ display:grid; grid-template-columns:repeat(auto-fill,minmax(160px,1fr)); gap:8px; }}
  .kv {{ background:var(--surface2); border:1px solid var(--border); border-radius:8px; padding:9px 11px; }}
  .kv .k {{ font-size:11px; color:var(--muted); }}
  .kv .v {{ font-size:13px; font-weight:600; margin-top:2px; }}
  .rule-row {{ display:flex; gap:10px; align-items:baseline; padding:6px 0; border-bottom:1px solid rgba(255,255,255,.05); font-size:13px; }}
  .welfare {{ background:rgba(255,180,84,.12); border:1px solid rgba(255,180,84,.45); border-radius:10px; padding:12px 14px; margin-bottom:16px; color:#ffe0b2; font-size:13px; }}
  footer {{ text-align:center; padding:18px; color:var(--muted); font-size:12px; border-top:1px solid var(--border); }}
  a {{ color:var(--accent); }}
</style>
</head>
<body>
<header>
  <div>
    <h1>bark-gate · Interactive Replay</h1>
    <div class="sub">Real pipeline + B1–B7 gate output across 6 multi-breed scenarios and 7 isolated counterexamples · 7 languages</div>
  </div>
  <div class="tabs">
    <button class="tab active" id="tabDemo">Seeded Corpus (6/6 Pass)</button>
    <button class="tab" id="tabCx">Counterexamples (7/7 Refused)</button>
  </div>
</header>
<main>
  <aside><div class="card"><h2 id="listTitle">Multi-Breed Scenarios</h2><div id="itemList"></div></div></aside>
  <section id="pane"></section>
</main>
<footer>Generated deterministically by <code>scripts/build_site.py</code> · Part of the <a href="https://github.com/jbisaccia-9">*-gate* family</a></footer>
<script>
const DATA = {payload};
let mode = "demo";
let selected = 0;

function esc(s) {{ return String(s ?? "").replace(/[&<>"]/g, c => ({{ "&":"&amp;","<":"&lt;",">":"&gt;","\\"":"&quot;" }}[c])); }}

function renderList() {{
  const arr = DATA[mode];
  document.getElementById("listTitle").textContent = mode === "demo" ? "Seeded Multi-Breed Corpus" : "Isolated Counterexamples (B1–B7)";
  document.getElementById("itemList").innerHTML = arr.map((it, i) => `
    <button class="item-btn ${{i === selected ? "active" : ""}}" data-i="${{i}}">
      <span class="t">${{esc(mode === "demo" ? it.title : it.slug)}}</span>
      <span class="m">${{esc(mode === "demo"
        ? `${{it.packet.dog_profile.breed}} · ${{it.packet.dog_profile.age_stage}} · ${{it.packet.confidence.point_pct.toFixed(0)}}% [${{it.packet.confidence.low_pct.toFixed(0)}}-${{it.packet.confidence.high_pct.toFixed(0)}}%]`
        : `Refused by [${{it.verdict.failed_rules.join(",")}}]: ${{it.description}}`)}}</span>
    </button>
  `).join("");
  document.querySelectorAll(".item-btn").forEach(btn => btn.addEventListener("click", () => {{
    selected = Number(btn.dataset.i);
    renderList();
    renderDetail();
  }}));
}}

function renderDetail() {{
  const it = DATA[mode][selected];
  const pkt = it.packet, v = it.verdict, c = pkt.confidence, ac = pkt.acoustics, vis = pkt.vision, p = pkt.dog_profile;
  const pill = v.passed ? `<span class="pill pass">PASS 7/7</span>` : `<span class="pill fail">REFUSED [${{esc(v.failed_rules.join(", "))}}]</span>`;
  const welfare = pkt.welfare_flag ? `<div class="welfare"><strong>Welfare / Safety Note (B6):</strong> ${{esc(pkt.welfare_note)}}</div>` : "";
  const langs = Object.values(pkt.translations).map(tr => `
    <div class="lang-card">
      <div class="lang-hdr"><span>${{esc(tr.lang_name)}} (${{esc(tr.lang_code)}})</span><span>${{esc(tr.confidence_str)}}</span></div>
      <div>${{esc(tr.translation)}}</div>
      ${{tr.welfare_note ? `<div style="font-size:11px;color:var(--warn);margin-top:6px;">${{esc(tr.welfare_note)}}</div>` : ""}}
    </div>
  `).join("");
  const rules = v.rules.map(r => `
    <div class="rule-row"><span class="pill ${{r.passed ? "pass" : "fail"}}">${{esc(r.rule)}} ${{r.passed ? "OK" : "FAIL"}}</span><span>${{esc(r.reason)}}</span></div>
  `).join("");

  document.getElementById("pane").innerHTML = `
    <div class="card">
      <div style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;">
        <div>
          <div style="font-size:18px;font-weight:700;">${{esc(pkt.primary_intent.replaceAll("_"," "))}}</div>
          <div class="sub">${{esc(it.description)}}</div>
          <div class="sub" style="margin-top:4px;">${{esc(p.breed)}} · ${{esc(p.size_class)}} · ${{esc(p.age_stage)}} · ${{esc(p.sex)}} (${{esc(p.neuter_status)}})</div>
        </div>
        ${{pill}}
      </div>
      <div style="margin-top:14px;">
        <div style="display:flex;justify-content:space-between;font-size:13px;">
          <span>Confidence: <strong>${{c.point_pct.toFixed(0)}}% [${{c.low_pct.toFixed(0)}}%–${{c.high_pct.toFixed(0)}}%]</strong> (${{esc(c.band_label)}})</span>
          <span class="sub">Epistemic cap: ${{c.epistemic_cap_pct.toFixed(0)}}%</span>
        </div>
        <div class="conf-bar">
          <div class="conf-range" style="left:${{Math.min(100,c.low_pct)}}%;width:${{Math.max(1,Math.min(100,c.high_pct)-Math.min(100,c.low_pct))}}%"></div>
          <div class="conf-point" style="left:${{Math.min(99,c.point_pct)}}%"></div>
          <div class="conf-cap"></div>
        </div>
        ${{c.penalties.length ? `<div class="sub">Penalties: ${{esc(c.penalties.join(" · "))}}</div>` : ""}}
      </div>
    </div>
    ${{welfare}}
    <div class="card"><h2>7-Language Translations</h2><div class="lang-grid">${{langs}}</div></div>
    <div class="card">
      <h2>Normalized Acoustics &amp; DogFACS Cues</h2>
      <div class="kv-grid">
        <div class="kv"><div class="k">Observed F0</div><div class="v">${{ac.f0_mean_hz}} Hz (z=${{ac.normalized_pitch_z >= 0 ? "+" : ""}}${{ac.normalized_pitch_z}})</div></div>
        <div class="kv"><div class="k">Breed/Age Baseline</div><div class="v">${{ac.baseline_f0_hz}} Hz</div></div>
        <div class="kv"><div class="k">Contour / SNR</div><div class="v">${{esc(ac.intonation_contour)}} · ${{ac.snr_db}} dB</div></div>
        <div class="kv"><div class="k">Ears / Eyes</div><div class="v">${{esc(vis.ears)}} / ${{esc(vis.eyes_brow)}}</div></div>
        <div class="kv"><div class="k">Mouth / Posture</div><div class="v">${{esc(vis.mouth_muzzle)}} / ${{esc(vis.posture)}}</div></div>
        <div class="kv"><div class="k">Tail / Occluded</div><div class="v">${{esc(vis.tail)}} (${{esc(vis.occluded_channels.join(",") || "none")}})</div></div>
      </div>
    </div>
    <div class="card"><h2>B1–B7 Gate Verdict</h2>${{rules}}</div>
  `;
}}

document.getElementById("tabDemo").addEventListener("click", () => {{ mode="demo"; selected=0; tabDemo.classList.add("active"); tabCx.classList.remove("active"); renderList(); renderDetail(); }});
document.getElementById("tabCx").addEventListener("click", () => {{ mode="counterexamples"; selected=0; tabCx.classList.add("active"); tabDemo.classList.remove("active"); renderList(); renderDetail(); }});
renderList(); renderDetail();
</script>
</body>
</html>
"""


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="Exit non-zero if docs/index.html is stale")
    args = parser.parse_args()

    out_path = ROOT / "docs" / "index.html"
    rendered = render_html()
    if args.check:
        if not out_path.exists() or out_path.read_text(encoding="utf-8") != rendered:
            print("docs/index.html is stale. Run: python scripts/build_site.py", file=sys.stderr)
            return 1
        print("docs/index.html is up to date.")
        return 0

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(rendered, encoding="utf-8")
    print(f"wrote {out_path} ({len(rendered):,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
