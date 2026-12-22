import csv, json, collections
from pathlib import Path


def load(name):
    return json.loads(Path("data/" + name + ".json").read_text())


if __name__ == "__main__":
    for name, n in [("restaurants", 120), ("dishes", 3000)]:
        rows = load(name)
        assert len(rows) == n
        for i, (x, y) in enumerate(
            zip(rows, csv.DictReader(open("data/" + name + ".csv")), strict=True), 1
        ):
            assert x["id"] == ("R%03d" if n == 120 else "D%04d") % i
            assert {
                k: ";".join(v) if isinstance(v, list) else str(v) for k, v in x.items()
            } == y, (x["id"], y)
    assert collections.Counter(d["restaurant_id"] for d in rows) == {
        r["id"]: 25 for r in load("restaurants")
    }
    assert all(
        d["price"] > 0
        and d["prep_minutes"] > 0
        and d["veg_type"] in ("veg", "egg", "nonveg")
        for d in rows
    )
    assert [
        i["id"] for i in load("intents") if i["profile"] and i["text"] and i["expect"]
    ] == list(range(1, 41))
    print("120 restaurants, 3000 dishes, 40 intents verified")
