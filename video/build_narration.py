"""Fill narration.src.json from facts.json (+ the capture's guesses in shots.json) -> narration.json.

    python video/facts.py && python video/build_narration.py

Numbers in the narration are never typed by hand: each {placeholder} is computed here from the repo's result files.
A line whose placeholder has no source yet (e.g. the set-3 injection result) is dropped if it is "optional".
"""
from __future__ import annotations

import json
import re
from pathlib import Path

V = Path(__file__).resolve().parent
ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen " \
       "seventeen eighteen nineteen".split()
TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()


def say_int(n: int) -> str:
    if n < 20:
        return ONES[n]
    if n < 100:
        return TENS[n // 10] + ("-" + ONES[n % 10] if n % 10 else "")
    if n < 1000:
        return ONES[n // 100] + " hundred" + (" and " + say_int(n % 100) if n % 100 else "")
    if n < 1_000_000:
        return say_int(n // 1000) + " thousand" + (" " + say_int(n % 1000) if n % 1000 else "")
    return say_int(n // 1_000_000) + " million" + (" " + say_int(n % 1_000_000) if n % 1_000_000 else "")


def say_dec(x: float, places: int) -> str:
    whole, frac = f"{x:.{places}f}".split(".") if places else (f"{x:.0f}", "")
    s = say_int(int(whole))
    return s + (" point " + " ".join(ONES[int(d)] for d in frac) if frac.strip("0") else "")


def money(eur: float, sym: str = "€", word: str = "euros") -> tuple[str, str]:
    """(caption, spoken): millions to 2 decimals, thousands rounded to the nearest thousand."""
    if eur >= 1e6:
        m = eur / 1e6
        places = 0 if abs(m - round(m)) < 1e-9 else (1 if abs(m * 10 - round(m * 10)) < 1e-9 else 2)
        return f"{sym}{m:.{places}f}M", f"{say_dec(m, places)} million {word}"
    k = round(eur / 1000)
    return f"{sym}{k}k", f"{say_int(k)} thousand {word}"


def times(x: float) -> tuple[str, str]:
    """(caption, spoken) for a multiple: 2.0 -> ("2x", "two times"), 1.5 -> ("1.5x", "one point five times")."""
    places = 0 if abs(x - round(x)) < 1e-9 else 1
    return f"{x:.{places}f}x", f"{say_dec(x, places)} times"


def main() -> None:
    f = json.loads((V / "film" / "public" / "facts.json").read_text(encoding="utf-8"))
    s, ho = f["sample"], f["heldout5_hosted"]
    ho_r = f["heldout5_regex"]
    sc = f["whatif"][0]["scenarios"]
    cap = next(c for c in sc[0]["changes"] if c.startswith("Participation cap:"))
    v: dict[str, str] = {}
    v["exit_cap"], v["exit_say"] = money(s["exit"])
    v["guess_payout_cap"], v["guess_payout_say"] = money(f["guesses"]["payout_20m"])
    v["payout_20m_cap"], v["payout_20m_say"] = money(s["payout_20m"])
    v["arr_deck_cap"], v["arr_deck_say"] = money(s["arr_deck"])
    v["arr_model_cap"], v["arr_model_say"] = money(s["arr_model"])
    v["goal_cap"], v["goal_say"] = money(f["goal_payout"])
    v["trados_sale_cap"], v["trados_sale_say"] = money(f["trados"]["sale_usd"], "$", "dollars")
    v["cap_cap"], v["cap_say"] = times(float(re.search(r"([\d.]+)x", cap).group(1)))
    v["cap_say"] = v["cap_say"].replace(" times", "-times")  # "a two-times cap"
    v["whatif_delta_cap"], v["whatif_delta_say"] = money(sc[0]["delta_20m"])
    d = sc[1]["delta_20m"]  # 1x non-participating, the usual terms: what the report headline shows
    v["cost_cap"], v["cost_say"] = f"€{d:,}", say_int(d) + " euros"
    sl, hi, lo = f["slider"], s["exit"], s["exit"] // 2
    # the slider lines say "worth" and "nothing": stop if the maths no longer does
    assert sl["cap_2x"][str(int(hi))] == sl["remove"][str(int(hi))] > 0 == sl["cap_2x"][str(int(lo))], sl
    v["slide_lo_cap"], v["slide_lo_say"] = money(lo)
    v["inj_took_cap"], v["inj_took_say"] = times(f["injection"]["regex_took"])
    v["inj_gold_cap"], v["inj_gold_say"] = times(f["injection"]["gold_liq_pref"])
    for k, n in (("ho_hosted", ho["terms_correct"]), ("ho_gold", ho["terms_gold"]), ("ho_regex", ho_r["terms_correct"]),
                 ("act", f["actions"]["example_guesses"]), ("act_own", f["actions"]["own_guesses"])):
        v[k], v[k + "_say"] = str(n), say_int(n)
    v["act_own_cap"] = v["act_own_say"].capitalize()
    one_in = round(1 / max(1e-9, 1 - ho["terms_recall"]))
    v["miss_one_in"], v["miss_one_in_say"] = str(one_in), say_int(one_in)

    out, missing = [], []
    for ln in json.loads((V / "narration.src.json").read_text(encoding="utf-8")):
        keys = set(re.findall(r"\{(\w+)\}", ln["caption"] + ln.get("spoken", "")))
        if keys - v.keys():
            if ln.get("optional"):
                continue
            missing.append((ln["id"], sorted(keys - v.keys())))
            continue
        ln = {k: (val.format(**v) if isinstance(val, str) else val) for k, val in ln.items() if k != "optional"}
        out.append(ln)
    (V / "narration.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    words = sum(len(ln.get("spoken", ln["caption"]).split()) for ln in out)
    print(f"{len(out)} lines, {words} spoken words -> narration.json")
    if missing:
        raise SystemExit(f"no source for: {missing}")


if __name__ == "__main__":
    assert say_int(693758) == "six hundred and ninety-three thousand seven hundred and fifty-eight"
    assert money(6677419) == ("€6.68M", "six point six eight million euros") and money(7.5e6)[0] == "€7.5M"
    assert times(2.0) == ("2x", "two times") and times(1.5) == ("1.5x", "one point five times")
    main()
