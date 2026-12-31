# Meigong Agent Skills V6.0

> [中文文档](README.md) · [Changelog](CHANGELOG.md) · [Evaluation Benchmark](evals/evals.json)

An open-source, production-grade **Industrial & E-Commerce Visual Production Agent Skills Suite** built on the [agentskills.io](https://agentskills.io) specification.  
Meigong separates **Product Fact Truth**, **Bold Commercial Art Direction**, and **Measured Conversion**, pairing 8 focused skills with a deterministic QA CLI, prompt compliance linter, multi-platform exporter, and an interactive single-file HTML Visual QA Dashboard.

---

## Included Skills (8 Modular Skills)

| Skill | Responsibility | Key Capabilities |
| :--- | :--- | :--- |
| [`meigong`](meigong/SKILL.md) | **Visual Orchestrator** | End-to-end coordination, visual intelligence matrix lookup, prompt linting, dual-role engine routing, hash-bound release gate, and HTML QA dashboard |
| [`meigong-product-retouch`](meigong-product-retouch/SKILL.md) | **2K Studio White-BG Retouch** | Realistic brushed metal & dry matte black preservation, soft physical contact shadows, automated white-border purity & subject fill-ratio verification |
| [`meigong-main-image`](meigong-main-image/SKILL.md) | **Multi-Platform Main Images** | Search-intent hero selection, subject-typography integration, substitution test, platform safe-zone overlay, and 1:1 / 3:4 mobile blind comparison |
| [`meigong-detail-page`](meigong-detail-page/SKILL.md) | **Detail Page Storytelling** | Mis-purchase risk sequencing, light-dark rhythm, direct factory PDF vector extraction, Taobao PC 1500px HD & Amazon A+ modules |
| [`meigong-sku-card`](meigong-sku-card/SKILL.md) | **SKU Spec Cards** | Full model/P/N hierarchy, millimeter `scale_group` proportion verification, `--crop-center` anti-swap-text dedup |
| [`meigong-photo-replacement`](meigong-photo-replacement/SKILL.md) | **Photo Replacement & Local Edit** | Explicit reference role isolation, enforced Keep Clause linting, 2-hop cap, lossless PNG 0-pixel outside-mask verification |
| [`meigong-technical-visual`](meigong-technical-visual/SKILL.md) | **Technical Diagrams & Cutaways** | Official vector priority, strict photo vs. schematic labeling, transparent cutout + clean HTML/SVG leader lines, bidirectional arrow verification |
| [`meigong-video`](meigong-video/SKILL.md) | **Product Video Director** | Validate hardest buyer-evidence shot first, shared Fact Sheet sync, 9:16 TikTok/Douyin safe zones, FFmpeg QA & cut-only timeline checker |

---

## 1-Command Cross-Platform Installation

Supports **Claude Code**, **OpenAI Codex**, **Antigravity**, **Cursor**, **Windsurf**, **Gemini CLI**, and **OpenClaw**:

```bash
# Install all 8 skills via zero-dependency installer
python3 scripts/install.py --target claude --scope user --skills all
python3 scripts/install.py --target codex --scope user --skills all
python3 scripts/install.py --target antigravity --scope project --skills all
python3 scripts/install.py --target cursor --scope project --skills meigong meigong-main-image
```

Claude Code Marketplace & `.agents/plugins/marketplace.json` manifests are bundled at repository root.

---

## Unified Deterministic CLI (Pillow Only — Zero NumPy Required for Static Suite)

```bash
python3 -m pip install "Pillow>=10.0.0"

# Query structured Visual Intelligence Matrix (category x material x platform)
python3 meigong/scripts/meigong_cli.py recommend --category valve --material copper --platform amazon

# Pre-flight prompt compliance linter (placeholders, platform UI leaks, ad-law claims, Keep Clause)
python3 meigong/scripts/meigong_cli.py lint-prompt --text "..." --mode edit --protected "BrandName" --fix

# White-background purity, UV x1.55/1.35 preview, 400% macro plate, and safe-zone overlay
python3 meigong/scripts/meigong_cli.py check master.png --size 2048x2048 --white-bg --fill-range 0.55:0.90 --uv-out qa/uv.jpg
python3 meigong/scripts/meigong_cli.py macro candidate.png --ref source.jpg --out qa/macro.png
python3 meigong/scripts/meigong_cli.py safe-zone candidate.png --platform tiktok --out qa/safe-tiktok.png

# Hash-bound release gate + self-contained interactive HTML Visual QA Dashboard
python3 meigong/scripts/meigong_cli.py release init --out work/task/release.json gallery/
python3 meigong/scripts/meigong_cli.py release prep work/task/release.json
python3 meigong/scripts/meigong_cli.py release check work/task/release.json
python3 meigong/scripts/meigong_cli.py release report work/task/release.json

# Multi-platform deterministic export with SHA-256 manifest
python3 meigong/scripts/meigong_cli.py export masters/ --out delivery/v1 --presets taobao_main_1_1 amazon_main shopify_square
```

---

## Validation, Tests & Evaluation Benchmark

```bash
python3 scripts/validate_skills.py
python3 -m unittest discover -s meigong/tests -v
python3 -m unittest discover -s meigong-video/tests -v
python3 scripts/run_evals.py
```

Licensed under [MIT](LICENSE).
