"""Small rational checks of the count inequalities, including signs at the joins."""

from collections.abc import Callable
from fractions import Fraction as F
from functools import cache
from itertools import pairwise, product
from math import ceil, comb, floor, prod

P, S = 2**48, 2**14


def bin_avg(n: int, t: F, f: Callable[[int], F]) -> F:
    return F(sum(comb(n, j) * t**j * (1 - t) ** (n - j) * f(j) for j in range(n + 1)))


@cache
def r(a: int, b: int) -> F:
    if b <= 0:
        return F(0)
    if a <= 0:
        return F(b - a)
    return 2 * bin_avg(a + b, F(1, 2), lambda j: F(max(0, b - j)))


@cache
def h(n: int, a: int, b: int, y: F) -> F:
    if y <= 0:
        return bin_avg(n, min(-y, F(n)) / n, lambda j: r(a, b - j))
    return b - a + y + bin_avg(n, min(y, F(n)) / n, lambda j: r(b, a - j))


@cache
def dh(n: int, a: int, b: int, y: F) -> F:
    if y < -n:
        return F(0)
    if y > n:
        return F(1)
    if y <= 0:
        return bin_avg(n - 1, -y / n, lambda j: r(a, b - j) - r(a, b - j - 1))
    return 1 - bin_avg(n - 1, y / n, lambda j: r(b, a - j) - r(b, a - j - 1))


def signs() -> None:
    for a, b in product(range(-3, 7), repeat=2):
        g, w, lose, both = r(a, b), r(a - 1, b), r(a, b - 1), r(a - 1, b - 1)
        assert 2 * g >= w + lose and g >= both and w >= g >= lose >= 0
        if min(a, b) > 0:
            assert 2 * g == w + lose
        if b >= 1:
            assert g >= b - a
        if a >= 0 and b >= 0:
            assert g - r(b, a) == b - a and 0 <= g - lose <= 1
            assert g - 2 * lose + r(a, b - 2) >= 0
            assert g * g >= lose * r(a, b + 1)
            if b > 0:
                assert w - g == g - lose > 0
                for j in range(10):
                    assert r(a - j, b) == b - a + j + r(b, a - j)
        for i, j in product(range(5), repeat=2):
            u, v = F(i, 4), F(j, 4)
            if u + v <= 1:
                assert u * w + v * lose + (1 - u - v) * g <= g + max(u - v, F(0)) * (w - g) + max(
                    v - u, F(0)
                ) * (lose - g)
            old = (1 - u) * (1 - v) * g + u * (1 - v) * w + (1 - u) * v * lose + u * v * both
            assert old <= g + max(u - v, F(0)) * (w - g) + max(v - u, F(0)) * (lose - g)
            if u <= v:
                for k in range(i, j + 1):
                    t = F(k, 4)
                    assert 0 <= u + v - t <= 1 and u * v <= t * (u + v - t)
    print("Exact checks passed for the signed payoff, one-sided reduction and pair replacements")


def equalize() -> None:
    laws = [(F(i, 2), F(j, 2), F(2 - i - j, 2)) for i in range(3) for j in range(3 - i)]
    for n, a, b in product(range(1, 4), range(4), range(1, 4)):
        grid = [F(k, 3) for k in range(-3 * n - 3, 3 * n + 4)]
        for y in grid:
            v, s = h(n, a, b, y), dh(n, a, b, y)
            assert v >= 0 and 0 <= s <= 1 and (abs(y) >= n or s > 0)
            for z in grid:
                assert h(n, a, b, z) >= v + s * (z - y)
                if z >= y:
                    assert v <= h(n, a, b, z) <= v + z - y
        for cases in product(laws, repeat=n):
            avg = sum(
                prod(c[s] for c, s in zip(cases, ss, strict=True))
                * r(a - ss.count(0), b - ss.count(1))
                for ss in product(range(3), repeat=n)
            )
            x = F(sum(c[0] - c[1] for c in cases))
            assert avg <= h(n, a, b, x)
            assert avg <= h(n + 1, a, b, x)
    print("Exact checks passed for equalization, padding and all supporting lines")


