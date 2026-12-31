"""Small exact checks for required wins and signed protection."""

from fractions import Fraction as F
from itertools import product
from math import floor, prod

P = 2**48


def probabilities() -> None:
    for den in range(1, 13):
        for i, j in product(range(den + 1), repeat=2):
            if i + j > den:
                continue
            p, t = F(i, den), F(j, den)
            assert 0 <= p + t / 6 == p + t / 2 - (1 - (1 - t / 3)) <= (1 - t / 3) * (p + t / 2)
    for n in range(1, 5):
        for grades in product((-1, 0, 1), repeat=n):
            credit = prod(F(g + 1, 2) for g in grades)
            for mask in range(2**n):
                marked = [i for i in range(n) if mask & (1 << i)]
                q = sum(grades[i] == 0 for i in marked)
                beta = F(2, 3) ** q
                extra = F(1, 2) ** q
                assert credit * extra == (
                    F(0) if -1 in grades else F(1, 2) ** (grades.count(0) + q)
                )
                assert beta * credit * extra == prod(
                    F(1, 6) if i in marked and g == 0 else F(g + 1, 2) for i, g in enumerate(grades)
                )
                for hidden in range(2**n):
                    seen = [-1 if hidden & (1 << i) else g for i, g in enumerate(grades)]
                    qs = sum(seen[i] == 0 for i in marked)
                    assert qs <= q and beta <= F(2, 3) ** qs
                    if -1 not in seen:
                        assert q == qs and tuple(seen) == grades
                    else:
                        assert (1 - F(2, 3) ** qs) * P / 4 <= (1 - beta) * P / 4
    print("Exact checks passed for the marked-case weights and all small loss masks")


def mix(t: F, x: F, y: F) -> F:
    return t * x + (1 - t) * y


def guarantees() -> None:
    for unit in (4, 8, P):
        a = unit // 4
        for q in range(1, 18):
            for paid in (0, 1, a - 1, a, a + 1, unit, 2 * unit - a, 2 * unit):
                ans = a + (paid - a) * 2**q // 3**q
                ideal = mix(F(2, 3) ** q, F(paid), F(a))
                assert 0 <= ans == floor(ideal) <= ideal <= 2 * unit
    for a, b in product((F(0), F(1, 4)), repeat=2):
        for x, y in product((F(i, 4) for i in range(9)), repeat=2):
            if x + y > 2:
                continue
            g1, g2 = min(x, 2 - b), min(y, 2 - a)
            for u, v in product((F(i, 5) for i in range(6)), repeat=2):
                assert mix(u, g1, a) + mix(v, g2, b) <= 2
    print("Exact checks passed for signed rounding, protection caps and the two-order mixture")


if __name__ == "__main__":
    probabilities()
    guarantees()
