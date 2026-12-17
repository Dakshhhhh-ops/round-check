"""Drive the Round Check app end to end on the sample (No-LLM mode) with Streamlit's AppTest.

Prints the app's wall time per step and the founder actions the flow needed (ticks, typed guesses, choices,
reasons, button clicks). This is app compute plus a count of actions, not human time: nobody reads or types here.

    python scripts/time_app_run.py            # current app.py
    python scripts/time_app_run.py --before   # also the last committed app.py (git show HEAD:app.py), for comparison

tests/test_app.py imports drive() from here, so the test and the timing use the same flow.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from streamlit import logger as st_logger  # noqa: E402
from streamlit.testing.v1 import AppTest  # noqa: E402

st_logger.set_log_level("error")  # hide the "missing ScriptRunContext" bare-mode warnings

# Non-widget session keys carried over when the AppTest is re-created (stale widget ids after a confirm).
CARRY = ("step", "log", "docs", "terms", "confirmed", "safe_doc_terms", "safe_doc_confirmed", "result", "conflicts",
         "clauses", "notices", "safe_caps", "calls", "unchecked", "no_llm", "clause_cost20")


class Flow:
    def __init__(self, app: Path, timeout: int = 120):
        self.app, self.timeout = app, timeout
        self.at = AppTest.from_file(str(app), default_timeout=timeout)
        self.actions: Counter = Counter()
        self.times: dict[str, float] = {}
        self.infos: list[str] = []
        self.errors: list[str] = []

    def run(self):
        self.at.run()
        self.infos += [i.value for i in self.at.info]
        self.errors += [e.value for e in self.at.error]
        if self.at.exception:
            raise AssertionError(f"app raised: {[e.value for e in self.at.exception]}")
        return self

    def fresh(self):
        keep = {k: self.at.session_state[k] for k in CARRY if k in self.at.session_state}
        self.at = AppTest.from_file(str(self.app), default_timeout=self.timeout)
        for k, v in keep.items():
            self.at.session_state[k] = v
        return self.run()

    def click(self, label: str, count=True):
        next(b for b in self.at.button if b.label.startswith(label)).click()
        self.actions["clicks"] += count
        return self.run()

    def goto(self, step: int):
        """Click Next until the app shows step (0-based). Steps that finish with one primary button
        (lock guesses, confirm terms) move on by themselves, so they need no Next click."""
        while self.at.session_state["step"] < step:
            self.next()
        return self

    def next(self):
        self.actions["next"] += 1
        try:
            return self.click("Next", count=False)
        except KeyError:  # stale widget ids from the previous step: carry the session into a new AppTest
            return self.fresh().click("Next", count=False)

    def decide(self, kind: str, choice: str, reason: str):
        radio = next(r for r in self.at.radio if r.key.startswith(f"{kind}_c_"))
        idx = radio.key.rsplit("_", 1)[1]
        radio.set_value(choice)
        self.at.text_area(key=f"{kind}_r_{idx}").set_value(reason)
        self.actions["choices"] += 1
        self.actions["reasons"] += 1
        return self.click("Save this decision")


def reasons():
    n = 0
    while True:
        n += 1
        yield f"Synthetic test reason number {n} for this item"


def drive(app: Path, guesses=(8.0, 7.5e6, 18.0), timeout: int = 120, checks=None) -> Flow:
    """Run the whole flow. checks(flow, step_name) is called after each step for assertions."""
    f, why = Flow(app, timeout), reasons()

    def step(name, fn):
        t0 = time.perf_counter()
        fn()
        f.times[name] = time.perf_counter() - t0
        if checks:
            checks(f, name)

    def files():
        f.run()
        f.at.toggle(key="no_llm").set_value(True)
        f.run()
        labels = [b.label for b in f.at.button]  # older app.py (--before): a radio, then "Load the sample company"
        f.click("Try the sample company" if "Try the sample company" in labels else "Load the sample company")

    def lock():
        f.goto(1)
        for box, v in zip(f.at.number_input, guesses or ()):  # None: lock the pre-filled examples unchanged
            box.set_value(v)
        f.actions["guesses"] += len(guesses or ())
        f.click("Lock my guesses")

    def terms():
        f.goto(2)
        boxes = [c.key for c in f.at.checkbox]
        # "Not in" first, then own ticks and one tick per group of clean values
        for key in [k for k in boxes if "nd_" in k] + [k for k in boxes if "rv_" in k or "grp_" in k]:
            f.at.checkbox(key=key).check()
            f.actions["ticks"] += 1
        f.run()
        f.click("Confirm all reviewed terms")

    def reveal():
        f.goto(3)

    def conflicts():
        f.goto(4)
        while any(r.key.startswith("conflict_c_") for r in f.at.radio):
            f.decide("conflict", "model_right", next(why))

    def clauses():
        f.goto(5)
        if any(c.key == "ack_matching" for c in f.at.checkbox):
            f.at.checkbox(key="ack_matching").check()
            f.actions["ticks"] += 1
            f.run()
        while any(r.key.startswith("clause_c_") for r in f.at.radio):
            f.decide("clause", "negotiate", next(why))

    def report():
        f.goto(6)

    for name, fn in (("files", files), ("guesses", lock), ("terms", terms), ("reveal", reveal),
                     ("conflicts", conflicts), ("clauses", clauses), ("report", report)):
        step(name, fn)
    return f


def committed_app() -> Path:
    """The last committed app.py (read-only git), with ROOT pointed back at this repo so the sample loads."""
    src = subprocess.run(["git", "show", "HEAD:app.py"], cwd=ROOT, capture_output=True, text=True,
                         encoding="utf-8", check=True).stdout
    src = src.replace("ROOT = Path(__file__).parent", f"ROOT = Path(r\"{ROOT}\")")
    out = Path(tempfile.mkdtemp()) / "app_head.py"
    out.write_text(src, encoding="utf-8")
    return out


def report(label: str, f: Flow) -> None:
    total = sum(f.actions[k] for k in ("ticks", "guesses", "choices", "reasons", "clicks"))
    print(f"== {label}")
    print("  wall time per step (s): " + ", ".join(f"{k} {v:.2f}" for k, v in f.times.items())
          + f"; total {sum(f.times.values()):.2f}")
    print(f"  founder actions: ticks {f.actions['ticks']}, guesses typed {f.actions['guesses']}, "
          f"choices {f.actions['choices']}, reasons written {f.actions['reasons']}, "
          f"button clicks {f.actions['clicks']} (+{f.actions['next']} Next) = {total} actions")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--before", action="store_true", help="also drive the last committed app.py")
    args = ap.parse_args()
    print(f"python {sys.version.split()[0]}, sample company, No-LLM mode, {time.strftime('%Y-%m-%d %H:%M')}")
    # warm-up: the first app run and PDF parse in a process pay cold imports; keep that out of both timings
    from roundcheck import parse
    with open(ROOT / "sample" / "term_sheet.pdf", "rb") as fh:
        parse.pdf_pages(fh)
    AppTest.from_file(str(ROOT / "app.py"), default_timeout=120).run()
    if args.before:
        report("before (git HEAD app.py)", drive(committed_app()))
    report("after (working tree app.py)", drive(ROOT / "app.py"))


if __name__ == "__main__":
    main()
