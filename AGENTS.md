# Agent & Contributor Guidelines (`tiaotiaoba/meigong`)

Guidelines for human contributors and AI coding agents modifying this repository.

## Core Engineering Rules

1. **Pillow-Only Static Guarantee**: Everything under `meigong/scripts/` and `scripts/` must run on Python 3.10+ with **only `Pillow>=10.0.0`** (plus stdlib). Do **not** introduce `numpy`, `PyYAML`, `cv2`, or third-party HTTP SDKs into the static core. Optional `numpy` is strictly scoped to `meigong-video/scripts/video_qa.py` via the `[video]` extra in `pyproject.toml`.
2. **Single Source of Truth**:
   - Platform IDs, aliases, and safe-zone geometry live exclusively in [`meigong/assets/visual_matrix.json`](meigong/assets/visual_matrix.json).
   - Shared static Python helpers (`load_font`, `sha256_file`, `resolve_path`, `collect_images`, `has_non_opaque_alpha`, `composite_to_rgb`, `render_uv_image`) live in [`meigong/scripts/_common.py`](meigong/scripts/_common.py).
   - Canonical `mobile_blind.py` lives in [`meigong/scripts/mobile_blind.py`](meigong/scripts/mobile_blind.py); `meigong-main-image/scripts/mobile_blind.py` is a thin compatibility shim.
3. **Honest Claim Calibration**: Never commit uncalibrated perfection claims (`"100%还原"`, `"零差异"`, `"无损导出"` for JPEG/WebP presets, or calling static keyword checks an "LLM agent evaluation"). Keep `TESTING.md` updated with actual verified host/tool states.
4. **No Legacy V4 Rule Drift**: Files under `docs/archive/v4-references/` and `V4.2_CHANGELOG.md` are historical archives. Never copy V4 rules (e.g., local cutout white-bg retouching, `"去黑影"` negative prompts) into active V6.1 skills or `openai.yaml` files.
5. **No Autonomous Merges / Paid Calls**: Skills never authorize paid API calls, credit spend, or publishing without explicit user approval in the active turn. Open PRs only when requested by the user.

## Required Verification Before PR

```bash
python3 scripts/validate_skills.py
python3 -m unittest discover -s meigong/tests -v
python3 -m unittest discover -s meigong-video/tests -v
python3 scripts/run_evals.py
```

When touching `pyproject.toml` or `meigong/scripts/meigong_cli.py`, also verify editable installation in a clean virtual environment (`pip install --no-deps -e . && meigong-qa recommend --list`).
