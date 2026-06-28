"""
flip_detector.py — Rubik's Cube flipped-edge detector

Detects a single physically-flipped edge piece (the parity violation that makes
a cube unsolvable) and prints which piece to pop out and reinsert, plus the
solution moves to apply afterwards.

USAGE
-----
  python flip_detector.py <cube_string>   # analyse a specific cube state
  python flip_detector.py                 # interactive prompt
  python flip_detector.py --demo          # run a built-in example
  python flip_detector.py --self-test     # sanity-check the internal facelet map

INPUT FORMAT
------------
A 54-character string representing the cube's sticker colours, read face by face
in the order  U R F D L B  (Up, Right, Front, Down, Left, Back).
Within each face, stickers are read left-to-right, top-to-bottom:

  face layout (9 chars each, 0-indexed):
    0 1 2
    3 4 5    ← position 4 is the face's centre
    6 7 8

  full string indices:
    U: 0–8   R: 9–17   F: 18–26   D: 27–35   L: 36–44   B: 45–53

You may use any 6 single-character colour symbols you like (e.g. W Y R O G B).
The tool detects which symbol belongs to which face by reading the six centre
facelets (positions 4, 13, 22, 31, 40, 49) — so the six centres must each show
a different colour.  Kociemba face-letter notation (U R F D L B) is also accepted
and is treated as the identity mapping.

Example (solved cube, standard colours W Y R O G B):
  WWWWWWWWWRRRRRRRRRGGGGGGGGGYYYYYYYYYOOOOOOOOOBBBBBBBBB

DEPENDENCIES
------------
Requires the `kociemba` package (pip install kociemba).  If the C extension
cannot be compiled (e.g. no MSVC on Windows), the bundled pure-Python fallback
`pykociemba` is used automatically — place the `kociemba/` directory next to
this script.
"""

import io
import os
import sys
import warnings
from itertools import combinations

# Ensure emoji and Unicode output work on Windows terminals
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# Suppress kociemba import noise (missing C extension warning + print)
_saved_stdout = sys.stdout
sys.stdout = io.StringIO()
try:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        import kociemba
finally:
    sys.stdout = _saved_stdout

# Enable ANSI escape codes on Windows (no-op on other platforms)
if sys.platform == "win32":
    os.system("")

_A = {
    "W": "\033[97m",  # bright white
    "Y": "\033[93m",  # bright yellow
    "R": "\033[91m",  # bright red
    "O": "\033[38;5;208m",  # orange
    "G": "\033[92m",  # bright green
    "B": "\033[94m",  # bright blue
    "RST": "\033[0m",
    "BOLD": "\033[1m",
    "DIM": "\033[2m",
}
_VALID_INPUT = set("WYROGB")

# Human-friendly face order (with green front, white top)
# Each entry: (kociemba_letter, display_name, center_color, rotation_hint)
_FACE_SEQUENCE = [
    ("U", "TOP", "W", "White face is on top — tilt cube toward you to see it"),
    ("F", "FRONT", "G", "Green face is toward you"),
    ("R", "RIGHT", "R", "Rotate cube 90° clockwise so the right face is toward you"),
    ("D", "BOTTOM", "Y", "Look at the bottom face"),
    ("L", "LEFT", "O", "Rotate cube so the left face is toward you"),
    ("B", "BACK", "B", "Rotate cube to see the back face"),
]

FACE_ORDER = "URFDLB"
FACE_NAME = {
    "U": "Top",
    "R": "Right",
    "F": "Front",
    "D": "Bottom",
    "L": "Left",
    "B": "Back",
}
EDGE_LABEL = {
    "UF": "Top-Front",
    "UR": "Top-Right",
    "UL": "Top-Left",
    "UB": "Top-Back",
    "DF": "Bottom-Front",
    "DR": "Bottom-Right",
    "DL": "Bottom-Left",
    "DB": "Bottom-Back",
    "FR": "Front-Right",
    "FL": "Front-Left",
    "BR": "Back-Right",
    "BL": "Back-Left",
}
COLOR_NAME = {
    "W": "White",
    "Y": "Yellow",
    "R": "Red",
    "O": "Orange",
    "G": "Green",
    "B": "Blue",
}

