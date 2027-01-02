# Meigong Agent Skills V6.2.0

> [中文文档](README.md) · [Changelog](CHANGELOG.md) · [Testing Ledger](TESTING.md) · [Agent Guidelines](AGENTS.md) · [Contract Suite](evals/evals.json)

An open-source **Industrial & E-Commerce Visual Production Agent Skills Suite** built on the [agentskills.io](https://agentskills.io) specification and hardened with [Google Elephant-Goldfish Model (EGM)](https://github.com/google/elephant-goldfish-model) blind-review isolation.  
Meigong separates **Product Fact Truth (`fact-sheet.md`)**, **Persistent Visual Identity (`BRAND_DESIGN.md`)**, **7 Atomic Steering Commands**, and **Measured Conversion**, pairing 8 focused skills and a built-in read-only Goldfish reviewer with a deterministic QA CLI, prompt compliance linter, multi-platform exporter, and interactive HTML Visual QA Dashboard.

---

## Architecture

```mermaid
flowchart LR
  A["Raw Photos & Factory PDFs"] --> B["meigong-qa contact<br/>Sharpness & resolution triage"]
  B --> C["meigong-qa recommend & design<br/>Visual matrix + Fact Sheet + BRAND_DESIGN.md"]
  C --> D["Product Identity Lock + 5S+R<br/>meigong-qa lint-prompt"]
  D --> E["Dual-Role Engine & 7 Atomic Commands<br/>Explorer -> Precision 2K"]
  E --> F["Read-Only Goldfish Review + QA<br/>White-BG/Alpha · UV x1.55 · 400% Macro · Safe Zones · 160/240px Blind"]
  F --> G["Two-Phase Release Gate<br/>init -> prep -> fill & review -> prep -> check -> report"]
  G --> H["meigong-qa export<br/>11 Presets (anti-stretch) + SHA-256 Manifest"]
```

---

## Included Skills & Read-Only Reviewer

| Skill / Agent | Responsibility | Key Capabilities |
| :--- | :--- | :--- |
| [`meigong`](meigong/SKILL.md) | **Visual Orchestrator** | End-to-end coordination, `BRAND_DESIGN.md` visual constitution (`design init/lint/diff/prompt-block`), 7 atomic steering commands, matrix lookup, prompt linting, and HTML QA dashboard |
| [`meigong-product-retouch`](meigong-product-retouch/SKILL.md) | **2K Studio White-BG Retouch** | Realistic brushed metal & dry matte black preservation, soft physical contact shadows, opaque `#FFFFFF` purity & per-channel subject fill-ratio verification |
| [`meigong-main-image`](meigong-main-image/SKILL.md) | **Multi-Platform Main Images** | Search-intent hero selection, subject-typography integration, substitution test, aspect-aware safe-zone overlay, and 1:1 / 3:4 mobile blind comparison |
| [`meigong-detail-page`](meigong-detail-page/SKILL.md) | **Detail Page Storytelling** | Mis-purchase risk sequencing, light-dark rhythm, direct factory PDF vector extraction, Taobao PC 1500px HD & Amazon A+ modules |
| [`meigong-sku-card`](meigong-sku-card/SKILL.md) | **SKU Spec Cards** | Full model/P/N hierarchy, millimeter `scale_group` median & spread proportion checks, `--crop-center` anti-swap-text dedup |
| [`meigong-photo-replacement`](meigong-photo-replacement/SKILL.md) | **Photo Replacement & Local Edit** | Explicit reference role isolation, enforced Keep Clause linting, 2-hop cap, lossless PNG 0-pixel outside-mask verification |
| [`meigong-technical-visual`](meigong-technical-visual/SKILL.md) | **Technical Diagrams & Cutaways** | Official vector priority, strict photo vs. schematic labeling, transparent cutout + clean HTML/SVG leader lines, bidirectional arrow verification |
| [`meigong-video`](meigong-video/SKILL.md) | **Product Video Director** | Validate hardest buyer-evidence shot first, shared Fact Sheet sync, 9:16 TikTok/Douyin safe zones (`>=64px` right rail), FFmpeg QA & cut-only timeline checker |
| [`meigong-redteam-reviewer`](agents/meigong-redteam-reviewer.md) | **Goldfish Blind Reviewer** | Strictly read-only, fresh-context visual QA auditor (Claude adapter sets `omitClaudeMd: true`) enforcing Gate A & Gate B hard vetoes |

---

## 1-Command Cross-Platform Installation

Supports **Claude Code**, **OpenAI Codex**, **Antigravity**, **Cursor**, **Windsurf**, **Gemini CLI**, and **OpenClaw** (see [`TESTING.md`](TESTING.md) for verified vs. unverified host status):

```bash
# Install skills via zero-dependency installer (auto-includes `meigong` core for static specialists, excludes tests/)
python3 scripts/install.py --target claude --scope user --skills all
python3 scripts/install.py --target codex --scope user --skills all
python3 scripts/install.py --target antigravity --scope project --skills all
python3 scripts/install.py --target cursor --scope project --skills meigong-sku-card

# Optional: install the `meigong-qa` console entrypoint (Pillow only for static suite)
python3 -m pip install -e .
# Optional video extra (requires system ffmpeg/ffprobe on PATH):
python3 -m pip install -e ".[video]"
```

Standard root `plugin.json`, `.claude-plugin/`, `.codex-plugin/`, `.plugin/`, `.agents/plugins/marketplace.json`, and `.cursor-plugin/marketplace.json` manifests are bundled at repository root.

> **Safety Boundary**: Skills are local guidance and deterministic QA scripts. Installation never grants permission for paid API calls, credit spend, or publishing. `Magpie` / `gflow` mentioned in routing docs are optional custom gateway examples not bundled in this repository.

---

## Unified Deterministic CLI (Zero NumPy Required for Static Suite)

Run `meigong-qa` (after `pip install -e .`) or `python3 <skills_dir>/meigong/scripts/meigong_cli.py`:

```bash
# 1. Query structured Visual Intelligence Matrix (supports aliases like taobao, tmall, jd, 1688, tiktok, douyin, xhs)
meigong-qa recommend --category valve --material copper --platform amazon

# 1b. Two-layer BRAND_DESIGN.md constitution (init / WCAG 2.1 lint / regression diff / prompt-block)
meigong-qa design init work/BRAND_DESIGN.md --brand "Acme HVAC" --platform amazon
meigong-qa design lint work/BRAND_DESIGN.md
meigong-qa design prompt-block work/BRAND_DESIGN.md

# 2. Raw photo contact sheet & sharpness/resolution triage
meigong-qa contact work/contact.png raw_photos/

# 3. Pre-flight prompt compliance linter (placeholders, UI leaks, ad-law claims, Keep Clause, native text preservation)
meigong-qa lint-prompt --text "..." --mode edit --protected "BrandName" --fix

# 4. Opaque white-background purity, UV (brightness x1.55 + contrast x1.35), 400% macro plate, and safe-zone overlay
meigong-qa check master.png --size 2048x2048 --white-bg --fill-range 0.55:0.90 --uv-out qa/uv.jpg
meigong-qa macro candidate.png --ref source.jpg --out qa/macro.png
meigong-qa safe-zone cover_9x16.png --platform tiktok --out qa/safe-tiktok.png

# 5. Anti-duplicate check (--crop-center for SKU templates) & 160/240px anonymous mobile blind boards (1:1 & 3:4)
meigong-qa dedup sku_cards/ --threshold 0.85 --crop-center 0.65
meigong-qa blind --row old.png a.png b.png --out review/mobile-01

# 6. Two-phase hash-bound release gate + interactive HTML Visual QA Dashboard
meigong-qa release init --out work/task/release.json gallery/
meigong-qa release prep work/task/release.json    # Phase 1: generate UV previews & SHA-256 hashes
# Fill params (existing source file), ratio ([x0,y0,x1,y1] segments), and Goldfish review report path + hash, then:
meigong-qa release prep work/task/release.json    # Phase 2: render measure.jpg overlays
meigong-qa release check work/task/release.json
meigong-qa release report work/task/release.json   # Outputs release-dashboard.html

# 7. Multi-platform anti-stretch HD export with SHA-256 manifest (keep lossless masters; JPG/WebP presets are lossy)
meigong-qa export masters/ --out delivery/v1 --presets taobao_main_1_1 amazon_main shopify_square
```

---

## Validation, Tests & Deterministic Contract Suite

```bash
python3 scripts/validate_skills.py
python3 -m unittest discover -s meigong/tests -v
python3 -m unittest discover -s meigong-video/tests -v
python3 scripts/run_evals.py
```

Licensed under [MIT](LICENSE).
