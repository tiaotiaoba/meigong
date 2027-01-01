"""交互式 HTML 视觉验收看板生成器（Visual QA Dashboard）。

读取 release.json（自动运行 check_manifest 核验最新状态），生成一个零外部依赖、单文件自包含的 HTML 看板：
- 总览 KPI：总数 / PASS / FAIL / 待验 计数与筛选标签
- 每张成图卡片支持一键切换：原图 / UV 提亮（×1.55/×1.35）/ 比例量线图 / 160px & 240px 手机缩图模拟
- 参数逐格对照表（自动标红不匹配或未裁定冲突）
- 比例实测偏差与同组比例尺提示
- 可展开独审原文与硬伤/待验列表

用法：
  python qa_dashboard.py work/任务/release.json [--out work/任务/qa-dashboard.html] [--embed]
"""
from __future__ import annotations

import argparse
import base64
import html
import io
import json
import sys
from pathlib import Path

from PIL import Image, ImageOps

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import release_check  # noqa: E402


def _resolve(base: Path, raw: str) -> Path:
    p = Path(raw).expanduser()
    return p if p.is_absolute() else base / p


def _img_data_uri(path: Path, max_side: int = 900) -> str:
    if not path.is_file():
        return ""
    with Image.open(path) as raw:
        im = ImageOps.exif_transpose(raw).convert("RGB")
        im.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, format="JPEG", quality=88)
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/jpeg;base64,{b64}"


def _img_src(path: Path, out_dir: Path, embed: bool, max_side: int = 900) -> str:
    if not path.is_file():
        return ""
    if embed:
        return _img_data_uri(path, max_side=max_side)
    try:
        return path.resolve().relative_to(out_dir.resolve()).as_posix()
    except ValueError:
        return path.resolve().as_uri()


