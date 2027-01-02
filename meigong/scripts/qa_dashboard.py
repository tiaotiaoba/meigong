"""交互式 HTML 视觉验收看板生成器（Visual QA Dashboard）。

读取 release.json（以只读方式调用 check_manifest 核验最新状态，不覆写 release-result.json），
生成一个零外部依赖、单文件自包含（或 --no-embed 相对 URL 引用）的 HTML 看板：
- 总览 KPI：总数 / PASS / FAIL / 待验 计数与筛选标签
- 每张成图卡片支持一键切换：原图 / UV 提亮（亮度×1.55 + 对比度×1.35）/ 比例量线图 / 160px & 240px 手机缩图模拟
- 过期证据警告（成图哈希变更后隐藏旧 UV/量线图并提示重跑 prep）
- 参数逐格对照表（自动标红不匹配、标橙未裁定冲突）
- 比例实测偏差与同组比例尺提示
- 可展开独审原文与硬伤/待验列表

用法：
  python qa_dashboard.py work/任务/release.json [--out work/任务/release-dashboard.html] [--no-embed]
"""
from __future__ import annotations

import argparse
import base64
import html
import io
import json
import sys
import urllib.parse
from pathlib import Path

from PIL import Image, ImageOps

try:
    from . import release_check
    from ._common import composite_to_rgb, resolve_path as _resolve, sha256_file
except ImportError:
    _dir = str(Path(__file__).resolve().parent)
    if _dir not in sys.path:
        sys.path.insert(0, _dir)
    import release_check
    from _common import composite_to_rgb, resolve_path as _resolve, sha256_file


def _img_data_uri(path: Path, max_side: int = 900) -> str:
    if not path.is_file():
        return ""
    with Image.open(path) as raw:
        im = composite_to_rgb(ImageOps.exif_transpose(raw), bg_color="#FFFFFF")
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
        rel = path.resolve().relative_to(out_dir.resolve())
        return "/".join(urllib.parse.quote(part, safe="") for part in rel.parts)
    except ValueError:
        return path.resolve().as_uri()


def _attr_esc(value: str) -> str:
    return html.escape(value, quote=True)


