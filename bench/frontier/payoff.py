"""Exact one-round payoff certificates for the low-disagreement study.

The free parameters of a wager must be fixed before the round starts. See
PAYOFF.md for the proof, its assumptions and the scope of the optimizer.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction
from functools import lru_cache
from hashlib import sha256
from math import gcd
from operator import mul

Rows = tuple[tuple[int, ...], ...]
Law = tuple[int, tuple[int, ...], int]


def _design(n: int, m: int) -> int:
    if (
        type(n) is not int
        or type(m) is not int
        or not 1 < n <= 200
        or not 0 < m < 100
        or n * m % 100
    ):
        raise ValueError("require 2..200 tasks and an integral margin count")
    return n * m // 100


def _check(rows: Rows, direction: str) -> None:
    """Rows are indexed by gain then loss. Check the entire integer lattice."""
    if type(direction) is not str or direction not in ("pass", "block"):
        raise ValueError("unknown direction")
    sign = 1 if direction == "pass" else -1
    if type(rows) is not tuple:
        raise ValueError("immutable payoff rows required")
    for g, row in enumerate(rows):
        if type(row) is not tuple or len(row) != len(rows) - g:
            raise ValueError("wrong payoff shape")
        if any(type(x) is not int or x < 0 for x in row):
            raise ValueError("nonnegative integer numerators required")
    for g, row in enumerate(rows[:-1]):
        next_row = rows[g + 1]
        for j, up in enumerate(next_row):
            x, right = row[j], row[j + 1]
            if sign * (up - x) < 0 or sign * (x - right) < 0:
                raise ValueError("payoff is not directionally monotone")
            if up + right > 2 * x:
                raise ValueError("matched mass within a task increases payoff")
            if j + 1 < len(next_row) and next_row[j + 1] > x:
                raise ValueError("matched mass across tasks increases payoff")


@lru_cache(maxsize=2)
def _laws(n: int, mean: int) -> tuple[Law, ...]:
    """Exact masses of d + Bin(h,(mean-d)/h), omitting duplicate point masses."""
    laws: list[Law] = [(mean, (1,), 1)]
    for d in range(mean):
        for h in range(mean - d + 1, n - d + 1):
            common = gcd(mean - d, h)
            u, v = (mean - d) // common, h // common
            weights = [(v - u) ** h]
            for j in range(h):
                weights.append(weights[-1] * (h - j) * u // ((j + 1) * (v - u)))
            den = v**h
            if sum(weights) != den:
                raise ArithmeticError("binomial mass mismatch")
            laws.append((d, tuple(weights), den))
    return tuple(laws)


def _maximum(row: tuple[int, ...], mean: int, scale: int) -> Fraction:
    best, base = 0, 1
    for d, weights, den in _laws(len(row) - 1, mean):
        total = sum(map(mul, weights, row[d:]))
        if total * base > best * den:
            best, base = total, den
    if best == 0:
        raise ValueError("zero payoff has no normalization")
    return Fraction(best, base * scale)


@dataclass(frozen=True, slots=True)
class Payoff:
    """Certify and normalize an integer table on construction.

    The unnormalized payoff is rows[gain][loss] / scale. The normalizer is
    its exact largest null expectation, conditioned on the observed prefix.
    """

    rows: Rows
    mean: int
    direction: str
    scale: int = 1
    normalizer: Fraction = field(init=False)

    def __post_init__(self) -> None:
        if type(self.scale) is not int or self.scale < 1:
            raise ValueError("invalid payoff denominator")
        if type(self.mean) is not int or not 0 < self.mean < len(self.rows) - 1 <= 200:
            raise ValueError("invalid margin count")
        _check(self.rows, self.direction)
        object.__setattr__(self, "normalizer", _maximum(self.rows[0], self.mean, self.scale))

    @property
    def digest(self) -> str:
        """Bind the complete table, its null and its cost to one policy input."""
        record = (
            self.direction,
            self.mean,
            self.scale,
            self.rows,
            self.normalizer.as_integer_ratio(),
        )
        return sha256(repr(record).encode("ascii")).hexdigest()

    def factor(self, loss: int, gain: int) -> Fraction:
        if (
            type(loss) is not int
            or type(gain) is not int
            or min(loss, gain) < 0
            or loss + gain >= len(self.rows)
        ):
            raise ValueError("invalid loss/gain counts")
        return Fraction(self.rows[gain][loss], self.scale) / self.normalizer


@lru_cache(maxsize=8, typed=True)
def soft_pass(n: int, m: int, k: int, stake: int = 32) -> Payoff:
    """Plateau through k losses then geometric decay, greedily adding gains."""
    mean = _design(n, m)
    if type(k) is not int or not 0 <= k <= n or type(stake) is not int or not 1 <= stake <= 64:
        raise ValueError("invalid plateau or stake")
    step = Fraction(64 - stake, 64)
    a, b = step.numerator, step.denominator
    scale = b ** (n - k)
    row = (scale,) * (k + 1) + tuple(a**j * b ** (n - k - j) for j in range(1, n - k + 1))
    rows = [row]
    while len(row) > 1:
        row = (
            2 * row[0] - row[1],
            *(min(2 * row[j] - row[j + 1], row[j - 1]) for j in range(1, len(row) - 1)),
        )
        rows.append(row)
    return Payoff(tuple(rows), mean, "pass", scale)


@lru_cache(maxsize=8, typed=True)
def terminal(n: int, m: int, direction: str, b: int) -> Payoff:
    """Least lattice majorant of the PASS 3L-2G or BLOCK 4G-3L event."""
    mean = _design(n, m)
    if type(direction) is not str or direction not in ("pass", "block") or type(b) is not int:
        raise ValueError("invalid terminal direction or cutoff")
    dl, dg = (3, -2) if direction == "pass" else (-3, 4)
    scale = 1 << n
    rows = [[0] * (n - g + 1) for g in range(n + 1)]
    for g in range(n, -1, -1):
        row = rows[g]
        for j in range(n - g, -1, -1):
            if dl * j + dg * g <= b:
                row[j] = scale
            elif j + g < n:
                row[j] = (row[j + 1] + rows[g + 1][j]) // 2
                if j + g + 2 <= n:
                    row[j] = max(row[j], rows[g + 1][j + 1])
    return Payoff(tuple(tuple(row) for row in rows), mean, direction, scale)


# End-of-campaign action menu, regenerated by check_levels() from the
# lattice construction. Prices are rounded UP in units of 2**-48. Workers
# can replay a hit using one score comparison and this exact rational bet.
_UNIT = 1 << 48
# fmt: off
_PRICES = {
    (100, 2, "pass"): (
        8117058819788, 9659956352633, 11442525812929, 13551162132791, 16051035164849,
        18985265445793, 22559391312964, 26610354529780, 31567620493136, 37169673894711,
        44149975540479, 51920651705633, 61785045395300, 72273682918130, 86400416895890,
        100397390295780, 121014747312509, 139095625739641, 152923885909855, 182575979174739,
        201612163761019, 212297157696593,
    ),
    (100, 2, "block"): (
        3357280752276, 3708749187071, 4117847353052, 4525098193840, 4993852785931,
        5535451700728, 6203552481757, 6810229974014, 7498509305873, 8289257592918,
        9095361742695, 10003165815910, 11043063322671, 12283343487375, 13451131953727,
        14779060251971, 16277428477707, 17806901385357, 19554943651929, 21511786503667,
        23723223653439, 25992975872607, 28492337406715, 31168974430498, 34178516870963,
        37429390605958, 40825869026760, 45104431431921, 49260964714552, 53447806914399,
        59022421416412, 64332446677642, 69456774104074, 77134305751255, 84009442597859,
        90020133964076, 100750566145453, 108775279437847, 115517174713940, 130702139950832,
        139609165580607, 146763937592210, 167754030946667, 176921745393765, 183631040711620,
        217273621028865, 224501515999920, 229097530667218,
    ),
    (100, 3, "pass"): (
        5383637283206, 6422490197683, 7609828165267, 9026465845093, 10691682526359,
        12669294406980, 15062217792248, 17800723294760, 21097969739403, 24909764063160,
        29526645071826, 34887558333109, 41342640744990, 48677146926815, 57775517426821,
        67827648781804, 80805455112155, 94406650477120, 106898452143999, 127018608287677,
        142584188516366, 154679318227427, 182574127395434, 201611184313086, 212267587489870,
    ),
    (100, 3, "block"): (
        3437281640581, 3821111842873, 4302495740519, 4727230883117, 5215367714390,
        5777852084367, 6344978305682, 6993453718562, 7734592265881, 8637477024913,
        9476053775629, 10417146778919, 11497096967376, 12607126056009, 13840837090672,
        15259571075027, 16922264545533, 18501600831339, 20322767050904, 22347322870881,
        24395981425303, 26803787976894, 29434506217253, 32308340049635, 35472714961674,
        38816718199401, 42267021173371, 46530205475622, 50817824667079, 55089351979526,
        61175181715163, 66531346414170, 71622408647511, 79806891857341, 86366712072538,
        92284146797094, 103635792406269, 111518833302006, 117980207373231, 133400076350413,
        141774848286606, 148338788626746, 169067613428804, 177887916060225, 184463800612918,
        217935387563184, 224947876906010, 229435317975880,
    ),
    (200, 2, "pass"): (
        3935566292509, 4643104008599, 5475945065370, 6457375790043, 7615697350711,
        8979185287576, 10593266221418, 12485924649442, 14729156652792, 17356151948173,
        20479128018009, 24125287809593, 28476648261246, 33521418966393, 39597144574319,
        46563709914777, 55076032459731, 64655487204809, 74406780340313, 88233063738739,
        101002763448367, 112319587038470, 131310239813539, 145142241420368, 155955192594436,
        183064230937420, 201986441879028, 212591743117078,
    ),
    (200, 2, "block"): (
        5192249137850, 5660375109869, 6173549357018, 6724526362492, 7328857752852,
        7989447734609, 8724573924893, 9500766330659, 10344779312835, 11275584820308,
        12276997759394, 13360693516846, 14561655623795, 15881643396438, 17264806324503,
        18810877149299, 20487515692523, 22252454418759, 24259771751979, 26412586336631,
        28684883327946, 31301810457997, 34049345665099, 36879564314024, 40332156734918,
        43827477430695, 47336686454784, 51983102055011, 56371265846786, 60631727861124,
        66881698165164, 72289781413411, 77332098163940, 85837022106876, 92322094384565,
        98053461121239, 109542533275931, 116885030384915, 123061261782548, 138148255070254,
        145917622222324, 152120329021374, 172214034628872, 180608865971365, 186851912288005,
        219552687743729, 226323834800240, 230663523487934,
    ),
    (200, 3, "pass"): (
        1785488575284, 2107611970947, 2485910361134, 2932518991353, 3458658048196,
        4079549407421, 4813373508754, 5675801046863, 6694228026155, 7892944045531,
        9308906644888, 10977465157927, 12945492259053, 15260702289699, 17998040472575,
        21212497934510, 25024819113151, 29483786071572, 34503018754967, 40779153049413,
        47633204486369, 54771888943523, 64609696168606, 74048995694620, 82997711705706,
        96840890040724, 108178245624908, 117966841291328, 134910262785037, 146706046680277,
        156108988462755, 183063302650697, 201984319850986, 212590512611036,
    ),
    (200, 3, "block"): (
        5540617246666, 6044770480223, 6582614138525, 7175058536364, 7825110431502,
        8541482482112, 9303405223360, 10135879534666, 11038157524434, 12023928345945,
        13096538673359, 14251065197671, 15557848436430, 16933469109024, 18398528006464,
        20074261169382, 21841058313919, 23698836243019, 25886943371009, 28180658753928,
        30511372922274, 33382044578925, 36268519841922, 39165719274720, 42975689017704,
        46598260920673, 50175555932292, 55261093247007, 59720705172648, 63966184483486,
        70777073061932, 76138582521898, 81052322951469, 90132408747836, 96340477940123,
        101793671408069, 113553111791384, 120402617738137, 126155560000684, 140811142168795,
        147920021525102, 153672712548714, 173373235723580, 181444215200278, 187508149156807,
        219964813251965, 226608187569385, 230886296264076,
    ),
}
# fmt: on


@lru_cache(maxsize=8, typed=True)
def levels(n: int, m: int, direction: str) -> tuple[tuple[int, Fraction], ...]:
    """Ascending (score ceiling, factor on hit) pairs. A miss pays zero."""
    mean = _design(n, m)
    if type(direction) is not str or (n, m, direction) not in _PRICES:
        raise ValueError("unregistered terminal menu")
    cuts = range(-16, 3 * mean) if direction == "pass" else range(-48 - 3 * mean, -3 * mean)
    costs = _PRICES[n, m, direction]
    return tuple((b, Fraction(_UNIT, c)) for b, c in zip(cuts, costs, strict=True))


def check_levels() -> None:
    """Verify every pinned hit factor by exact recomputation, including rounding."""
    for n in (100, 200):
        for m in (2, 3):
            for direction in ("pass", "block"):
                for b, factor in levels(n, m, direction):
                    cost = terminal(n, m, direction, b).normalizer
                    if not 1 / factor - Fraction(1, _UNIT) < cost <= 1 / factor:
                        raise ArithmeticError(f"incorrect terminal price {(n, m, direction, b)}")


if __name__ == "__main__":
    check_levels()
    print("All terminal payoff prices verified.")
