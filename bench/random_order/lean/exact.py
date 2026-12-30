"""Small exact checks used before the corresponding proofs. All probabilities are fractions."""

from fractions import Fraction as F
from itertools import product
from math import ceil, floor, prod


def frame() -> None:
    for unit in (1, 2, 3, 5, 2**48):
        stakes = {0, 1, unit // 2, unit - 1, unit}
        returns = stakes | {unit + 1, 2 * unit - 1, 2 * unit}
        for cash, share in product(stakes, repeat=2):
            factors: dict[tuple[int, int], int] = {}
            for u, v in product(returns, repeat=2):
                payment = floor(F((unit - share) * u + share * v, unit))
                factor = cash + floor(F((unit - cash) * payment, unit))
                assert 0 <= payment <= 2 * unit and 0 <= factor <= 2 * unit
                factors[u, v] = factor
                for w in (0, unit - 1, unit, unit + 1, 39 * unit):
                    assert 0 <= floor(F(w * factor, unit)) <= 2 * w
            for (u, v), f in factors.items():
                for (a, b), g in factors.items():
                    if u + a <= 2 * unit and v + b <= 2 * unit:
                        assert F(f + g, 2) <= unit
        assert all(2**j * unit < 40 * unit for j in range(6))
        assert F(unit, 40 * unit) == F(1, 40)
    for n in range(1, 31):
        for k in range(6, 41):
            assert (n * k + 99) // 100 == ceil(F(n * k, 100))
    print("Exact checks passed for the frame")


def stopped() -> None:
    # Seven rounds. Only a block on six old-first orders gets an artificial
    # constant seventh draw. Every actual next draw is fair. Point masses vary.
    mass: dict[tuple[int, ...], F] = {}
    for six in product((0, 1), repeat=6):
        if all(six):
            mass[(*six, 1)] = F(1, 64)
        else:
            for bit in (0, 1):
                mass[(*six, bit)] = F(1, 128)
    assert sum(mass.values()) == 1
    assert len(mass) == 127
    for t in range(7):
        for past in product((0, 1), repeat=t):
            total = sum(p for c, p in mass.items() if c[:t] == past)
            old = sum(p for c, p in mass.items() if c[:t] == past and c[t])
            balance = 2**t if all(past) else 0
            if balance >= 40:
                assert t == 6 and old == total
                continue
            assert old / total == F(1, 2)
            assert 2 * balance * old / total == balance
    assert sum(p for c, p in mass.items() if all(c[:6])) == F(1, 64) < F(1, 40)
    print("Exact check passed for an unfair artificial draw after stopping")


def curve(a: int, b: int, z: F) -> F:
    if not z:
        return F(1)
    if z >= a + 2 * b:
        return F(0)
    if z <= b:
        return (1 - z / (2 * b)) ** b
    return ((a + 2 * b - z) / (a + b)) ** (a + b) / 2**b


def forecasts() -> None:
    unit = 2**48
    for n, den, sign in product(range(1, 5), range(2, 9), (-1, 1)):
        for num in range(1, den):
            m = F(num, den)
            off = floor(sign * n * m * 2**14)
            assert F(off, 2**14) <= sign * n * m < F(off + 1, 2**14)
            for ma, mb in product(range(-n, n + 1), repeat=2):
                if ma + mb <= -2 * sign * n * m:
                    assert ma + mb + F(2 * off, 2**14) <= 0
    for a, b in product(range(4), repeat=2):
        for g in range(1, 4 * (2 * b + a + 2)):
            gap = F(g, 4)
            end = curve(a, b, gap)
            x = ceil(unit * end)
            assert 0 <= max(0, x - 1) <= unit * end <= x <= unit
            for j in range(g + 1):
                z = F(j, 4)
                assert curve(a, b, z) <= 1 - z * (1 - F(x, unit)) / gap
            for j in range(b + 1):
                bonus = max(0, x - 1) * (2**j - 1) // 2**j
                assert bonus <= x * (1 - F(1, 2**j))
    for b in range(1, 5):
        for g in range(1, 32):
            gap = F(g, 4)
            x = max(unit - floor(unit * gap / (2 * b)), unit - floor(unit * gap / (1 + gap)))
            rate = (1 - F(x, unit)) / gap
            assert 0 <= rate <= min(F(1, 2 * b), 1 / (1 + gap))
            for u, v in product((F(i, 4) for i in range(2 * b * 4 + 1)), repeat=2):
                z = min(gap, u + v)
                assert (1 - u / (2 * b)) / (1 + v) <= 1 - rate * z
    for p, t in product((F(i, 8) for i in range(9)), repeat=2):
        if p + t <= 1:
            assert p <= (p + t / 2) * (1 - t / 2)
    for n in range(1, 5):
        for qs in product((F(i, 4) for i in range(5)), repeat=n):
            assert prod(qs) * (1 + sum(1 - q for q in qs)) <= 1
            assert prod(qs) <= (sum(qs) / n) ** n
            for b in range(n + 1):
                z = sum((2 if i < b else 1) * (1 - q) for i, q in enumerate(qs))
                assert prod(qs) <= curve(n - b, b, F(z))
    for x, y, u, v in product(range(5), range(5), range(9), range(9)):
        if 4 * u + y * v <= 32 and x * u + 4 * v <= 32:
            for j in range(5):
                w = F(j, 4)
                assert u * (1 - w + w * x / 4) + v * (w + (1 - w) * y / 4) <= 8
    print("Exact checks passed for the offsets, forecast bounds, rounding and both orders")


def signed_rounding() -> None:
    for p, s in ((1, 1), (3, 2), (8, 3), (2**48, 2**14)):
        data = {0, 1, p // 2, p - 1, p, p + 1, 2 * p, 3 * p + 1}
        for raw, high in product(data, repeat=2):
            signed = floor(F((raw - high) * s, p))
            step = max(0, raw - high) * s // p
            assert step == max(0, signed)
            assert (step == 0) == (signed <= 0)
            assert max(raw, max(0, 2 * p - high)) == max(raw, 2 * p - high)
        for k, b in product(range(1, 24 * s, max(1, s // 5)), range(1, 6)):
            x = p - floor(F(p * k, 2 * b * s))
            y = p - floor(F(p * k, s + k))
            assert 0 <= y <= p
            assert max(x, y) == max(max(0, x), max(0, y))
    print("Exact checks passed for the signed search, reflected cap and total ceiling")


if __name__ == "__main__":
    frame()
    stopped()
    forecasts()
    signed_rounding()
