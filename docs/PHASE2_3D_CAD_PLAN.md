# Phase 2 Detailed Implementation Plan: Incremental 3D CAD Upgrade & Token-Saver

> **Status**: Detailed Pre-Implementation Plan (No Production Code Written Yet)
> **Parent Blueprint**: [ROADMAP_NEXT_GEN_BLUEPRINT.md](./ROADMAP_NEXT_GEN_BLUEPRINT.md)
> **Target Baseline**: `v1.0.0-alpha+`

---

## 1. Current Bottlenecks & Design Philosophy

Inspection of `src/tools/stage_tools.py` (lines 496-680) and `src/web/static/js/prisma-3d-studio.js` (lines 320-388) reveals why Prisma can build a 3D model from scratch but struggles to **iteratively upgrade and refine** complex existing models:

1. **Full JSON Dump Bloat (`get_scene`)**: Currently `apply_incremental_3d_edit` (`action="get_scene"`, line 595) returns `json.dumps(scene)` with every `points` array (`lathe`, `extrude`, `tube`), every `keyframes` array, and every PBR material scalar. A 35-part model easily consumes 4,000-10,000 tokens per inspection.
2. **No World-Space Bounding Boxes**: `prisma-3d-studio.js` builds hierarchical `parent -> child` meshes (`meshMap[o.parent].add(mesh)`). Without world-space `bbox_min` / `bbox_max`, the AI cannot tell where a child part ends in world space, causing newly added accessories to float or clip.
3. **No Single-Part Drill-Down or Symmetry Clone**: Inspecting one curved part requires reading the whole scene, and creating symmetric left/right parts (wheels, arms, wings, ears) forces the AI to emit duplicate JSON blocks manually.
4. **Missing On-Demand Visual QA**: There is no way for the AI to request a 3D viewport PNG/JPEG snapshot on demand after finishing a multi-part upgrade.

**Core Philosophy**: Give the AI a **lightweight spatial index** (`summary=True` + World Bounding Boxes) for 90% of decisions, **lazy drill-down** (`get_part`) only when editing curves/animations, **1-call symmetry** (`clone_part`), and **on-demand visual QA** (`snapshot`) only when requested.

---

## 2. Step-by-Step Implementation Plan

### Step 2A: Compact Scene Manifest (`get_scene` Upgrade in `src/tools/stage_tools.py`)
- Add `summary: bool = True` parameter to `edit_3d_scene` (default `True` for `get_scene`, with `summary=False` preserved for raw JSON fallback).
- When `action == "get_scene"` and `summary=True`, return:
  - **Scene Header**: `title`, `part_count`, `duration`, `scene_bbox: [min_x, min_y, min_z]..[max_x, max_y, max_z]`.
  - **1-Line Part Manifest** per object:
    ```text
    arm_l | Left Arm | parent=torso | type=capsule | wpos=[0.85,1.20,0.00] | bbox=[0.65,0.70,-0.20]..[1.05,1.70,0.20] | metal(#94a3b8) | pts=0,kfs=2
    ```
  - Heavy fields (`points`, `keyframes`, `motion`, `metalness`, `roughness`, `opacity`) are omitted from the manifest and summarized only as counts (`pts=N,kfs=M`), cutting token usage by **70-85%**.

### Step 2B: Pure-Python Hierarchical World Bounding Box Solver (`_compute_world_bboxes`)
- Implement `_compute_world_bboxes(objects)` in `src/tools/stage_tools.py` (or a small helper module `src/tools/stage_3d_math.py` using stdlib `math` only):
  - Compute local extents for every supported geometry type (`box`, `rounded_box`, `sphere`, `cylinder`, `cone`, `capsule`, `torus`, `torus_knot`, `lathe` from `points`, `extrude` from `points` + `depth`, `tube` from `points`).
  - Walk `parent` chains with **cycle detection** (visited set) to compose translation `pos`, Euler `rot` (`[rx, ry, rz]`), and `scale` into `world_pos`, `world_bbox_min`, and `world_bbox_max`.
  - Return clean 2-decimal rounded coordinates so the AI can snap new parts flush (e.g., `attach_y = parent_bbox_max[1] + child_height / 2`).

### Step 2C: Lazy Drill-Down, Symmetry Clone & Safe Removal (`src/tools/stage_tools.py`)
1. **`action="get_part"`**:
   - Accept `part_id` or `label`.
   - Return the full raw JSON of that single part (including `points`, `keyframes`, `motion`, and computed `world_bbox`) without dumping sibling parts.
2. **`action="clone_part"`**:
   - Parameters (via `patch` or top-level args): `source_id` / `part_id`, `new_id`, `new_label`, `mirror_axis` (`"" | "x" | "y" | "z"`), `offset` (`[dx, dy, dz]`), `include_children` (`bool`, default `True`).
   - When `mirror_axis="x"`, negate `pos[0]`, invert yaw/roll rotations (`rot[1]`, `rot[2]`), and mirror `points` X-coordinates when applicable.
   - If `include_children=True`, recursively clone child parts and remap their `parent` to the newly generated `new_id`.
3. **Safe `remove_part`**:
   - Detect any child parts whose `parent == removed_id`.
   - Default behavior: reparent orphaned children to `removed.get("parent")` (adjusting `pos` to preserve world placement) and note the reparented IDs in the tool receipt; if `cascade=True`, delete the subtree cleanly.

