"""Lesson 3's Python programs, run as she'd type them."""
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from extract_blocks import extract

LESSON = Path(__file__).parent.parent / "posts" / "lesson3-loops.qmd"
CHECK = 'print("all 1000 agree")'  # marks check.py: sum_to is in several programs now
# The course so far, in order: a cp may copy a file from an earlier lesson.
COURSE = [LESSON.parent / f for f in
          ("lesson1-setup.qmd", "lesson2-functions.qmd", "lesson3-loops.qmd")]
# A block that calls Claude makes a real, paid request: checked by hand.
# Turtle blocks wait for their window to close: test_turtle_drawings.
NOT_HERE = ("import turtle", '"claude"')


def python_block(marker):
    blocks = [c for lang, c in extract(LESSON.read_text())
              if lang == "python" and marker in c]
    assert len(blocks) == 1, f"{marker!r} in {len(blocks)} python blocks"
    return blocks[0]


def run(code):
    # "6": the servings lesson 1's input() programs ask about.
    return subprocess.run([sys.executable, "-c", code], input="6\n",
                          capture_output=True, text=True, timeout=30)


def test_check_py_reports_all_1000_agree():
    out = run(python_block(CHECK))
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip().splitlines()[-1] == "all 1000 agree"


def test_why_check_py_uses_only_what_she_has_met():
    # Neal, 2026-10-31: every construct is introduced before it's used.
    # By check.py she has met =, ==, if, def, for, range, print and assert;
    # all(... for ...) needs generators, which come later, and // is only
    # met in passing (2 * sum == n * (n + 1) says it without dividing).
    code = python_block(CHECK)
    for later in ("//", "all(", " for n in range(1000))", "[", "lambda"):
        assert later not in code, later


def test_a_wrong_formula_trips_check_py():
    code = python_block(CHECK).replace("total += k\n", "total += k + 1\n")
    out = run(code)
    assert "AssertionError" in out.stderr


def blocks(lang):
    return [c for l, c in extract(LESSON.read_text()) if l == lang]


# Blocks meant to fail, by their first line: the error she should see.
# If one stops failing, the lesson's demonstration or exercise is gone.
SHOWS_AN_ERROR = {
    "7 / 0": "ZeroDivisionError",                  # lesson 1: an error, read
    "type(7)": "TypeError",                        # lesson 1: "3.5" + 1
    "def scaled(amount, base_servings, servings):\n    print(":
        "TypeError",                               # lesson 2: print, not return
    "540 < 600": "AssertionError",                 # lesson 2: assert, failing
}
# Typed into the python3 session the block before opened, so they use its
# names (servings, n): not whole programs, by design.
CONTINUES_A_SESSION = ("n = int(servings)", 'print(f"{n} servings need')


def test_every_python_block_runs_on_its_own():
    """Small, complete, real: each block in lessons 1-3 is a whole program
    she can run (or type into python3), never a fragment that needs a
    missing def; or it fails on purpose, with exactly the error listed."""
    course = [c for f in COURSE for l, c in extract(f.read_text()) if l == "python"]
    seen = set()
    for code in course:
        if any(mark in code for mark in NOT_HERE) \
                or code.startswith(CONTINUES_A_SESSION):
            continue
        out = run(code)
        wanted = [e for start, e in SHOWS_AN_ERROR.items() if code.startswith(start)]
        if wanted:
            seen.add(code[:20])
            assert out.stderr.strip().splitlines()[-1].startswith(wanted[0]), \
                f"{code[:60]!r} should raise {wanted[0]}: {out.stderr[-200:]}"
        else:
            assert out.returncode == 0, f"{code[:60]!r}: {out.stderr[-300:]}"
    assert len(seen) == len(SHOWS_AN_ERROR), seen  # each listed block exists


def test_each_cp_copies_a_file_she_already_has():
    """Neal, 2026-11-01: each improvement starts from a copy (`cp old
    new`), so the last working program stays. A cp is only right if
    its source exists by then: made earlier with nvim or cp."""
    have, copies = set(), 0
    for lang, code in (b for f in COURSE for b in extract(f.read_text())):
        if lang not in ("fish", "bash"):
            continue
        for line in code.splitlines():
            words = line.split()
            if words[:1] == ["nvim"] and len(words) == 2:
                have.add(words[1])
            elif words[:1] == ["cp"]:
                src, dst = words[-2:]
                assert src in have, f"cp {src}: she has no {src} yet"
                have.add(dst)
                copies += 1
    assert copies >= 3, f"only {copies} cp; each program grows from the last"


@pytest.mark.skipif(not shutil.which("xvfb-run"),
                    reason="no xvfb-run (x280 has it; cashmoney doesn't)")
def test_turtle_drawings_run_and_close():
    """Each turtle program draws, then `turtle.done()` waits for her to
    close the window, which would hang a test. So: an invisible display
    (xvfb-run), and `turtle.bye()` in its place, closing once drawn.
    A wrong name or turn in the drawing still fails. The nonagon asks
    Claude for its angle (paid), so it stays a by-hand check."""
    turtles = [c for c in blocks("python")
               if "import turtle" in c and '"claude"' not in c]
    assert len(turtles) >= 2, len(turtles)   # square.py, row.py
    for code in turtles:
        assert code.count("turtle.done()") == 1, code[:60]
        out = subprocess.run(
            ["xvfb-run", "-a", sys.executable, "-c",
             code.replace("turtle.done()", "turtle.bye()")],
            capture_output=True, text=True, timeout=30)
        assert out.returncode == 0, f"{code[:60]!r}: {out.stderr[-300:]}"
