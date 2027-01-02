# Testing & Harness Verification Ledger

Honest verification record extending Meigong's "verified vs. unverified" principle to repository packaging and multi-host compatibility.

## Automated CI Verification Matrix

| Suite | Environment | Dependencies | Command | Status |
| :--- | :--- | :--- | :--- | :--- |
| Spec, manifests, SVG XML, all-doc links & anchors, GFM tables | Ubuntu & Windows (Py 3.10 / 3.12) | Python stdlib only | `python3 scripts/validate_skills.py` | Verified locally (CI configured) |
| Static image QA, `BRAND_DESIGN.md` lint/diff, release gate, prompt linter, export, dashboard, installer | Ubuntu & Windows (Py 3.10 / 3.12) | `Pillow>=10.0.0` only (zero NumPy) | `python3 -m unittest discover -s meigong/tests -v` | Verified locally (CI configured) |
| Console entrypoint packaging | Ubuntu & Windows (Py 3.10 / 3.12) | `pip install --no-deps -e .` | `meigong-qa recommend --category 三通 --platform taobao` & `meigong-qa design lint meigong/assets/templates/BRAND_DESIGN.md` | Verified locally (CI configured) |
| Deterministic contract, matrix routing & E2E smoke suite | Ubuntu & Windows (Py 3.10 / 3.12) | `Pillow>=10.0.0` only | `python3 scripts/run_evals.py` | Verified locally (CI configured) |
| Video cut-only timeline checker | Ubuntu (Py 3.10 / 3.12) | Python stdlib (`ffprobe` optional for live media) | `python3 -m unittest discover -s meigong-video/tests -v` | Verified locally (CI configured) |
| Full video QA pipeline (`video_qa.py` synthetic MP4 + audio) | Ubuntu (Py 3.12) | `numpy>=1.24.0`, `Pillow>=10.0.0`, `ffmpeg`/`ffprobe` | `python3 -m unittest discover -s meigong-video/tests -v` | Verified locally (CI configured) |

## Multi-Host Installation & Runtime Status

| Host / Platform | Manifest / Install Path | Spec & Install Check | End-to-End Live Agent Session | Goldfish Fresh-Subagent Isolation |
| :--- | :--- | :--- | :--- | :--- |
| **Claude Code** | `.claude-plugin/marketplace.json`, `.claude-plugin/plugin.json`, `.claude-plugin/agents/meigong-redteam-reviewer.md`, `install.py --target claude` | Pass (manifest + installer unit test) | Not tested | Configured (`omitClaudeMd: true`, read-only tools); not trace-tested |
| **OpenAI Codex** | `plugin.json`, `.codex-plugin/plugin.json`, `.agents/plugins/marketplace.json`, `*/agents/openai.yaml`, `install.py --target codex` | Pass (manifest + installer unit test) | Not tested | Not tested |
| **Antigravity** | `.agents/plugins/marketplace.json`, `install.py --target antigravity` (`.agents/skills/`) | Pass (manifest + installer unit test) | Verified in repo audit workflow | Verified via stateless read-only research subagents |
| **Cursor** | `.cursor-plugin/marketplace.json`, `install.py --target cursor` | Pass (manifest + installer unit test) | Not tested | Not tested |
| **Windsurf** | `install.py --target windsurf` | Pass (installer unit test) | Not tested | Not tested |
| **Gemini CLI** | `install.py --target gemini` | Pass (installer unit test) | Not tested | Not tested |
| **OpenClaw** | `install.py --target openclaw` | Pass (installer unit test) | Not tested | Not tested |

> **Calibration Note**: `scripts/run_evals.py` verifies skill spec compliance, static contract keywords/forbidden patterns, matrix routing, prompt linting, and synthetic Python QA pipelines. Live LLM agent A/B behavioral runs (with-skill vs. without-skill) using the prompt scenarios in `evals/evals.json` remain `Not run` until executed with a live model harness.
