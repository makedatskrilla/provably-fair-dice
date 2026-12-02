"""Rebuilds every CSV in data/ from the public ProvablyFair.org capture.

Source: github.com/ProvablyFair-org/duel-dice (MIT license), file
data/dice-master-6700bets.json at commit 5856c4bd72a9fa0542b2424c03ef3e6eb84e799f.
Pass a local copy of the file as the first argument, or let the script
download the pinned version. Standard library only.

    python code/build_data.py [path/to/dice-master-6700bets.json]
"""
import csv
import hashlib
import json
import math
import os
import sys
import urllib.request
from decimal import Decimal, ROUND_HALF_EVEN
from fractions import Fraction

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pfdice as pf

COMMIT = "5856c4bd72a9fa0542b2424c03ef3e6eb84e799f"
URL = f"https://raw.githubusercontent.com/ProvablyFair-org/duel-dice/{COMMIT}/data/dice-master-6700bets.json"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")

DEMO_SERVER_SEED = hashlib.sha256(b"provably-fair-dice demo server seed").hexdigest()
DEMO_CLIENT_SEED = "demo-client-seed"
DEMO_ROLLS = 1_000_000


def load():
    if len(sys.argv) > 1:
        with open(sys.argv[1], encoding="utf-8") as f:
            return json.load(f)
    with urllib.request.urlopen(URL) as r:
        return json.loads(r.read().decode("utf-8"))


def q18(x: Fraction) -> Decimal:
    return (Decimal(x.numerator) / Decimal(x.denominator)).quantize(Decimal("1e-18"), rounding=ROUND_HALF_EVEN)


def chi2_sf(x: float, k: int) -> float:
    """Upper tail of the chi square distribution, regularized gamma Q(k/2, x/2)."""
    a, z = k / 2.0, x / 2.0
    if z < a + 1:
        term = s = 1.0 / a
        n = a
        while abs(term) > 1e-15 * abs(s):
            n += 1
            term *= z / n
            s += term
        return 1.0 - s * math.exp(-z + a * math.log(z) - math.lgamma(a))
    b = z + 1 - a
    c, d = 1e300, 1 / b
    h = d
    i = 1
    while True:
        an = -i * (i - a)
        b += 2
        d = an * d + b
        d = 1 / d if abs(d) > 1e-300 else 1e300
        c = b + an / c if abs(c) > 1e-300 else 1e-300
        delta = d * c
        h *= delta
        i += 1
        if abs(delta - 1) < 1e-15:
            break
    return math.exp(-z + a * math.log(z) - math.lgamma(a)) * h


