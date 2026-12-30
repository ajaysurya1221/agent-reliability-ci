"""Exact tests for allowed misses, the convex bound and payment rounding."""

from fractions import Fraction as F
from itertools import product
from math import ceil, floor, prod

P = 2**48


def decay(n: int, z: F) -> F:
    return max(F(0), 1 - 3 * z / (8 * n)) ** n


def power_bounds() -> None:
    for n in range(1, 9):
        grid = [F(j, 4) for j in range(16 * n + 1)]
        for x in grid:
            u = max(F(0), 1 - 3 * x / (8 * n))
            s = -F(3, 8) * u ** (n - 1) if u else F(0)
            for y in (F(0), F(1, 3), x / 2, x + F(1, 5), F(4 * n)):
                assert decay(n, x) + s * (y - x) <= decay(n, y)
        for gap in grid[1:-1]:
            q = decay(n, gap / 4)
            assert 0 < q <= 1
            limit = floor(1 / q)
            v = limit.bit_length() - 1
            assert 2**v * q <= 1 < 2 ** (v + 1) * q
            x0 = ceil(P * 2**v * decay(n, 3 * gap / 4))
            u = 2 * P * P // (P + x0)
            assert 0 <= x0 <= P and u * (1 + F(x0, P)) <= 2 * P
            for i in range(13):
                x = gap * i / 12
                y = gap - x
                if gap / 4 <= x <= 3 * gap / 4:
                    assert decay(n, x) + decay(n, y) <= q + decay(n, 3 * gap / 4)
                assert min(1, 2**v * decay(n, x)) + min(1, 2**v * decay(n, y)) <= 1 + F(x0, P)
            for j in range(2 * n + 1):
                paid = u // 2 ** max(j - v, 0)
                assert 0 <= paid <= u <= 2 * P and paid <= u * F(2**v, 2**j)


def scores() -> None:
    for target, x in product(range(-1, 2), repeat=2):
        misses = int(target == 1 and x != 1) + int(target >= 0 and x == -1)
        assert misses == max(0, target - x)
        assert F(1, 2**misses) <= 1 - F(3, 8) * misses <= 1 - F(3, 8) * (target - x)
        assert misses <= target + 1
    for n in range(1, 5):
        for case_means in product((F(0), F(1, 3), F(1), F(3, 2), F(2)), repeat=n):
            q = prod(1 - F(3, 8) * t for t in case_means)
            assert q <= decay(n, F(sum(case_means)))


if __name__ == "__main__":
    scores()
    power_bounds()
    print("Exact checks passed for allowed misses, paired powers, prices and floors")