### Step 2D: On-Demand 3D Viewport Snapshot QA (`action="snapshot"`)
- **Why On-Demand Only**: Taking a screenshot on every `add_parts` or `update_part` call wastes Vision tokens and slows down batch modeling. Capture ONLY when the AI explicitly calls `edit_3d_scene(action="snapshot", angle="iso|front|top|side")`.
- **Frontend Hook (`src/web/static/js/engine/stage-3d-scene-io.js` & `src/web/static/js/prisma-3d-studio.js`)**:
  - Add a lightweight `capture3DSnapshot(angle)` helper inside `prisma-3d-studio.js` that positions the camera preset (if requested), forces one synchronous `renderer.render(scene, camera)` tick right before `canvas.toDataURL('image/jpeg', 0.82)` (avoiding blank WebGL buffers even when `preserveDrawingBuffer` is `false`), and posts the JPEG to `POST /api/stage/3d/snapshot`.
- **Backend Bridge (`src/web/routes/workspace_data_api.py` + `react_loop.py`)**:
  - `edit_3d_scene(action="snapshot")` emits an SSE `stage_3d_snapshot_request` event with a `request_id` and waits (up to 4s) for the active Stage client to upload the frame; if no browser Stage is open, fail gracefully with a clear text message (`"No active 3D Stage viewport open; rely on world_bbox manifest"`).
  - Reuse Phase 1's Canonical IR `role: "user"` frame injection (`images` + sliding window) so the AI visually inspects the model without polluting `role: "tool"`.

### Step 2E: `Work Scratchpad` & `Memory Pyramid` Hygiene
- Keep `edit_3d_scene` return strings concise and structured:
  - `add_parts`: list only new `part_id`s and updated `part_count` (never echo full JSON).
  - `update_part`: list only patched field names and updated `world_bbox`.
- Ensure `Work Scratchpad` rollups preserve the model's `title` and `part_count` across long 15+ turn CAD sessions.

### Step 2F: Dedicated CAD Upgrade Skill (`skills/3d_cad_upgrade/SKILL.md`)
- **Mandatory 4-Step Workflow**:
  1. `get_scene(summary=True)` to inspect existing `part_id`s and `world_bbox` bounds.
  2. `get_part(part_id=...)` only if modifying `points` or `keyframes` of an existing part.
  3. Apply incremental edits (`add_parts`, `update_part`, `clone_part`, `set_animation`).
  4. Optional `snapshot` QA check after a major structural pass.
- **Hard Rules**:
  - **NEVER** call `action="create"` when the user asks to upgrade, detail, repaint, or add parts to an existing model.
  - Always attach movable sub-assemblies via `parent` so `keyframes` / `motion` animate the whole limb/wheel assembly together.

---

## 3. Potential Problems & Mitigation Matrix

| # | Potential Problem | Root Cause | Mitigation & Design Solution |
|---|---|---|---|
| 1 | **World Bounding Box Mismatch vs Three.js** | Python Euler rotation order or `lathe`/`extrude` bounds differ slightly from Three.js `Box3`. | Match Three.js default `'XYZ'` intrinsic Euler order in `_compute_world_bboxes()` and include a small tolerance note (`~0.01` units); verify against known Three.js test cases. |
| 2 | **Cyclic `parent` References** | AI accidentally sets `A.parent = B` and `B.parent = A` (or `A.parent = A`). | Reject self-parenting and cycle-forming patches inside `update_part` / `add_parts` with an actionable `ERROR:` message, and guard `_compute_world_bboxes()` with a `visited` set. |
| 3 | **Blank WebGL `toDataURL()` Capture** | Three.js `WebGLRenderer` clears the drawing buffer after compositing when `preserveDrawingBuffer` is `false`. | Call `renderer.render(scene, camera)` immediately before `canvas.toDataURL('image/jpeg', 0.82)` inside the same synchronous JS frame. |
| 4 | **`snapshot` Called When Stage UI Is Closed / Headless** | User is chatting via Telegram or CLI without an open Web UI Stage tab. | Timeout cleanly after 3-4 seconds and return a non-fatal text fallback telling the AI to verify alignment via `get_scene(summary=True)` `world_bbox` instead of retrying `snapshot`. |
| 5 | **Accidental `action="create"` Overwrite** | Model forgets and calls `create` mid-upgrade, wiping out 30 existing parts. | Add a soft guard in `apply_incremental_3d_edit`: if `len(objs) >= 3` and `act == "create"` without `confirm_overwrite=True`, warn or require explicit `confirm_overwrite=True` (configurable, while keeping backward compatibility for explicit fresh-scene resets). |
| 6 | **Orphaned Children After `remove_part`** | Deleting a parent chassis leaves wheels/turrets pointing to a nonexistent `parent` ID. | Reparent children to `removed.parent` by default (converting local `pos` to preserve world position) or support `cascade=True`. |
| 7 | **Mirroring `lathe` / Asymmetric `extrude` Parts** | Negating `pos[0]` alone does not mirror an asymmetric `extrude` wing or angled bracket. | In `clone_part`, mirror both `pos[0]` and `rot[1]/rot[2]`, and flip `points` X-coordinates when `mirror_axis="x"` on `extrude`/`tube`. |

---

## 4. Verification & CI Compliance Plan

1. **Unit Tests (`tests/test_voice_and_3d_stage.py` or dedicated suite)**:
   - `get_scene(summary=True)` omits `points`/`keyframes` and stays under strict character/token budget vs `summary=False`.
   - `_compute_world_bboxes()` accurately resolves 2-level and 3-level `parent` hierarchies and rejects cycles.
   - `get_part` returns full geometry for 1 part only.
   - `clone_part(mirror_axis="x", include_children=True)` mirrors coordinates, rotations, and child `parent` references cleanly.
   - `remove_part` reparents orphans cleanly (and `cascade=True` removes subtree).
   - `snapshot` degrades gracefully when no browser viewport responds.
2. **CI Quality Gate (`python3 scripts/quality_gate.py`)**:
   - Pure English in `docs/` and `skills/`.
   - Silent-except count strictly `<= 135`.
   - Zero `'gemini-2.5'` references in `src/`.
