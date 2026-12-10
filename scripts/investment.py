"""Deterministic periodic cash-flow metrics. No financial or eligibility assumptions."""
import json
import math
import sys


def number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("Expected finite number")
    if not math.isfinite(value):
        raise ValueError("Expected finite number")
    return float(value)


def flows(values):
    if not isinstance(values, (list, tuple)) or not values:
        raise ValueError("Nonempty cash-flow sequence required")
    return [number(x) for x in values]


def rate(value):
    r = number(value)
    if r <= -1:
        raise ValueError("Rate must exceed -1")
    return r


def finite_result(value):
    if not math.isfinite(value):
        raise ValueError("Result outside numerical range")
    return value


def npv(values, discount_rate):
    f, r = flows(values), rate(discount_rate)
    # Backward recurrence avoids forming very large discount powers.
    result = 0.0
    for v in reversed(f):
        result = finite_result(v + result / (1 + r))
    return result


def cumulative(values, opening_balance):
    balance = number(opening_balance)
    balances = [balance]
    for v in flows(values):
        balance = finite_result(balance + v)
        balances.append(balance)
    return {"balances": balances[1:], "minimum_balance": min(balances),
            "funding_gap": max(0.0, -min(balances))}


def roi(values):
    f = flows(values)
    outflows = math.fsum(-x for x in f if x < 0)
    return finite_result(math.fsum(f) / outflows) if outflows else None


def payback(values):
    f = flows(values)
    if f[0] >= 0:
        return None
    balance = f[0]
    for period, amount in enumerate(f[1:], 1):
        next_balance = finite_result(balance + amount)
        if balance < 0 <= next_balance:
            return period - 1 + (-balance / amount)
        balance = next_balance
    return None


def irr(values):
    f = flows(values)
    signs = [1 if x > 0 else -1 for x in f if x != 0]
    changes = sum(a != b for a, b in zip(signs, signs[1:]))
    if changes != 1:
        return {"value": None, "status": "NON_UNIQUE_OR_UNDEFINED"}
    # Scale flows to reduce avoidable overflow; bracket a root on a bounded domain.
    scale = max(abs(x) for x in f)
    f = [x / scale for x in f]
    lo, hi = -0.999999, 1.0
    def objective(r):
        # For negative rates, multiply NPV by (1+r)^n: same sign, stable recurrence.
        if r < 0:
            s = 0.0
            for v in f:
                s = s * (1 + r) + v
            return s
        return npv(f, r)
    a, b = objective(lo), objective(hi)
    while a != 0 and b != 0 and (a > 0) == (b > 0) and hi < 1e6:
        hi = min(hi * 2 + 1, 1e6)
        b = objective(hi)
    if a == 0:
        return {"value": lo, "status": "OK"}
    if b == 0:
        return {"value": hi, "status": "OK"}
    if (a > 0) == (b > 0):
        return {"value": None, "status": "OUTSIDE_SEARCH_RANGE"}
    for _ in range(200):
        mid = (lo + hi) / 2
        m = objective(mid)
        if m == 0 or hi - lo <= 1e-12 * max(1.0, abs(mid)):
            return {"value": mid, "status": "OK"}
        if (m > 0) == (a > 0):
            lo, a = mid, m
        else:
            hi = mid
    return {"value": None, "status": "NO_CONVERGENCE"}


def tco(costs, residual_value, discount_rate):
    c = flows(costs)
    residual = number(residual_value)
    if any(x < 0 for x in c) or residual < 0:
        raise ValueError("Costs and residual must be nonnegative")
    adjusted = c.copy()
    adjusted[-1] -= residual
    return {"nominal": finite_result(math.fsum(adjusted)),
            "discounted": npv(adjusted, discount_rate)}


def loan_schedule(principal, periodic_rate, periods):
    p, r = number(principal), number(periodic_rate)
    if p <= 0 or r < 0 or type(periods) is not int or not 1 <= periods <= 1200:
        raise ValueError("Positive principal, nonnegative rate and 1–1200 periods required")
    payment = p / periods if r == 0 else finite_result(p * r / -math.expm1(-periods * math.log1p(r)))
    balance = p
    rows = []
    for period in range(1, periods + 1):
        interest = finite_result(balance * r)
        capital = balance if period == periods else min(balance, max(0.0, payment - interest))
        balance = max(0.0, balance - capital)
        rows.append({"period": period, "payment": finite_result(capital + interest),
                     "interest": interest, "principal": capital, "balance": balance})
    return rows


def sensitivity_npv(base, alternatives, discount_rate):
    f = flows(base)
    if not isinstance(alternatives, dict):
        raise ValueError("Named alternatives required")
    benchmark = npv(f, discount_rate)
    result = {}
    for name, candidate in alternatives.items():
        candidate = flows(candidate)
        if len(candidate) != len(f):
            raise ValueError("Alternatives must share the same horizon")
        value = npv(candidate, discount_rate)
        result[name] = {"npv": value, "delta": finite_result(value - benchmark)}
    return {"base_npv": benchmark, "alternatives": result}


OPERATIONS = {"npv": npv, "cumulative": cumulative, "roi": roi, "payback": payback,
              "irr": irr, "tco": tco, "loan_schedule": loan_schedule,
              "sensitivity_npv": sensitivity_npv}


def main():
    if len(sys.argv) != 2:
        raise ValueError("Usage: python3 scripts/investment.py input.json")
    with open(sys.argv[1], encoding="utf-8") as file:
        request = json.load(file)
    operation = request["operation"]
    if operation not in OPERATIONS:
        raise ValueError("Unknown operation")
    print(json.dumps({"operation": operation, "result": OPERATIONS[operation](**request["inputs"])},
                     allow_nan=False, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, TypeError, ArithmeticError, OSError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        sys.exit(2)