# Index of each face's center in the 54-char string (URFDLB order)
CENTERS = [4, 13, 22, 31, 40, 49]

# Canonical edge facelet pairs: (edge_name, U/R/F/D/L/B-side index, other-side index)
# Verified against Kociemba edgeFacelet definitions.
# Face offsets: U=0 R=9 F=18 D=27 L=36 B=45; within each face positions are 0-8 (row-major).
EDGES = [
    ("UF", 7, 19),  # U bottom-mid, F top-mid
    ("UR", 5, 10),  # U mid-right, R top-mid
    ("UL", 3, 37),  # U mid-left, L top-mid
    ("UB", 1, 46),  # U top-mid, B top-mid
    ("DF", 28, 25),  # D top-mid, F bottom-mid
    ("DR", 32, 16),  # D mid-right, R bottom-mid
    ("DL", 30, 43),  # D mid-left, L bottom-mid
    ("DB", 34, 52),  # D bottom-mid, B bottom-mid
    ("FR", 23, 12),  # F mid-right, R mid-left
    ("FL", 21, 41),  # F mid-left, L mid-right
    ("BR", 48, 14),  # B mid-left (=R side when viewed from back), R mid-right
    ("BL", 50, 39),  # B mid-right (=L side when viewed from back), L mid-left
]

# Corner facelet triples: (corner_name, primary_face_idx, secondary_idx, tertiary_idx)
# Order matches Kociemba cornerFacelet: URF UFL ULB UBR DFR DLF DBL DRB
CORNERS = [
    ("URF", 8, 9, 20),  # U bottom-right, R top-left,    F top-right
    ("UFL", 6, 18, 38),  # U bottom-left,  F top-left,    L top-right
    ("ULB", 0, 36, 47),  # U top-left,     L top-left,    B top-right
    ("UBR", 2, 45, 11),  # U top-right,    B top-left,    R top-right
    ("DFR", 29, 26, 15),  # D top-right,    F bottom-right, R bottom-left
    ("DLF", 27, 44, 24),  # D top-left,     L bottom-right, F bottom-left
    ("DBL", 33, 53, 42),  # D bottom-left,  B bottom-right, L bottom-left
    ("DRB", 35, 17, 51),  # D bottom-right, R bottom-right, B bottom-left
]

CORNER_LABEL = {
    "URF": "Top-Right-Front",
    "UFL": "Top-Front-Left",
    "ULB": "Top-Left-Back",
    "UBR": "Top-Back-Right",
    "DFR": "Bottom-Front-Right",
    "DLF": "Bottom-Left-Front",
    "DBL": "Bottom-Back-Left",
    "DRB": "Bottom-Right-Back",
}


def normalize(cube_string):
    """
    Accept a 54-char color-letter string (e.g. W/Y/R/O/G/B) or URFDLB face notation.
    Returns (face_string, original) where face_string uses URFDLB letters for kociemba.
    Raises ValueError with a clear message on invalid input.
    """
    s = cube_string.strip()
    if len(s) != 54:
        raise ValueError(f"Expected 54 characters, got {len(s)}")

    symbols = sorted(set(s))
    if len(symbols) != 6:
        raise ValueError(
            f"Expected exactly 6 distinct color symbols, got {len(symbols)}: {' '.join(symbols)}"
        )

    for sym in symbols:
        count = s.count(sym)
        if count != 9:
            raise ValueError(f"Symbol '{sym}' appears {count} times, expected 9")

    center_colors = [s[i] for i in CENTERS]
    if len(set(center_colors)) != 6:
        raise ValueError("The 6 center facelets must all be different colors")

    color_to_face = {color: face for color, face in zip(center_colors, FACE_ORDER)}
    face_string = "".join(color_to_face[c] for c in s)
    return face_string, s


def _try_solve(face_string):
    """Return solution string (may be empty for solved state), or None if unsolvable."""
    try:
        return kociemba.solve(face_string)
    except Exception:
        return None