def write(name, header, rows):
    with open(os.path.join(OUT, name), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def main():
    os.makedirs(OUT, exist_ok=True)
    cap = load()
    revealed = {}
    for rec in cap["seeds"]:
        s = rec["seed"].get("serverSeed")
        if s:
            revealed[pf.commitment(s)] = s

    bets, seeds = [], {}
    ok = {"commitment": 0, "roll": 0, "win": 0, "multiplier": 0, "payout": 0}
    wins = 0
    for b in cap["bets"]:
        r = b["response"]
        h = r["server_seed_hashed"]
        s = revealed.get(h, "")
        edge = Fraction(Decimal(str(r["effective_edge"]))) / 100
        c_ok = bool(s)
        roll = pf.roll(s, r["client_seed"], r["nonce"]) if s else None
        win = roll is not None and pf.is_win(r["bet_type"], r["target"], roll)
        mult = pf.multiplier(r["bet_type"], r["target"], edge)
        m_ok = q18(mult) == Decimal(r["multiplier"])
        amount = Fraction(Decimal(r["amount_currency"]))
        payout = q18(amount * mult) if win else Decimal(0)
        p_ok = payout == Decimal(r["amount_won"])
        ok["commitment"] += c_ok
        ok["roll"] += roll == r["result"]
        ok["win"] += win == r["is_win"]
        ok["multiplier"] += m_ok
        ok["payout"] += p_ok
        wins += r["is_win"]
        bets.append([r["id"], b.get("phase", ""), r["client_seed"], r["nonce"], h, s, r["bet_type"], r["target"],
                     f"{r['target'] / 100:.2f}", r["amount_currency"].rstrip("0").rstrip("."), r["result"], roll,
                     int(roll == r["result"]), int(c_ok), int(r["is_win"]), int(win == r["is_win"]),
                     r["multiplier"], int(m_ok), r["amount_won"], int(p_ok)])
        e = seeds.setdefault(h, {"seed": s, "clients": set(), "nonces": []})
        e["clients"].add(r["client_seed"])
        e["nonces"].append(r["nonce"])

    n = len(bets)
    write("bets.csv", ["bet_id", "phase", "client_seed", "nonce", "server_seed_hashed", "server_seed", "bet_type",
                       "target", "target_display", "amount", "recorded_roll", "computed_roll", "roll_match",
                       "commitment_match", "recorded_is_win", "win_match", "recorded_multiplier",
                       "multiplier_match", "recorded_amount_won", "payout_match"], bets)

    seed_rows = []
    for h, e in seeds.items():
        seed_rows.append([h, e["seed"], int(bool(e["seed"]) and pf.commitment(e["seed"]) == h),
                          "|".join(sorted(e["clients"])), len(e["nonces"]), min(e["nonces"]), max(e["nonces"])])
    write("seeds.csv", ["server_seed_hashed", "server_seed", "commitment_match", "client_seeds", "bets",
                        "nonce_min", "nonce_max"], seed_rows)

    # Tamper test: change one input and count how many rolls still match by chance
    by_hash = {b[4]: b[5] for b in bets}
    def flip_hex(x):
        return x[:-1] + ("0" if x[-1] != "0" else "1")
    def flip_txt(x):
        return x[:-1] + ("A" if x[-1] != "A" else "B")
    variants = [
        ("original inputs", lambda b: pf.roll(b[5], b[2], b[3])),
        ("client seed, last character changed", lambda b: pf.roll(b[5], flip_txt(b[2]), b[3])),
        ("nonce plus one", lambda b: pf.roll(b[5], b[2], b[3] + 1)),
        ("server seed, last hex digit changed", lambda b: pf.roll(flip_hex(b[5]), b[2], b[3])),
        ("plain SHA-256 instead of HMAC", lambda b: pf.roll_from_digest(hashlib.sha256((b[5] + b[2] + ":" + str(b[3])).encode()).digest())),
    ]
    tamper = []
    for name, f in variants:
        m = sum(1 for b in bets if f(b) == b[10])
        tamper.append([name, m, n, f"{m / n * 100:.2f}", f"{n / pf.N:.2f}"])
    write("tamper-test.csv", ["inputs_used", "rolls_matching_record", "bets", "match_pct",
                              "expected_matches_by_chance"], tamper)

    # Captured rolls in ten bands
    def band_rows(rolls, bins):
        counts = [0] * bins
        width = 1000 if bins == 10 else 100
        for r in rolls:
            counts[min(r // width, bins - 1)] += 1
        total = len(rolls)
        rows, chi = [], 0.0
        for i, c in enumerate(counts):
            lo, hi = i * width, (i + 1) * width - 1 if i < bins - 1 else 10000
            exp = total * (hi - lo + 1) / pf.N
            chi += (c - exp) ** 2 / exp
            rows.append([f"{lo / 100:.2f}", f"{hi / 100:.2f}", hi - lo + 1, c, f"{exp:.2f}", f"{(c - exp) / math.sqrt(exp):.3f}"])
        return rows, chi

    hdr = ["roll_from", "roll_to", "outcomes_in_band", "observed", "expected", "z"]
    cap_rows, cap_chi = band_rows([b[11] for b in bets], 10)
    write("captured-roll-bands.csv", hdr, cap_rows)

    demo = [pf.roll(DEMO_SERVER_SEED, DEMO_CLIENT_SEED, i) for i in range(DEMO_ROLLS)]
    demo_rows, demo_chi = band_rows(demo, 100)
    write("demo-roll-bands.csv", hdr, demo_rows)
    demo_mean = sum(demo) / DEMO_ROLLS

    # Win chance and multiplier for common roll over targets
    targets = []
    for t in [9900, 9800, 9500, 9000, 7500, 6666, 5000, 4999, 2500, 1000, 200]:
        cnt = pf.win_count("over", t)
        m = pf.multiplier("over", t)
        targets.append([f"{t / 100:.2f}", cnt, f"{cnt / pf.N * 100:.4f}", f"{float(m):.4f}",
                        f"{float(Fraction(cnt, pf.N) * m) * 100:.4f}"])
    write("roll-over-targets.csv", ["roll_over", "winning_outcomes", "win_chance_pct", "multiplier",
                                    "return_pct"], targets)

    summary = [
        ["bets in capture", n, n],
        ["distinct server seeds used by bets", len(seeds), len(seeds)],
        ["server seed hash matches revealed seed", ok["commitment"], n],
        ["roll recomputed exactly", ok["roll"], n],
        ["win or loss matches", ok["win"], n],
        ["multiplier matches to 18 decimals", ok["multiplier"], n],
        ["payout matches to 18 decimals", ok["payout"], n],
        ["recorded wins", wins, n],
        [f"captured rolls, chi square over 10 bands (df 9) = {cap_chi:.2f}, p = {chi2_sf(cap_chi, 9):.3f}", "", ""],
        [f"demo seed, {DEMO_ROLLS:,} rolls, chi square over 100 bands (df 99) = {demo_chi:.2f}, p = {chi2_sf(demo_chi, 99):.3f}", "", ""],
        [f"demo seed mean roll = {demo_mean / 100:.4f} (fair value 50.0000)", "", ""],
        [f"chunk rejection chance per draw = {2**32 - pf.LIMIT}/2^32 = {(2**32 - pf.LIMIT) / 2**32:.3e}", "", ""],
    ]
    write("verification-summary.csv", ["check", "passed", "total"], summary)
    for row in summary:
        print(*row)
    for row in tamper:
        print(*row)


if __name__ == "__main__":
    main()
