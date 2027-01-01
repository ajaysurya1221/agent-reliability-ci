"""What step 0 found: how many tasks passed when each version ran all its tasks once.

These runs chose the version that we made worse, and they set the limits for the money. They do not
count for any result of the test.
"""

from bench.random_cases.live.design import HAIKU, SONNET

PASSED = {
    ("apify", HAIKU): {"before-docs": 82, "docs": 81, "head": 81, "head-cut": 74, "head-ask": 67},
    ("apify", SONNET): {
        "before-docs": 81,
        "docs": 81,
        "head": 81,
        "head-ask": 76,
        "head-ask-all": 58,
    },
    ("deepagents", HAIKU): {
        "trim-old": 113,
        "trim-new": 115,
        "head": 113,
        "head-short": 65,
        "sentence-old": 114,
        "sentence-new": 115,
    },
    ("mapbox", HAIKU): {
        "oct13-old": 27,
        "oct13-new": 30,
        "today": 52,
        "no-guidance": 45,
        "no-guidance-ask": 42,
        "texts-before-oct13": 45,
        "before-tilesets": 51,
    },
}
