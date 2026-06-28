# cube-parity-detector — Rubik's Cube parity detector

A command-line tool that diagnoses physically impossible Rubik's cube states: it
tells you **which edge or corner piece was inserted incorrectly** after manual
disassembly, and gives you the solution moves to apply once the piece is fixed.

## The problem it solves

If you take a Rubik's cube apart and reassemble it randomly, there is a 1-in-12
chance the result is unsolvable. Standard solvers (including kociemba) just say
"invalid cube" — they don't tell you *why* or *what to fix*. This tool identifies
the specific parity violation:

- A single **flipped edge** (inserted 180° rotated)
- A single **twisted corner** (inserted rotated 120° CW or CCW)
- Combinations of the above (up to two simultaneous violations)

## How it works

1. **Normalize** the 54-character input into kociemba face-letter notation,
   detecting the color→face mapping from the six center facelets.
2. **Try `kociemba.solve()`**. If it succeeds, the cube is already solvable and
   the solution is printed immediately.
3. If the cube is unsolvable, run an **escalating parity search**:
   - Level 1 — single flipped edge (swap two facelets of each mis-oriented edge)
   - Level 2 — single twisted corner (rotate each corner's three facelets CW/CCW)
   - Level 3 — one flipped edge + one twisted corner
   - Level 4 — two flipped edges (all 66 pairs)
   - Level 5 — two twisted corners (all 28 pairs × 4 direction combos)
4. The first candidate that produces a valid solve is reported with plain-English
   instructions for how to remove and reinsert the piece.

## Installation

```bash
git clone https://github.com/your-username/cube-solver.git
cd cube-solver
```

No package installation is required — `flip_detector.py` is a single self-contained
script. The `kociemba/` directory is a vendored copy of the solver (see
[Dependencies](#dependencies) below).

**Optional:** install ruff for linting/formatting:

```bash
pip install ruff
```

## Usage

```bash
# Analyze a specific cube state
python flip_detector.py <cube_string>

# Guided face-by-face interactive input
python flip_detector.py

# Run the built-in flipped-edge example
python flip_detector.py --demo

# Verify the internal facelet map is correct
python flip_detector.py --self-test
```

## Input format

A 54-character string representing every sticker on the cube, read face by face
in the order **U R F D L B** (Up, Right, Front, Down, Left, Back). Within each
face, stickers are read left-to-right, top-to-bottom:

```
Face layout (9 chars, 0-indexed):
  0 1 2
  3 4 5   ← position 4 is the center
  6 7 8

Full string indices:
  U: 0–8   R: 9–17   F: 18–26   D: 27–35   L: 36–44   B: 45–53
```

You can use **any six single-character symbols** for the six colors — the tool
detects which symbol belongs to which face by reading the center facelets
(positions 4, 13, 22, 31, 40, 49). Standard Kociemba face-letter notation
(`U R F D L B`) is also accepted.

**Example — solved cube, standard colors W Y R O G B:**

```
WWWWWWWWWRRRRRRRRRGGGGGGGGGYYYYYYYYYOOOOOOOOOBBBBBBBBB
```

## Example output

```
$ python flip_detector.py --demo
=== Demo: solved cube with UF edge physically flipped ===
Input string: WWWWWWWGWRRRRRRRRRGRGGGGGGGYYYYYYYYYOOOOOOOOOBBBBBBBBB
...

❌ Cube is unsolvable as entered — searching for parity violation...

ℹ️  1 edge(s) with wrong orientation: UF

✅ Flipped edge: Top-Front (UF)
   Top sticker: G (Green)  |  Front sticker: W (White)
   G (Green) belongs on Front, W (White) belongs on Top
   → Remove the Top-Front edge piece and reinsert it rotated 180°

🔧 Cube is fully solved after the fix (no further moves needed)
```

## Dependencies

The only external dependency is **[kociemba](https://github.com/muodov/kociemba)**,
a Python binding for Herbert Kociemba's two-phase Rubik's cube solver.

`pip install kociemba` fails on Windows with Python 3.13+ because there is no
pre-built wheel and the C extension requires MSVC. To work around this, the
`kociemba/` directory contains a manually extracted copy of the package placed
next to `flip_detector.py`. At import time `kociemba/__init__.py` tries the C
extension (`ckociembawrapper`); when that import fails it automatically falls back
to the pure-Python `pykociemba` implementation. **Do not delete or move
`kociemba/`.**

On Linux/macOS or Windows with a C compiler, `pip install kociemba` works fine and
the system-installed package takes precedence.

## License

This project is licensed under the **GNU General Public License v3.0**.
See the [LICENSE](LICENSE) file for details.