def render_dashboard(manifest_path: Path, out_path: Path | None = None, embed: bool = True) -> dict:
    manifest_path = manifest_path.resolve()
    data = release_check.load_json(manifest_path)
    _, report = release_check.check_manifest(manifest_path, write_result=False)

    dst = (
        out_path.resolve()
        if out_path
        else manifest_path.with_name(f"{manifest_path.stem}-dashboard.html")
    )
    dst.parent.mkdir(parents=True, exist_ok=True)
    base = manifest_path.parent

    cards_html: list[str] = []
    for idx, (item, res) in enumerate(zip(data.get("images", []), report.get("images", [])), 1):
        status = res["status"]
        status_cls = {"PASS": "pass", "FAIL": "fail", "待验": "pending"}.get(status, "pending")
        src_path = _resolve(base, item["file"])
        current_digest = sha256_file(src_path) if src_path.is_file() else ""
        ev = item.get("evidence") or {}
        ev_fresh = bool(current_digest and ev.get("image_sha256") == current_digest)
        ev_stale = bool(current_digest and ev.get("image_sha256") and not ev_fresh)

        uv_path = _resolve(base, str(ev["uv"])) if (ev_fresh and ev.get("uv")) else Path("")
        meas_path = _resolve(base, str(ev["measure"])) if (ev_fresh and ev.get("measure")) else Path("")

        orig_src = _attr_esc(_img_src(src_path, dst.parent, embed))
        uv_src = _attr_esc(_img_src(uv_path, dst.parent, embed)) if uv_path.is_file() else ""
        meas_src = _attr_esc(_img_src(meas_path, dst.parent, embed)) if meas_path.is_file() else ""
        thumb_src = (
            _attr_esc(_img_src(src_path, dst.parent, embed, max_side=240))
            if src_path.is_file()
            else ""
        )

        params_rows = []
        if len(release_check._text(item.get("params_none"))) >= 6:
            params_rows.append(
                f"<tr><td colspan='4' class='muted'>无参数说明：{html.escape(str(item['params_none']))}</td></tr>"
            )
        else:
            for row in item.get("params") or []:
                f_name = html.escape("" if row.get("field") is None else str(row.get("field")))
                on_img = "" if row.get("on_image") is None else str(row.get("on_image"))
                src_val = "" if row.get("source_value") is None else str(row.get("source_value"))
                src_ref = html.escape("" if row.get("source") is None else str(row.get("source")))
                conflict = release_check._text(row.get("conflict"))
                decision = release_check._text(row.get("decision"))
                mismatch = bool(
                    on_img
                    and src_val
                    and release_check._norm(on_img) != release_check._norm(src_val)
                )
                unresolved_conflict = bool(conflict and not decision)
                row_cls = ""
                if mismatch:
                    row_cls = " class='row-fail'"
                elif unresolved_conflict:
                    row_cls = " class='row-pending'"
                conflict_note = (
                    f"<div class='conflict-note'>冲突待裁定：{html.escape(conflict)}</div>"
                    if unresolved_conflict
                    else (
                        f"<div class='decision-note'>冲突已裁定：{html.escape(decision)}</div>"
                        if conflict and decision
                        else ""
                    )
                )
                params_rows.append(
                    f"<tr{row_cls}><td>{f_name}{conflict_note}</td><td>{html.escape(on_img)}</td>"
                    f"<td>{html.escape(src_val)}</td><td class='mono'>{src_ref}</td></tr>"
                )
        if not params_rows:
            params_rows.append("<tr><td colspan='4' class='muted'>未填写参数对照</td></tr>")

        stale_banner = (
            "<div class='stale-banner'>成图已变更，旧版 UV / 量线图已失效，请重新运行 release prep</div>"
            if ev_stale
            else ""
        )

        ratio_html = ""
        if "ratio" in res:
            rr = res["ratio"]
            ratio_html = (
                f"<div class='meta-chip'>比例实测：画面 {rr['measured']} / 依据 {rr['expected']} "
                f"(偏差 {rr['error']:+.1%})</div>"
            )
        elif len(release_check._text(item.get("ratio_none"))) >= 6:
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

        buttons = [
            f"<button class='tab active' data-view='orig' onclick='switchView({idx}, \"orig\", this)'>原图</button>"
        ]
        if uv_src:
            buttons.append(
                f"<button class='tab' data-view='uv' onclick='switchView({idx}, \"uv\", this)'>UV ×1.55</button>"
            )
        if meas_src:
            buttons.append(
                f"<button class='tab' data-view='meas' onclick='switchView({idx}, \"meas\", this)'>比例量线</button>"
            )
        if thumb_src:
            buttons.append(
                f"<button class='tab' data-view='mobile' onclick='switchView({idx}, \"mobile\", this)'>手机 160/240px</button>"
            )

        uv_img_tag = (
            f'<img class="stage" data-stage="uv" src="{uv_src}" alt="UV Inspection" />'
            if uv_src
            else ""
        )
        meas_img_tag = (
            f'<img class="stage" data-stage="meas" src="{meas_src}" alt="Ratio Measure" />'
            if meas_src
            else ""
        )
        mobile_div_tag = (
            f'<div class="stage mobile-sim" data-stage="mobile">'
            f'<div><div class="sim-label">160px 搜索缩图</div><img src="{thumb_src}" style="width:160px;height:auto;border:1px solid #888;" /></div>'
            f'<div><div class="sim-label">240px 列表缩图</div><img src="{thumb_src}" style="width:240px;height:auto;border:1px solid #888;" /></div>'
            f'</div>'
            if thumb_src
            else ""
        )

        cards_html.append(
            f"""
            <article class="card" data-status="{status_cls}">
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
                  {uv_img_tag}
                  {meas_img_tag}
                  {mobile_div_tag}
                </div>
                <div class="details">
                  {stale_banner}
                  {ratio_html}
                  {issues_html}
                  <table class="param-table">
                    <thead><tr><th>字段</th><th>成图读数</th><th>依据值</th><th>依据来源</th></tr></thead>
                    <tbody>{''.join(params_rows)}</tbody>
                  </table>
                  {review_html}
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
  <title>美工 V6.1 视觉验收看板 — {html.escape(manifest_path.name)}</title>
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
    .stale-banner {{ font-size:12px; background:rgba(217,119,6,0.18); border:1px solid rgba(217,119,6,0.55); color:#fbbf24; padding:6px 10px; border-radius:6px; margin-bottom:10px; }}
    .meta-chip {{ display:inline-block; font-size:12px; background:rgba(56,189,248,0.12); border:1px solid rgba(56,189,248,0.35); padding:4px 10px; border-radius:6px; margin-bottom:10px; }}
    .issue-list {{ margin:0 0 12px 0; padding-left:18px; font-size:13px; }}
    .issue-fail {{ color:#f87171; }}
    .issue-pending {{ color:#fbbf24; }}
    .ok-note {{ color:#4ade80; font-size:13px; margin-bottom:12px; }}
    .param-table {{ width:100%; border-collapse:collapse; font-size:13px; margin-bottom:12px; }}
    .param-table th, .param-table td {{ border:1px solid var(--border); padding:6px 8px; text-align:left; }}
    .param-table th {{ color:var(--muted); font-weight:600; }}
    .row-fail td {{ background:rgba(220,38,38,0.18); }}
    .row-pending td {{ background:rgba(217,119,6,0.18); }}
    .conflict-note {{ font-size:11px; color:#fbbf24; margin-top:2px; }}
    .decision-note {{ font-size:11px; color:#4ade80; margin-top:2px; }}
    .mono {{ font-family:ui-monospace,SFMono-Regular,Consolas,monospace; font-size:12px; }}
    .muted {{ color:var(--muted); }}
    .review-box {{ border:1px solid var(--border); border-radius:8px; padding:8px 10px; font-size:13px; }}
    .review-box pre {{ white-space:pre-wrap; margin:8px 0 0 0; font-size:12px; color:var(--muted); }}
    footer {{ color:var(--muted); font-size:12px; margin-top:20px; text-align:center; }}
  </style>
</head>
<body>
  <div class="wrap">
    <div class="topbar">
      <div class="title">
        <span>美工 V6.1 视觉验收看板</span>
        <span class="badge {verdict_cls}">总判定：{html.escape(verdict)}</span>
      </div>
      <div class="kpi">
        <button class="pill active" onclick="filterCards('all', this)">全部 ({len(report['images'])})</button>
        <button class="pill" onclick="filterCards('pass', this)">PASS ({counts['PASS']})</button>
        <button class="pill" onclick="filterCards('fail', this)">FAIL ({counts['FAIL']})</button>
        <button class="pill" onclick="filterCards('pending', this)">待验 ({counts['待验']})</button>
        <button class="pill" onclick="document.body.classList.toggle('light')">切换明暗底</button>
      </div>
    </div>
    {''.join(cards_html)}
    <footer>核验时间：{html.escape(report['checked_at'])} · 清单：{html.escape(manifest_path.name)} · {html.escape(report['note'])}</footer>
  </div>
  <script>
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
        if (!p.textContent.includes('切换')) p.classList.toggle('active', p === btn);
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
    parser.add_argument("--no-embed", action="store_true", help="使用 URL 编码相对路径引用图片而不内嵌 Base64")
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
