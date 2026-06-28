# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Running the tool

```bash
python flip_detector.py <cube_string>   # analyse a specific state
python flip_detector.py                 # interactive face-by-face prompt
python flip_detector.py --demo          # built-in flipped-edge example
python flip_detector.py --self-test     # verify the internal facelet map
```

## Dependency note

`pip install kociemba` fails on Windows with Python 3.13+ (no pre-built wheel, requires MSVC). The `kociemba/` directory is a manually extracted copy of the package placed next to `flip_detector.py`. At import time `kociemba/__init__.py` tries the C extension (`ckociembawrapper`); when that import fails it automatically falls back to the pure-Python `pykociemba` implementation. Do not delete or move `kociemba/`.

## Architecture

The entire project is a single file: `flip_detector.py`. The `kociemba/` directory is a vendored dependency, not project source.

### Input pipeline (`flip_detector.py`)

1. **`normalize(cube_string)`** — accepts any 6-symbol color string (e.g. `W Y R O G B`) or Kociemba face-letter notation (`U R F D L B`). Detects the face-to-color mapping from the six center facelets (indices 4, 13, 22, 31, 40, 49) and returns a `URFDLB`-notation string for kociemba.

2. **`_validate_pieces()`** — checks for duplicate edge or corner pieces (catches mis-typed colors before calling kociemba).

3. **`detect_flipped_edge()`** — main logic. Passes the normalized string to `kociemba.solve()`; if it throws, the cube is unsolvable and the function runs an escalating parity search:
   - Level 1: single flipped edge (swap the two facelets of each bad-oriented edge, try solve)
   - Level 2: single twisted corner (CW/CCW rotate each corner's facelets, try solve)
   - Level 3: one flipped edge + one twisted corner
   - Level 4: two flipped edges (all pairs from `EDGES`)
   - Level 5: two twisted corners (all pairs from `CORNERS`)

### Key data structures

- **`EDGES`** — 12 tuples of `(name, idx0, idx1)` verified against Kociemba `edgeFacelet`. The face containing `idx0` is the primary face in Kociemba orientation notation.
- **`CORNERS`** — 8 tuples of `(name, idx0, idx1, idx2)` matching Kociemba `cornerFacelet` order (URF UFL ULB UBR DFR DLF DBL DRB).
- **`_VALID_PIECE_COLORS`** — the 12 canonical `(face0, face1)` pairs that define a correctly-oriented edge in Kociemba's convention. Used by `_edge_orientation()` to detect flipped edges without brute-force.

### Face layout convention

```
String order: U(0–8) R(9–17) F(18–26) D(27–35) L(36–44) B(45–53)
Within each face (row-major, 0-indexed):  0 1 2 / 3 4 5 / 6 7 8
Center facelets: 4 13 22 31 40 49
```

### Interactive mode

`interactive_input()` prompts for each face in a human-friendly order (U F R D L B with orientation hints), validates center colors per face, shows a colored 3×3 grid for confirmation, then assembles the 54-char string in `URFDLB` order.

## Working principles (Karpathy)

These guidelines bias toward caution over speed. For trivial tasks, use judgment.

**Think before coding** — Don't assume. Don't hide confusion. Surface tradeoffs. Clarify ambiguous requirements before writing code; don't silently pick an interpretation and run with it.

**Simplicity first** — Minimum code that solves the problem. Nothing speculative. No bloated abstractions, no unused scaffolding, no prep work for hypothetical future requirements.

**Surgical changes** — Touch only what you must. Clean up only your own mess. Don't alter comments or code outside the task's scope, especially code you don't fully understand.

**Goal-driven execution** — Define success criteria up front. Loop until verified. Transform vague instructions into measurable outcomes; if verification fails, loop back rather than declaring done.