def _face_of(idx):
    return FACE_ORDER[idx // 9]


def _clabel(char):
    """Return 'X (Name)' if color name is known, else just 'X'."""
    name = COLOR_NAME.get(char)
    return f"{char} ({name})" if name else char


# Kociemba edge orientation is 0 when (primary_sticker, secondary_sticker) matches
# one of the 12 canonical piece colour pairs; 1 when the pair is reversed.
# This works for any scrambled state, not just home-slot arrangements.
_VALID_PIECE_COLORS = frozenset(
    {
        ("U", "R"),
        ("U", "F"),
        ("U", "L"),
        ("U", "B"),
        ("D", "R"),
        ("D", "F"),
        ("D", "L"),
        ("D", "B"),
        ("F", "R"),
        ("F", "L"),
        ("B", "L"),
        ("B", "R"),
    }
)


def _edge_orientation(face_string, pos0, pos1):
    """0 = correctly oriented, 1 = flipped."""
    return 0 if (face_string[pos0], face_string[pos1]) in _VALID_PIECE_COLORS else 1


def _twist_corner(chars, i, j, k, cw):
    """Rotate corner in-place. CW: (a,b,c)→(c,a,b); CCW: (a,b,c)→(b,c,a). Returns chars."""
    a, b, c = chars[i], chars[j], chars[k]
    chars[i], chars[j], chars[k] = (c, a, b) if cw else (b, c, a)
    return chars


def _print_solution(sol):
    if sol:
        print(f"\n🔧 Solution after the fix: {sol}")
    else:
        print("\n🔧 Cube is fully solved after the fix (no further moves needed)")


def _report_edge(name, ei, ej, original):
    label = EDGE_LABEL[name]
    fi, fj = _face_of(ei), _face_of(ej)
    ci, cj = original[ei], original[ej]
    print(f"✅ Flipped edge: {label} ({name})")
    print(
        f"   {FACE_NAME[fi]} sticker: {_clabel(ci)}  |  {FACE_NAME[fj]} sticker: {_clabel(cj)}"
    )
    print(
        f"   {_clabel(ci)} belongs on {FACE_NAME[fj]}, {_clabel(cj)} belongs on {FACE_NAME[fi]}"
    )
    print(f"   → Remove the {label} edge piece and reinsert it rotated 180°")


def _report_corner(name, ci, cj, ck, original, cw):
    label = CORNER_LABEL[name]
    fi, fj, fk = _face_of(ci), _face_of(cj), _face_of(ck)
    oi, oj, ok_ = original[ci], original[cj], original[ck]
    dir_s = "clockwise" if cw else "counterclockwise"
    print(f"✅ Twisted corner: {label} ({name})")
    print(
        f"   {FACE_NAME[fi]}: {_clabel(oi)}  |  {FACE_NAME[fj]}: {_clabel(oj)}  |  {FACE_NAME[fk]}: {_clabel(ok_)}"
    )
    print(f"   → Remove the {label} corner piece and reinsert it rotated {dir_s}")
    print("      (looking at the corner from outside the cube)")
    print(
        "      If the solution doesn't fully solve the cube, try the opposite direction."
    )


def _validate_pieces(face_string, original):
    """Return list of error strings for duplicate edge or corner pieces; empty if valid."""
    errors = []
    seen_edges = {}
    for name, i, j in EDGES:
        key = tuple(sorted([face_string[i], face_string[j]]))
        color_desc = f"{original[i]}/{original[j]}"
        if key in seen_edges:
            prev = seen_edges[key]
            errors.append(
                f"Edge piece {key[0]}/{key[1]} appears twice: "
                f"at {prev['name']} ({prev['colors']}) and {name} ({color_desc})"
            )
        else:
            seen_edges[key] = {"name": name, "colors": color_desc}

    seen_corners = {}
    for name, i, j, k in CORNERS:
        key = tuple(sorted([face_string[i], face_string[j], face_string[k]]))
        color_desc = f"{original[i]}/{original[j]}/{original[k]}"
        if key in seen_corners:
            prev = seen_corners[key]
            errors.append(
                f"Corner piece {'/'.join(key)} appears twice: "
                f"at {prev['name']} ({prev['colors']}) and {name} ({color_desc})"
            )
        else:
            seen_corners[key] = {"name": name, "colors": color_desc}

    return errors


def detect_flipped_edge(cube_string):
    """
    Main entry point.  Given a 54-char cube string, print a diagnosis.

    First checks for impossible cube states (duplicate pieces — usually a
    mis-typed colour).  Then for unsolvable cubes it runs an escalating search:

    Level 1 — single flipped edge
    Level 2 — single twisted corner
    Level 3 — one flipped edge + one twisted corner
    Level 4 — two flipped edges
    Level 5 — two twisted corners
    """
    try:
        face_string, original = normalize(cube_string)
    except ValueError as e:
        print(f"Invalid input: {e}")
        return

    # ── Structural validation ──────────────────────────────────────────────
    piece_errors = _validate_pieces(face_string, original)
    if piece_errors:
        print("❌ Impossible cube state — duplicate pieces detected:")
        for err in piece_errors:
            print(f"   • {err}")
        print(
            "\n   Each of the 12 edge pieces and 8 corner pieces must appear exactly once."
        )
        print("   Please re-check your input — likely a mis-typed colour on one face.")
        return

    # ── Already solvable? ──────────────────────────────────────────────────
    sol = _try_solve(face_string)
    if sol is not None:
        print("✅ Cube is already solvable.")
        print(f"🔧 Solution: {sol if sol else '(already solved — no moves needed)'}")
        return

    print("❌ Cube is unsolvable as entered — searching for parity violation...\n")

    bad_edges = [
        (name, i, j)
        for name, i, j in EDGES
        if _edge_orientation(face_string, i, j) == 1
    ]
    if bad_edges:
        print(
            f"ℹ️  {len(bad_edges)} edge(s) with wrong orientation: "
            f"{', '.join(n for n, _, _ in bad_edges)}"
        )
    else:
        print("ℹ️  All edges have correct orientation.")
    print()

    # ── Level 1: single edge flip ──────────────────────────────────────────
    for e_name, ei, ej in bad_edges:
        trial = list(face_string)
        trial[ei], trial[ej] = trial[ej], trial[ei]
        sol = _try_solve("".join(trial))
        if sol is not None:
            _report_edge(e_name, ei, ej, original)
            _print_solution(sol)
            return

    # ── Level 2: single corner twist ──────────────────────────────────────
    for c_name, ci, cj, ck in CORNERS:
        for cw in (True, False):
            trial = _twist_corner(list(face_string), ci, cj, ck, cw)
            sol = _try_solve("".join(trial))
            if sol is not None:
                _report_corner(c_name, ci, cj, ck, original, cw)
                _print_solution(sol)
                return

    # ── Level 3: one flipped edge + one twisted corner ─────────────────────
    for e_name, ei, ej in bad_edges:
        for c_name, ci, cj, ck in CORNERS:
            for cw in (True, False):
                trial = list(face_string)
                trial[ei], trial[ej] = trial[ej], trial[ei]
                _twist_corner(trial, ci, cj, ck, cw)
                sol = _try_solve("".join(trial))
                if sol is not None:
                    dir_s = "clockwise" if cw else "counterclockwise"
                    fi, fj = _face_of(ei), _face_of(ej)
                    fci, fcj, fck = _face_of(ci), _face_of(cj), _face_of(ck)
                    print(
                        "✅ Two parity violations found (flipped edge + twisted corner):\n"
                    )
                    print(f"   Fix 1 — Flipped edge: {EDGE_LABEL[e_name]} ({e_name})")
                    print(
                        f"      {FACE_NAME[fi]}: {_clabel(original[ei])}  |  "
                        f"{FACE_NAME[fj]}: {_clabel(original[ej])}"
                    )
                    print("      → Remove and reinsert rotated 180°\n")
                    print(
                        f"   Fix 2 — Twisted corner: {CORNER_LABEL[c_name]} ({c_name}), "
                        f"rotated {dir_s}"
                    )
                    print(
                        f"      {FACE_NAME[fci]}: {_clabel(original[ci])}  |  "
                        f"{FACE_NAME[fcj]}: {_clabel(original[cj])}  |  "
                        f"{FACE_NAME[fck]}: {_clabel(original[ck])}"
                    )
                    print(
                        f"      → Remove and reinsert rotated {dir_s} "
                        f"(looking at the corner from outside the cube)"
                    )
                    print(
                        "      If the solution doesn't fully solve it, "
                        "try the opposite corner direction."
                    )
                    _print_solution(sol)
                    return

    # ── Level 4: two flipped edges ─────────────────────────────────────────
    for (n1, i1, j1), (n2, i2, j2) in combinations(EDGES, 2):
        trial = list(face_string)
        trial[i1], trial[j1] = trial[j1], trial[i1]
        trial[i2], trial[j2] = trial[j2], trial[i2]
        sol = _try_solve("".join(trial))
        if sol is not None:
            print("✅ Two flipped edges found:")
            print(f"   1. {EDGE_LABEL[n1]} ({n1}) — remove and reinsert rotated 180°")
            print(f"   2. {EDGE_LABEL[n2]} ({n2}) — remove and reinsert rotated 180°")
            _print_solution(sol)
            return

    # ── Level 5: two twisted corners ──────────────────────────────────────
    for (n1, ci1, cj1, ck1), (n2, ci2, cj2, ck2) in combinations(CORNERS, 2):
        for cw1 in (True, False):
            for cw2 in (True, False):
                trial = _twist_corner(list(face_string), ci1, cj1, ck1, cw1)
                _twist_corner(trial, ci2, cj2, ck2, cw2)
                sol = _try_solve("".join(trial))
                if sol is not None:
                    d1 = "clockwise" if cw1 else "counterclockwise"
                    d2 = "clockwise" if cw2 else "counterclockwise"
                    print("✅ Two twisted corners found:")
                    print(f"   1. {CORNER_LABEL[n1]} ({n1}) — reinsert rotated {d1}")
                    print(f"   2. {CORNER_LABEL[n2]} ({n2}) — reinsert rotated {d2}")
                    _print_solution(sol)
                    return

    print("⚠️  Could not identify the parity violation.")
    print(
        "   The cube may have swapped pieces (two identical-type pieces directly exchanged)."
    )
    print("   Please re-check the input carefully.")


def _self_test():
    """Assert all 24 edge facelets are distinct and none is a center."""
    all_facelets = [pos for _, i, j in EDGES for pos in (i, j)]
    centers = set(CENTERS)
    assert len(all_facelets) == 24, "Expected 24 edge facelets (12 edges × 2)"
    dups = [x for x in all_facelets if all_facelets.count(x) > 1]
    assert not dups, f"Duplicate facelets in EDGES map: {sorted(set(dups))}"
    overlap = set(all_facelets) & centers
    assert not overlap, f"Edge facelets overlap with centers: {overlap}"
    # Verify face assignment: facelet i must be on the expected face
    face_checks = {
        "UF": ("U", "F"),
        "UR": ("U", "R"),
        "UL": ("U", "L"),
        "UB": ("U", "B"),
        "DF": ("D", "F"),
        "DR": ("D", "R"),
        "DL": ("D", "L"),
        "DB": ("D", "B"),
        "FR": ("F", "R"),
        "FL": ("F", "L"),
        "BR": ("B", "R"),
        "BL": ("B", "L"),
    }
    for name, i, j in EDGES:
        expected_i, expected_j = face_checks[name]
        actual_i, actual_j = FACE_ORDER[i // 9], FACE_ORDER[j // 9]
        assert actual_i == expected_i, (
            f"Edge {name}: facelet {i} is on face {actual_i}, expected {expected_i}"
        )
        assert actual_j == expected_j, (
            f"Edge {name}: facelet {j} is on face {actual_j}, expected {expected_j}"
        )
    print(
        "✅ Self-test OK: all 24 edge facelets are distinct, non-center, and on correct faces"
    )


def build_demo():
    """Construct a known single-flipped-edge cube and run detect_flipped_edge on it."""
    # Solved cube in standard color notation: W=top, R=right, G=front, Y=bottom, O=left, B=back
    solved = "WWWWWWWWWRRRRRRRRRGGGGGGGGGYYYYYYYYYOOOOOOOOOBBBBBBBBB"
    # Flip the UF edge: swap positions 7 (U-side) and 19 (F-side)
    flip_name, flip_i, flip_j = EDGES[0]  # UF
    cube_list = list(solved)
    cube_list[flip_i], cube_list[flip_j] = cube_list[flip_j], cube_list[flip_i]
    demo_input = "".join(cube_list)

    print(f"=== Demo: solved cube with {flip_name} edge physically flipped ===")
    print(f"Input string: {demo_input}")
    print(
        f"(Positions {flip_i} and {flip_j} swapped: "
        f"'{solved[flip_i]}' ↔ '{solved[flip_j]}')\n"
    )
    detect_flipped_edge(demo_input)


def _c(letter):
    """Wrap a color letter in its ANSI color and a bold colored block."""
    code = _A.get(letter, "")
    return f"{code}{_A['BOLD']}[{letter}]{_A['RST']}"


def _face_label(color_letter, name):
    code = _A.get(color_letter, "")
    return f"{code}{_A['BOLD']}{name}{_A['RST']}"


def _print_grid(raw):
    """Print a colored 3×3 grid for a 9-char face string."""
    print()
    for row in range(3):
        cells = "  ".join(
            f"{_A.get(raw[row * 3 + col], '')}{_A['BOLD']}{raw[row * 3 + col]}{_A['RST']}"
            for col in range(3)
        )
        print(f"      {cells}")
    print()


def _color_legend():
    parts = []
    for letter, name in [
        ("W", "White"),
        ("Y", "Yellow"),
        ("R", "Red"),
        ("O", "Orange"),
        ("G", "Green"),
        ("B", "Blue"),
    ]:
        parts.append(f"{_A[letter]}{_A['BOLD']}{letter}{_A['RST']}={name}")
    return "  ".join(parts)


def interactive_input():
    """Guide the user face by face with colored prompts. Returns a 54-char cube string."""
    sep = f"{_A['DIM']}{'─' * 48}{_A['RST']}"

    print(f"\n{_A['BOLD']}{'═' * 48}")
    print("   RUBIK'S CUBE — ENTER YOUR CUBE STATE")
    print(f"{'═' * 48}{_A['RST']}")
    print(
        f"\nPlace your cube:  "
        f"{_face_label('G', 'GREEN')} face toward you, "
        f"{_face_label('W', 'WHITE')} face on top.\n"
    )

    face_data = {}

    for idx, (face_key, face_name, center, hint) in enumerate(_FACE_SEQUENCE, 1):
        while True:
            print(sep)
            print(
                f"  Face {idx}/6 — {_face_label(center, face_name)}"
                f"  {_A['DIM']}({hint}){_A['RST']}"
            )
            print(f"  {_color_legend()}")
            print(
                f"  {_A['DIM']}Enter 9 colors, left→right top→bottom  e.g. YWWYWOYWW{_A['RST']}"
            )

            raw = input("\n  > ").strip().upper()

            if len(raw) != 9:
                print(
                    f"\n  {_A['R']}⚠ Expected 9 characters, got {len(raw)}. Try again.{_A['RST']}\n"
                )
                continue

            bad = [c for c in raw if c not in _VALID_INPUT]
            if bad:
                print(
                    f"\n  {_A['R']}⚠ Unknown letter(s): {' '.join(sorted(set(bad)))}. "
                    f"Use W Y R O G B only.{_A['RST']}\n"
                )
                continue

            if raw[4] != center:
                print(
                    f"\n  {_A['R']}⚠ The center (position 5) must be "
                    f"{_face_label(center, center)} for this face. "
                    f"Got '{raw[4]}'. Try again.{_A['RST']}\n"
                )
                continue

            _print_grid(raw)
            confirm = input("  Correct? [Enter = yes   n = redo]:  ").strip().lower()
            if confirm != "n":
                face_data[face_key] = raw
                print()
                break
            print()

    cube_string = "".join(face_data[f] for f in "URFDLB")
    print(sep)
    print(
        f"  {_A['DIM']}Cube string:{_A['RST']} {_A['BOLD']}{cube_string}{_A['RST']}\n"
    )
    return cube_string


def main():
    """Parse CLI arguments and dispatch to the appropriate function."""
    args = sys.argv[1:]

    if "--self-test" in args:
        _self_test()
        return

    if "--demo" in args:
        build_demo()
        return

    if args:
        cube_string = args[0]
    else:
        cube_string = interactive_input()

    detect_flipped_edge(cube_string)


if __name__ == "__main__":
    main()