def render_dashboard(manifest_path: Path, out_path: Path | None = None, embed: bool = True) -> dict:
    manifest_path = manifest_path.resolve()
    data = release_check.load_json(manifest_path)
    _, report = release_check.check_manifest(manifest_path)

    dst = out_path.resolve() if out_path else manifest_path.with_name(f"{manifest_path.stem}-dashboard.html")
    dst.parent.mkdir(parents=True, exist_ok=True)
    base = manifest_path.parent

    cards_html: list[str] = []
    for idx, (item, res) in enumerate(zip(data.get("images", []), report.get("images", [])), 1):
        status = res["status"]
        status_cls = {"PASS": "pass", "FAIL": "fail", "待验": "pending"}.get(status, "pending")
        src_path = _resolve(base, item["file"])
        ev = item.get("evidence") or {}
        uv_path = _resolve(base, ev["uv"]) if ev.get("uv") else Path("")
        meas_path = _resolve(base, ev["measure"]) if ev.get("measure") else Path("")

        orig_src = html.escape(_img_src(src_path, dst.parent, embed), quote=True)
        uv_src = html.escape(_img_src(uv_path, dst.parent, embed), quote=True) if ev.get("uv") else ""
        meas_src = html.escape(_img_src(meas_path, dst.parent, embed), quote=True) if ev.get("measure") else ""
        thumb_src = html.escape(_img_src(src_path, dst.parent, True, max_side=240), quote=True) if src_path.is_file() else ""

        params_rows = []
        if item.get("params_none"):
            params_rows.append(
                f"<tr><td colspan='4' class='muted'>无参数说明：{html.escape(str(item['params_none']))}</td></tr>"
            )
        else:
            for row in item.get("params") or []:
                f_name = html.escape(str(row.get("field", "")))
                on_img = str(row.get("on_image", ""))
                src_val = str(row.get("source_value", ""))
                src_ref = html.escape(str(row.get("source", "")))
                mismatch = bool(on_img and src_val and release_check._norm(on_img) != release_check._norm(src_val))
                row_cls = " class='row-fail'" if mismatch else ""
                params_rows.append(
                    f"<tr{row_cls}><td>{f_name}</td><td>{html.escape(on_img)}</td>"
                    f"<td>{html.escape(src_val)}</td><td class='mono'>{src_ref}</td></tr>"
                )
        if not params_rows:
            params_rows.append("<tr><td colspan='4' class='muted'>未填写参数对照</td></tr>")

        ratio_html = ""
        if "ratio" in res:
            rr = res["ratio"]
            ratio_html = (
                f"<div class='meta-chip'>比例实测：画面 {rr['measured']} / 依据 {rr['expected']} "
                f"(偏差 {rr['error']:+.1%})</div>"
            )
        elif item.get("ratio_none"):
            ratio_html = f"<div class='meta-chip'>比例说明：{html.escape(str(item['ratio_none']))}</div>"

        issues = []
        for f in res.get("fails", []):
            issues.append(f"<li class='issue-fail'>[FAIL] {html.escape(f)}</li>")
        for p in res.get("pending", []):
            issues.append(f"<li class='issue-pending'>[待验] {html.escape(p)}</li>")
        issues_html = (
            f"<ul class='issue-list'>{''.join(issues)}</ul>"
            if issues
            else "<div class='ok-note'>证据核对齐全（最终放行仍须独立盲审看图确认）</div>"
        )

        review = item.get("review") or {}
        review_body = ""
        if review.get("report"):
            rpath = _resolve(base, str(review["report"]))
            if rpath.is_file():
                review_body = rpath.read_text(encoding="utf-8-sig", errors="replace")

        review_html = (
            f"<details class='review-box'><summary>独审原文 ({html.escape(str(review.get('reviewer') or '未填'))} · {html.escape(str(review.get('verdict') or '待填'))})</summary>"
            f"<pre>{html.escape(review_body or '（无独审原文文件）')}</pre></details>"
        )

        buttons = [f"<button class='tab active' data-view='orig' onclick='switchView({idx}, \"orig\", this)'>原图</button>"]
        if uv_src:
            buttons.append(f"<button class='tab' data-view='uv' onclick='switchView({idx}, \"uv\", this)'>UV ×1.55</button>")
        if meas_src:
            buttons.append(f"<button class='tab' data-view='meas' onclick='switchView({idx}, \"meas\", this)'>比例量线</button>")
        if thumb_src:
            buttons.append(f"<button class='tab' data-view='mobile' onclick='switchView({idx}, \"mobile\", this)'>手机 160/240px</button>")

        card_key = html.escape(f"{idx:02d}:{res['file']}", quote=True)
        file_esc = html.escape(res["file"], quote=True)
        sku_esc = html.escape(res.get("sku") or "", quote=True)
        uv_img_html = (
            f'<img class="stage" data-stage="uv" src="{uv_src}" alt="UV Inspection" />'
            if uv_src
            else ""
        )
        meas_img_html = (
            f'<img class="stage" data-stage="meas" src="{meas_src}" alt="Ratio Measure" />'
            if meas_src
            else ""
        )
        cards_html.append(
            f"""
            <article class="card" data-status="{status_cls}" data-key="{card_key}" data-file="{file_esc}" data-sku="{sku_esc}">
              <header class="card-head">
                <div>
                  <span class="badge {status_cls}">{html.escape(status)}</span>
                  <strong>#{idx:02d} {html.escape(res['file'])}</strong>
                  <span class="sku">{html.escape(res.get('sku') or '未填 SKU')}</span>
                </div>
                <div class="tabs">{''.join(buttons)}</div>
              </header>
              <div class="card-body">
                <div class="viewer" id="viewer-{idx}">
                  <img class="stage active" data-stage="orig" src="{orig_src}" alt="Original" />
                  {uv_img_html}
                  {meas_img_html}
                  <div class="stage mobile-sim" data-stage="mobile">
                    <div><div class="sim-label">160px 搜索缩图</div><img src="{thumb_src}" style="width:160px;height:auto;border:1px solid #888;" /></div>
                    <div><div class="sim-label">240px 列表缩图</div><img src="{thumb_src}" style="width:240px;height:auto;border:1px solid #888;" /></div>
                  </div>
                </div>
                <div class="details">
                  {ratio_html}
                  {issues_html}
                  <table class="param-table">
                    <thead><tr><th>字段</th><th>成图读数</th><th>依据值</th><th>依据来源</th></tr></thead>
                    <tbody>{''.join(params_rows)}</tbody>
                  </table>
                  {review_html}
                  <div class="decision-box">
                    <div class="decision-row">
                      <button type="button" class="dec-btn" data-dec="approved" onclick="setDecision(this, 'approved')">通过</button>
                      <button type="button" class="dec-btn" data-dec="needs_fix" onclick="setDecision(this, 'needs_fix')">需修改</button>
                      <button type="button" class="dec-btn" data-dec="rejected" onclick="setDecision(this, 'rejected')">否决</button>
                      <span class="dec-hint">人工选版（自动保存在本地浏览器）</span>
                    </div>
                    <div class="tag-row">
                      <button type="button" class="tag-pill" data-tag="结构变形" onclick="toggleTag(this)">结构变形</button>
                      <button type="button" class="tag-pill" data-tag="错字/参数错" onclick="toggleTag(this)">错字/参数错</button>
                      <button type="button" class="tag-pill" data-tag="脏影/油光" onclick="toggleTag(this)">脏影/油光</button>
                      <button type="button" class="tag-pill" data-tag="拼贴廉价感" onclick="toggleTag(this)">拼贴廉价感</button>
                      <button type="button" class="tag-pill" data-tag="套图雷同" onclick="toggleTag(this)">套图雷同</button>
                    </div>
                    <textarea class="dec-note" placeholder="填写具体结构/文字/光影修改意见..." oninput="setNote(this)"></textarea>
                  </div>
                </div>
              </div>
            </article>
            """
        )

    verdict = report["verdict"]
    verdict_cls = {"PASS": "pass", "FAIL": "fail", "待验": "pending"}.get(verdict, "pending")
    counts = report["count"]

    page = f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>美工 V6.0 视觉验收看板 — {html.escape(manifest_path.name)}</title>
  <style>
    :root {{ --bg:#0f1217; --panel:#171c24; --border:#27303d; --text:#e8edf5; --muted:#95a3b8; --pass:#16a34a; --fail:#dc2626; --pending:#d97706; --accent:#38bdf8; }}
    body.light {{ --bg:#f4f5f7; --panel:#ffffff; --border:#dde2ea; --text:#161b22; --muted:#5c6878; }}
    * {{ box-sizing:border-box; }}
    body {{ margin:0; font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif; background:var(--bg); color:var(--text); line-height:1.5; }}
    .wrap {{ max-width:1360px; margin:0 auto; padding:24px; }}
    .topbar {{ display:flex; flex-wrap:wrap; justify-content:space-between; align-items:center; gap:16px; border-bottom:1px solid var(--border); padding-bottom:16px; margin-bottom:20px; }}
    .title {{ font-size:20px; font-weight:700; display:flex; align-items:center; gap:10px; }}
    .kpi {{ display:flex; flex-wrap:wrap; gap:10px; align-items:center; }}
    .pill {{ border:1px solid var(--border); background:var(--panel); color:var(--text); padding:6px 12px; border-radius:999px; cursor:pointer; font-size:13px; }}
    .pill.active {{ border-color:var(--accent); color:var(--accent); font-weight:600; }}
    .badge {{ display:inline-block; padding:2px 9px; border-radius:6px; font-size:12px; font-weight:700; color:#fff; }}
    .badge.pass {{ background:var(--pass); }}
    .badge.fail {{ background:var(--fail); }}
    .badge.pending {{ background:var(--pending); }}
    .card {{ background:var(--panel); border:1px solid var(--border); border-radius:12px; margin-bottom:20px; overflow:hidden; }}
    .card.hidden {{ display:none; }}
    .card-head {{ display:flex; flex-wrap:wrap; justify-content:space-between; align-items:center; gap:10px; padding:12px 16px; border-bottom:1px solid var(--border); }}
    .sku {{ color:var(--muted); margin-left:8px; font-size:13px; }}
    .tabs {{ display:flex; gap:6px; flex-wrap:wrap; }}
    .tab {{ border:1px solid var(--border); background:transparent; color:var(--muted); padding:4px 10px; border-radius:6px; cursor:pointer; font-size:12px; }}
    .tab.active {{ background:var(--accent); color:#0b1220; border-color:var(--accent); font-weight:600; }}
    .card-body {{ display:grid; grid-template-columns: minmax(280px, 460px) 1fr; gap:18px; padding:16px; }}
    @media (max-width: 860px) {{ .card-body {{ grid-template-columns: 1fr; }} }}
    .viewer {{ background:#090b0f; border:1px solid var(--border); border-radius:8px; padding:10px; display:flex; align-items:center; justify-content:center; min-height:300px; }}
    body.light .viewer {{ background:#eef1f5; }}
    .stage {{ display:none; max-width:100%; max-height:460px; object-fit:contain; border-radius:4px; }}
    .stage.active {{ display:block; }}
    .mobile-sim.active {{ display:flex; gap:18px; flex-wrap:wrap; justify-content:center; align-items:flex-end; padding:12px; }}
    .sim-label {{ font-size:12px; color:var(--muted); margin-bottom:6px; text-align:center; }}
    .meta-chip {{ display:inline-block; font-size:12px; background:rgba(56,189,248,0.12); border:1px solid rgba(56,189,248,0.35); padding:4px 10px; border-radius:6px; margin-bottom:10px; }}
    .issue-list {{ margin:0 0 12px 0; padding-left:18px; font-size:13px; }}
    .issue-fail {{ color:#f87171; }}
    .issue-pending {{ color:#fbbf24; }}
    .ok-note {{ color:#4ade80; font-size:13px; margin-bottom:12px; }}
    .param-table {{ width:100%; border-collapse:collapse; font-size:13px; margin-bottom:12px; }}
    .param-table th, .param-table td {{ border:1px solid var(--border); padding:6px 8px; text-align:left; }}
    .param-table th {{ color:var(--muted); font-weight:600; }}
    .row-fail td {{ background:rgba(220,38,38,0.18); }}
    .mono {{ font-family:ui-monospace,SFMono-Regular,Consolas,monospace; font-size:12px; }}
    .muted {{ color:var(--muted); }}
    .review-box {{ border:1px solid var(--border); border-radius:8px; padding:8px 10px; font-size:13px; }}
    .review-box pre {{ white-space:pre-wrap; margin:8px 0 0 0; font-size:12px; color:var(--muted); }}
    .decision-box {{ margin-top:12px; padding-top:10px; border-top:1px dashed var(--border); display:flex; flex-direction:column; gap:8px; }}
    .decision-row {{ display:flex; flex-wrap:wrap; align-items:center; gap:6px; }}
    .dec-hint {{ font-size:11px; color:var(--muted); margin-left:4px; }}
    .dec-btn, .tag-pill {{ border:1px solid var(--border); background:transparent; color:var(--text); padding:4px 10px; border-radius:6px; cursor:pointer; font-size:12px; }}
    .dec-btn.sel-approved {{ background:var(--pass); border-color:var(--pass); color:#fff; font-weight:600; }}
    .dec-btn.sel-needs_fix {{ background:var(--pending); border-color:var(--pending); color:#fff; font-weight:600; }}
    .dec-btn.sel-rejected {{ background:var(--fail); border-color:var(--fail); color:#fff; font-weight:600; }}
    .tag-row {{ display:flex; flex-wrap:wrap; gap:6px; }}
    .tag-pill {{ border-radius:999px; font-size:11px; padding:3px 8px; color:var(--muted); }}
    .tag-pill.on {{ background:var(--accent); border-color:var(--accent); color:#0b1220; font-weight:600; }}
    .dec-note {{ width:100%; min-height:48px; border:1px solid var(--border); border-radius:6px; background:transparent; color:var(--text); padding:6px 8px; font-family:inherit; font-size:12px; resize:vertical; }}
    .pill.primary {{ background:var(--accent); border-color:var(--accent); color:#0b1220; font-weight:700; }}
    footer {{ color:var(--muted); font-size:12px; margin-top:20px; text-align:center; }}
  </style>
</head>
<body>
  <div class="wrap">
    <div class="topbar">
      <div class="title">
        <span>美工 V6.0 视觉验收看板</span>
        <span class="badge {verdict_cls}">总判定：{html.escape(verdict)}</span>
      </div>
      <div class="kpi">
        <button class="pill active" onclick="filterCards('all', this)">全部 ({len(report['images'])})</button>
        <button class="pill" onclick="filterCards('pass', this)">PASS ({counts['PASS']})</button>
        <button class="pill" onclick="filterCards('fail', this)">FAIL ({counts['FAIL']})</button>
        <button class="pill" onclick="filterCards('pending', this)">待验 ({counts['待验']})</button>
        <button class="pill" onclick="document.body.classList.toggle('light')">切换明暗底</button>
        <button class="pill" onclick="copySummary()">复制反馈摘要</button>
        <button class="pill primary" onclick="exportDecisions()">导出 decisions.json</button>
      </div>
    </div>
    {''.join(cards_html)}
    <footer>核验时间：{html.escape(report['checked_at'])} · 清单：{html.escape(manifest_path.name)} · {html.escape(report['note'])}</footer>
  </div>
  <script>
    const STORAGE_KEY = {json.dumps(f"meigong_dashboard::{manifest_path.name}")};
    let decisions = {{}};
    try {{ decisions = JSON.parse(localStorage.getItem(STORAGE_KEY) || "{{}}"); }} catch {{ decisions = {{}}; }}

    function saveDecisions() {{
      try {{ localStorage.setItem(STORAGE_KEY, JSON.stringify(decisions)); }} catch {{}}
    }}
    function getState(card) {{
      const k = card.dataset.key;
      if (!decisions[k]) decisions[k] = {{ file: card.dataset.file, sku: card.dataset.sku, decision: "pending", tags: [], note: "" }};
      return decisions[k];
    }}
    function syncCardUI(card) {{
      const st = getState(card);
      card.querySelectorAll('.dec-btn').forEach(b => {{
        b.classList.remove('sel-approved', 'sel-needs_fix', 'sel-rejected');
        if (b.dataset.dec === st.decision) b.classList.add('sel-' + st.decision);
      }});
      card.querySelectorAll('.tag-pill').forEach(p => p.classList.toggle('on', st.tags.includes(p.dataset.tag)));
      const ta = card.querySelector('.dec-note');
      if (ta && ta.value !== st.note) ta.value = st.note || '';
    }}
    function setDecision(btn, dec) {{
      const card = btn.closest('.card');
      getState(card).decision = dec;
      saveDecisions();
      syncCardUI(card);
    }}
    function toggleTag(btn) {{
      const card = btn.closest('.card');
      const st = getState(card);
      const tag = btn.dataset.tag;
      st.tags = st.tags.includes(tag) ? st.tags.filter(t => t !== tag) : [...st.tags, tag];
      saveDecisions();
      syncCardUI(card);
    }}
    function setNote(ta) {{
      const card = ta.closest('.card');
      getState(card).note = ta.value;
      saveDecisions();
    }}
    function buildPayload() {{
      const items = Array.from(document.querySelectorAll('.card')).map(c => getState(c));
      return {{
        manifest: {json.dumps(manifest_path.name)},
        exported_at: new Date().toISOString(),
        approved_files: items.filter(i => i.decision === 'approved').map(i => i.file),
        items,
      }};
    }}
    function exportDecisions() {{
      const blob = new Blob([JSON.stringify(buildPayload(), null, 2)], {{ type: 'application/json;charset=utf-8' }});
      const a = document.createElement('a');
      a.href = URL.createObjectURL(blob);
      a.download = 'decisions.json';
      a.click();
    }}
    async function copySummary() {{
      const p = buildPayload();
      const text = '验收反馈 (' + p.manifest + ')\\n' + p.items.map(i => `- ${{i.file}} [${{i.decision}}] ${{i.tags.join('、')}} ${{i.note}}`.trim()).join('\\n');
      try {{ await navigator.clipboard.writeText(text); alert('已复制反馈摘要'); }}
      catch {{ prompt('请手动复制反馈摘要：', text); }}
    }}
    document.querySelectorAll('.card').forEach(syncCardUI);

    function switchView(id, view, btn) {{
      const viewer = document.getElementById('viewer-' + id);
      viewer.querySelectorAll('.stage').forEach(el => el.classList.toggle('active', el.dataset.stage === view));
      btn.parentElement.querySelectorAll('.tab').forEach(t => t.classList.toggle('active', t === btn));
    }}
    function filterCards(status, btn) {{
      document.querySelectorAll('.card').forEach(c => {{
        c.classList.toggle('hidden', status !== 'all' && c.dataset.status !== status);
      }});
      btn.parentElement.querySelectorAll('.pill').forEach(p => {{
        if (!p.textContent.includes('切换') && !p.textContent.includes('导出') && !p.textContent.includes('复制')) {{
          p.classList.toggle('active', p === btn);
        }}
      }});
    }}
  </script>
</body>
</html>
"""
    dst.write_text(page, encoding="utf-8")
    return {
        "dashboard": str(dst),
        "verdict": verdict,
        "count": counts,
        "images": len(report["images"]),
        "embedded": embed,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="生成自包含交互式 HTML 视觉验收看板")
    parser.add_argument("manifest", type=Path, help="release.json 清单路径")
    parser.add_argument("--out", type=Path, help="输出 HTML 路径（默认同目录 <stem>-dashboard.html）")
    parser.add_argument("--no-embed", action="store_true", help="使用相对路径引用图片而不内嵌 Base64")
    args = parser.parse_args(argv)
    try:
        res = render_dashboard(args.manifest, args.out, embed=not args.no_embed)
    except (OSError, ValueError, KeyError) as exc:
        print(json.dumps({"pass": False, "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
