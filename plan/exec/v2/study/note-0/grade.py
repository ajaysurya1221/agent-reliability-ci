"""Grade the two requested fields against the task key."""

from tasks import Key
from world import World


def grade(text: str, key: Key, world: World) -> str:
    line = text.strip()
    if len(line.splitlines()) != 1:
        return "fail"
    fields = line.removesuffix(".").split(maxsplit=1)
    if len(fields) != 2 or fields[0] != key["order_id"]:
        return "fail"
    phone = fields[1].translate(str.maketrans("", "", " ()-"))
    return "pass" if phone == key["phone"].replace(" ", "") else "fail"
