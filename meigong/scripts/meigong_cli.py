"""美工 Skills V6.0 统一命令行工具（Meigong Unified CLI）。

一站式整合所有确定性工具与视觉决策查询：
  recommend   按品类/材质/平台查询结构化视觉决策矩阵（visual_matrix.json）
  contact     生成带清晰度/分辨率体检的素材总览图与 CSV/JSON 清单
  lint-prompt 发图前提示词预检（占位符/平台UI泄露/广告法违禁词/Keep Clause/原生刻字保护）
  check       单图机械检查、纯白底纯度检验、UV 提亮检视、像素锁校验与并排图
  macro       生成 400% 微距放大对比板
  safe-zone   叠加平台（taobao/pdd/amazon/tiktok/xiaohongshu）安全区与角标遮挡参考线
  dedup       套图结构与颜色查重（支持 SKU 卡中心裁切比对）
  blind       生成手机端 160/240px 匿名盲排对照板（支持 1:1 与 3:4 竖图）
  board       0.5 秒生成「大图 + 240px 手机搜索」多方案极速对比板（快审档核心）
  release     放行清单管理（init / revise / prep / check / report）
  dashboard   生成交互式单文件 HTML 视觉验收看板
  export      多平台一键无损/高清规范导出与 SHA-256 交付清单

用法：
  python meigong/scripts/meigong_cli.py <子命令> [参数...]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_ROOT = SCRIPT_DIR.parent
REPO_ROOT = SKILL_ROOT.parent
MAIN_IMAGE_SCRIPTS = REPO_ROOT / "meigong-main-image" / "scripts"

for p in (SCRIPT_DIR, MAIN_IMAGE_SCRIPTS):
    if p.is_dir() and str(p) not in sys.path:
        sys.path.insert(0, str(p))


def _find_entry(mapping: dict, query: str) -> tuple[str | None, dict | None]:
    q = query.strip().casefold()
    if not q:
        return None, None
    for key, val in mapping.items():
        if q == key.casefold():
            return key, val
        aliases = [str(a).casefold() for a in val.get("aliases", [])]
        label = str(val.get("label", "")).casefold()
        if q in aliases or q in label or any(a in q or q in a for a in aliases):
            return key, val
    return None, None


def cmd_recommend(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="meigong recommend", description="查询结构化工业品与电商视觉决策矩阵")
    parser.add_argument("--category", default="", help="品类关键词（如 hvac_valve / 膨胀阀 / 扩管器 / 接头 / 排水泵 / 套装 / 通用电商）")
    parser.add_argument("--material", default="", help="材质关键词（如 copper / 紫铜 / 黑塑料 / 不锈钢 / 玻璃 / 线缆）")
    parser.add_argument("--platform", default="", help="目标平台（如 taobao_tmall / pdd / jd_1688 / amazon / tiktok_shop / shopify_dtc / xiaohongshu）")
    parser.add_argument("--list", action="store_true", help="列出所有可用类别、材质与平台键名")
    args = parser.parse_args(argv)

    matrix_path = SKILL_ROOT / "assets" / "visual_matrix.json"
    matrix = json.loads(matrix_path.read_text(encoding="utf-8"))

    if args.list:
        out = {
            "categories": {k: v["label"] for k, v in matrix["categories"].items()},
            "materials": {k: v["label"] for k, v in matrix["materials"].items()},
            "platforms": {k: v["label"] for k, v in matrix["platforms"].items()},
            "spaces": {k: v["name"] for k, v in matrix["spaces"].items()},
        }
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0

    result: dict = {"query": {"category": args.category, "material": args.material, "platform": args.platform}}
    if args.category:
        ck, cv = _find_entry(matrix["categories"], args.category)
        if cv:
            result["category"] = {"id": ck, **cv}
            result["recommended_spaces"] = [
                {"id": sid, **matrix["spaces"][sid]}
                for sid in cv.get("recommended_spaces", [])
                if sid in matrix["spaces"]
            ]
        else:
            result["category"] = {"matched": False, "available": list(matrix["categories"].keys())}
    if args.material:
        mk, mv = _find_entry(matrix["materials"], args.material)
        result["material"] = {"id": mk, **mv} if mv else {"matched": False, "available": list(matrix["materials"].keys())}
    if args.platform:
        pk, pv = _find_entry(matrix["platforms"], args.platform)
        result["platform"] = {"id": pk, **pv} if pv else {"matched": False, "available": list(matrix["platforms"].keys())}

    if not any((args.category, args.material, args.platform)):
        result["hint"] = "请传入 --category / --material / --platform，或使用 --list 查看全量索引"
        result["spaces"] = matrix["spaces"]

    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if not args or args[0] in ("-h", "--help"):
        print(__doc__)
        return 0

    cmd, rest = args[0], args[1:]
    if cmd == "recommend":
        return cmd_recommend(rest)
    if cmd == "contact":
        import contact_sheet
        return contact_sheet.main(rest)
    if cmd == "lint-prompt":
        import prompt_lint
        return prompt_lint.main(rest)
    if cmd == "check":
        import check_image
        return check_image.main(rest)
    if cmd == "macro":
        import macro_compare
        return macro_compare.main(["macro", *rest])
    if cmd == "safe-zone":
        import macro_compare
        return macro_compare.main(["safe-zone", *rest])
    if cmd == "dedup":
        import set_dedup
        return set_dedup.main(rest)
    if cmd == "blind":
        try:
            import mobile_blind
        except ImportError:
            print("未找到 meigong-main-image/scripts/mobile_blind.py", file=sys.stderr)
            return 2
        return mobile_blind.main(rest)
    if cmd == "board":
        import quick_board
        return quick_board.main(rest)
    if cmd == "release":
        import release_check
        return release_check.main(rest)
    if cmd == "dashboard":
        import qa_dashboard
        return qa_dashboard.main(rest)
    if cmd == "export":
        import export_pack
        return export_pack.main(rest)

    print(f"未知子命令：{cmd}\n\n{__doc__}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
