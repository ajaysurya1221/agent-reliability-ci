"""What step 0 found: how many tasks passed when each version ran all its tasks once.

These runs chose the version that we made worse, and they set the limits for the money. They do not
count for any result of the test.
"""

from bench.random_cases.live.design import HAIKU, LUNA, SONNET, TERRA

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
    ("apify", LUNA): {"before-docs": 73, "docs": 74, "head": 77, "head-cut": 70, "head-ask": 61},
    ("apify", TERRA): {"before-docs": 79, "docs": 80, "head": 80, "head-ask": 63},
    ("deepagents", LUNA): {
        "trim-old": 107,
        "trim-new": 105,
        "sentence-old": 105,
        "sentence-new": 110,
        "head": 112,
        "head-short": 24,
    },
    ("mapbox", LUNA): {  # of 17 and 29 tasks
        "oct13-old": 15,
        "oct13-new": 16,
        "today": 28,
        "no-guidance": 27,
        "no-guidance-ask": 22,
        "texts-before-oct13": 22,
        "before-tilesets": 27,
    },
}