def offers() -> None:
    for n, a, b, c, d in product(range(1, 4), range(3), range(1, 4), range(3), range(1, 3)):
        for shift, offset in product((F(-1, 2), F(0), F(1, 2)), (F(-1, 4), F(1, 4))):
            y1, y2 = shift - offset, -shift - offset
            c1, c2 = h(n, a, b, y1), h(n, c, d, y2)
            q = c1 + c2
            low, high = floor(P * c1) + floor(P * c2), ceil(P * c1) + ceil(P * c2)
            assert low <= P * q <= high
            for raw in {0, 1, floor(P * c1), ceil(P * c1) + 1, P // 3, 2 * P}:
                if raw == 0 or low == 0:
                    continue
                w = F(0)
                u = F(raw, P)
                line = 2 * P * raw // high
                paid = line
                if raw > floor(P * c1):
                    for _ in range(10):
                        step = (raw - ceil(P * h(n, a, b, y1 + w))) * S // P
                        if step <= 0:
                            break
                        w += F(step, S)
                        assert h(n, a, b, y1 + w) <= u
                    cap = max(
                        2 * P * floor(P * c1) // high,
                        2 * P - ceil(F(2 * P * ceil(P * h(n, c, d, y2 - w)), low)),
                    )
                    paid = min(line, cap)
                assert 0 <= paid <= 2 * P and paid * q <= 2 * P * u
                for z in (F(0), F(1, 3), F(1), F(3)):
                    sa, sb = dh(n, a, b, y1 + z), dh(n, c, d, y2 - z)
                    v1, v2 = h(n, a, b, y1 + z), h(n, c, d, y2 - z)
                    rate = F(1) if sa <= sb else sb / sa
                    intercept = q - v2 - rate * v1
                    assert 0 <= rate <= 1 and intercept >= (1 - rate) * c1
                    assert paid * q <= 2 * P * (rate * u + intercept)
    assert floor(P * h(1, 48, 1, F(-16383, 16384))) + floor(P * h(1, 49, 2, F(-16383, 16384))) == 0
    print("Exact checks passed for ten-step offers, reflected caps, split lines and zero baselines")


def normalization() -> None:
    # Check the scale of the right secants in step 5 in addition to the affine proof.
    for a, b in product(range(9), repeat=2):
        if not (a or b):
            continue
        c, d = F(a, 4), F(b, 4)
        q = c + d
        for i, j in product(range(1, 7), range(b + 1)):
            u, v = c + F(i, 4), F(j, 4)
            g = 2 * min(u, q - v) / q
            assert 2 * c / q <= g <= 2 * u / q
            assert (g - 2 * c / q) / (u - c) <= 2 / q
    for i in range(17):
        z = F(i, 32)
        x, y = h(1, 0, 1, z - F(1, 2)), h(1, 0, 1, -z - F(1, 2))
        assert x == F(1, 2) + z and y == F(1, 2) - z
        assert 2 * min(x, 1 - y) == 2 * x
    m = F(16383, 16384)
    c, d = h(1, 48, 1, -m), h(1, 49, 2, -m)
    u = r(48, 1)
    q = c + d
    assert (P * c, P * d) == (F(1, 16384), F(32819, 65536))
    assert u > c and h(1, 48, 1, F(0)) == u
    assert 2 * min(u, q - h(1, 49, 2, -2 * m)) / q == F(110, 32823)
    print("Exact checks passed for the normalization in (10) and its zero-baseline exception")


def halving(lo: int, hi: int, test: Callable[[int], bool]) -> int:
    assert lo < hi and test(lo)
    answers = [k for k in range(lo, hi) if test(k)]
    assert answers == list(range(lo, max(answers) + 1))
    while hi - lo > 1:
        mid = (hi + lo) // 2
        if test(mid):
            lo = mid
        else:
            hi = mid
    assert lo == max(answers)
    return lo


def check_grid(n: int, a: int, b: int, d: int, grid: int, lines: set[int]) -> None:
    args = (n, a, b)

    def curve(y: F) -> F:
        return h(*args, y)

    def slope_at(y: F) -> F:
        return dh(*args, y)

    def extended(y: F) -> F:
        return curve(y) if y <= 0 else curve(F(0)) + slope_at(F(0)) * y

    def tangent(y: F) -> F:
        return slope_at(min(y, F(0)))

    def rhs(k: int) -> F:
        return curve(F(-k, grid))

    def ds(k: int) -> F:
        return slope_at(F(-k, grid))

    axis = [F(j, grid) for j in range(-n * grid, n * grid + 1)]
    for y, z in product(axis, repeat=2):
        assert extended(y) + tangent(y) * (z - y) <= extended(z) <= curve(z)
        if y >= 0:
            assert d * slope_at(y) <= curve(y)
            assert d * tangent(y) <= extended(y)
        if y <= z <= 0:
            assert slope_at(y) * curve(z) >= slope_at(z) * curve(y)

    def right_of_cut(k: int) -> bool:
        return d * ds(k) <= rhs(k)

    cut = halving(0, n * grid, right_of_cut)
    for o in range(1, 4):
        room = d * o
        steps = room * grid
        us = [F(i, grid) for i in range(steps + 1)]
        values: list[F] = []
        for x in range(-n * grid - steps - 1, grid + 1):
            y = F(x, grid)

            def bump(u: F, y: F = y, room: int = room, o: int = o) -> F:
                return extended(y + u) * (1 - u / room) ** o

            h0 = max(curve(y), *(bump(u) for u in us))
            values.append(h0)
            for u in us:
                if y + u <= n:
                    assert curve(y + u) * (1 - u / room) ** o <= h0
            if x <= -n * grid - steps:
                lines.add(1)
                assert h0 == 0
            elif a == 0 and b == n:
                lines.add(2)
                w = b + y
                if w >= d:
                    assert h0 == w
                else:
                    opt = (room + w) / (o + 1) - w
                    assert 0 <= opt <= room
                    assert h0 <= bump(opt) == d * ((room + w) / (room + d)) ** (o + 1)
            elif x >= -cut:
                lines.add(3)
                assert h0 == curve(y)
            else:
                lines.add(4)

                def right_of_max(k: int, steps: int = steps, x: int = x, o: int = o) -> bool:
                    return (steps + x + k) * ds(k) <= o * grid * rhs(k)

                i = halving(max(0, -x - steps), min(-x, n * grid), right_of_max)
                j = i + 1
                ui, uj = F(-i - x, grid), F(-j - x, grid)
                assert 0 <= uj < ui <= room
                lo = floor(floor(P * rhs(j)) * F(steps + x + i, steps) ** o)
                hi = ceil(ceil(P * rhs(i)) * F(steps + x + j, steps) ** o)
                assert lo <= P * bump(ui) <= P * h0 <= hi
                for u in us:
                    if u >= ui:
                        assert bump(u) <= bump(ui)
                    if u <= uj:
                        assert bump(u) <= bump(uj)
        assert all(0 <= v - u <= F(1, grid) for u, v in pairwise(values))
        assert all(u + w >= 2 * v for u, v, w in zip(values, values[1:], values[2:], strict=False))
    for i, j, k in product(range(4), repeat=3):
        if i <= j:
            assert r(a, i) * r(a, j + k) <= r(a, i + k) * r(a, j)
            for s, t in [(F(0), F(1)), (F(1, 4), F(1, 3)), (F(1, 2), F(1, 2))]:

                def roll(t0: F, z0: int) -> F:
                    return bin_avg(n, t0, lambda m: r(a, b - z0 - m))

                assert roll(s, i) * roll(t, j + k) <= roll(s, i + k) * roll(t, j)


def weights() -> None:
    for d in (1, 2):
        for den in range(1, 6):
            for i, j in product(range(den + 1), repeat=2):
                if i + j > den:
                    continue
                wins, ties = F(i, den), F(j, den)
                credit = wins + ties / d
                mean = 2 * wins + ties - 1
                assert 0 <= d * credit <= 1 + mean and -1 <= mean <= 1
        for count in range(1, 5):
            for q in product([F(0), F(1, 3), F(1, 2), F(1)], repeat=count):
                cost = d * (count - sum(q))
                for shortfall in (0, cost / 2, cost):
                    assert 0 <= shortfall <= d * count
                    assert prod(q) <= (1 - shortfall / (d * count)) ** count
    print("Exact checks passed for threshold weights and shortfall discount")


def omitted() -> None:
    lines: set[int] = set()
    grid = 4
    for n, b, a, d in product(range(1, 4), range(1, 4), range(4), [1, 2]):
        if n < b or (d == 2 and b - a < d):
            continue
        check_grid(n, a, b, d, grid, lines)
    assert lines == {1, 2, 3, 4}
    print("Exact checks passed for omitted cases, both depths and all grid lines")


def second_differences() -> None:
    # In the paragraph just before (4), 2 is the unscaled bracket.
    for c in range(-14, 15, 2):
        v0 = sum(F(max(0, c + s + t), 4) for s, t in product((-1, 1), repeat=2))
        v1 = sum(F(max(0, c - 1 + s), 2) for s in (-1, 1))
        v2 = F(max(0, c - 2))
        bracket = max(0, c + 2) - 2 * max(0, c) + max(0, c - 2)
        assert bracket == (2 if c == 0 else 0)
        assert v0 - 2 * v1 + v2 == F(bracket, 4)
    for a, b in product(range(1, 10), repeat=2):
        for j in range(b):
            k = b - 1 - j
            v = r(a, b - j) - 2 * r(a, b - j - 1) + r(a, b - j - 2)
            assert v == F(comb(a + k - 1, k), 2 ** (a + k))
    assert [r(1, k) for k in (2, 1, 0)] == [F(5, 4), F(1, 2), F(0)]
    print("Exact checks passed for the quarter factor and second difference (4)")


if __name__ == "__main__":
    signs()
    second_differences()
    equalize()
    offers()
    normalization()
    omitted()
    weights()
