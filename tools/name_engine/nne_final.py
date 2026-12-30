import hashlib, csv, json, argparse
from pathlib import Path

VERSION = "NNE-INTEGRATED-1.0-CANDIDATE"

ONSETS = [
    "b","c","d","f","g","h","j","k","l","m",
    "n","p","r","s","t","v","z"
]
VOWELS = ["a","e","i","o","u"]
CODAS = ["n","r","l","m","s","t"]

BLOCKLIST = {
    "bitcoin","ethereum","solana","ripple","cardano",
    "monero","stellar","polygon","near","luna","terra",
    "nexara","nst"
}

def digest(seed, index, attempt):
    raw = f"{VERSION}|{seed}|{index}|{attempt}"
    return hashlib.sha256(raw.encode()).digest()

def pick(items, byte):
    return items[byte % len(items)]

def make_name(h):
    parts = []
    for i in range(3):
        onset = pick(ONSETS, h[i*4])
        vowel = pick(VOWELS, h[i*4+1])
        coda = ""
        if h[i*4+2] % 3 != 0:
            coda = pick(CODAS, h[i*4+3])
        parts.append(onset + vowel + coda)

    # Dua atau tiga suku kata, ditentukan oleh hash
    syllables = 2 if h[16] % 3 == 0 else 3
    chosen = parts[:syllables]
    return "".join(chosen), "-".join(chosen)

def score(name):
    s = 50
    n = len(name)
    vowels = sum(name.count(v) for v in VOWELS)

    if 5 <= n <= 8:
        s += 15
    elif n == 4 or n == 9:
        s += 7
    else:
        s -= 15

    if 2 <= vowels <= 3:
        s += 10

    if len(set(name)) == len(name):
        s += 8

    if name[-1] in "nrlms":
        s += 7

    if any(name[i] == name[i+1] for i in range(n-1)):
        s -= 12

    awkward = [
        "bc","bd","bf","bg","bk","bp","bt",
        "db","df","dg","dk","dp","dt",
        "fb","fd","fg","fk","fp","ft",
        "gb","gd","gf","gk","gp","gt",
        "kb","kd","kf","kg","kp","kt",
        "pb","pd","pf","pg","pk","pt",
        "tb","td","tf","tg","tk","tp",
        "vb","vd","vf","vg","vk","vp"
    ]
    for pair in awkward:
        if pair in name:
            s -= 10

    return max(0, min(100, s))

def generate(seed, count):
    results, seen = [], set()
    i = attempts = 0
    while len(results) < count and attempts < count * 100:
        h = digest(seed, i, attempts)
        name, pron = make_name(h)
        key = name.lower()
        attempts += 1
        i += 1

        if not 4 <= len(name) <= 9:
            continue
        if key in seen or key in BLOCKLIST:
            continue

        seen.add(key)
        results.append({
            "name": name.upper(),
            "pronunciation": pron,
            "score": score(name),
            "initial": name[0].upper(),
            "fingerprint": hashlib.sha256(
                f"{VERSION}|{seed}|{name}".encode()
            ).hexdigest(),
            "status": "UNVERIFIED"
        })

    results.sort(key=lambda x: (-x["score"], x["fingerprint"]))
    return results, attempts

def distance(a, b):
    row = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        new = [i]
        for j, cb in enumerate(b, 1):
            new.append(min(
                new[-1] + 1,
                row[j] + 1,
                row[j-1] + (ca != cb)
            ))
        row = new
    return row[-1]

def diverse_top(results, limit=100):
    chosen, initials = [], {}
    for item in results:
        name = item["name"].lower()
        initial = name[0]
        if initials.get(initial, 0) >= 12:
            continue

        too_similar = False
        for old in chosen:
            other = old["name"].lower()
            longest = max(len(name), len(other))
            similarity = 1 - distance(name, other) / longest
            if similarity >= 0.80:
                too_similar = True
                break

        if too_similar:
            continue

        chosen.append(item)
        initials[initial] = initials.get(initial, 0) + 1
        if len(chosen) == limit:
            break
    return chosen

def write_csv(path, rows):
    fields = [
        "name","pronunciation","score","initial",
        "fingerprint","status"
    ]
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", default="NEXARA|L2|TOKEN|FINAL")
    parser.add_argument("--count", type=int, default=10000)
    args = parser.parse_args()

    if not 100 <= args.count <= 100000:
        raise SystemExit("Count harus 100 sampai 100000.")

    base = Path(__file__).parent
    out = base / "output"
    out.mkdir(exist_ok=True)

    results, attempts = generate(args.seed, args.count)

    # Reproducibility test: generate ulang dengan seed sama
    check, _ = generate(args.seed, args.count)
    fingerprint_a = hashlib.sha256(
        "".join(x["fingerprint"] for x in results).encode()
    ).hexdigest()
    fingerprint_b = hashlib.sha256(
        "".join(x["fingerprint"] for x in check).encode()
    ).hexdigest()
    reproducible = fingerprint_a == fingerprint_b

    top = diverse_top(results)

    write_csv(out / "nne_final_all.csv", results)
    write_csv(out / "nne_final_top100.csv", top)

    report = {
        "engine": VERSION,
        "seed": args.seed,
        "target": args.count,
        "generated": len(results),
        "unique": len({x["name"] for x in results}),
        "attempts": attempts,
        "reproducibility_test": "PASS" if reproducible else "FAIL",
        "top100_count": len(top),
        "generation_fingerprint": fingerprint_a,
        "external_brand_domain_ticker_check": "NOT PERFORMED",
        "language_validation": "NOT PERFORMED",
        "release_status": "CANDIDATE - NOT FINAL RELEASE"
    }

    (out / "nne_final_report.json").write_text(
        json.dumps(report, indent=2),
        encoding="utf-8"
    )

    print("\n===== NEXARA NAME ENGINE =====")
    for key, value in report.items():
        print(f"{key}: {value}")

    print("\n===== TOP 30 =====")
    for i, item in enumerate(top[:30], 1):
        print(
            f"{i:02}. {item['name']:10} "
            f"{item['pronunciation']:14} "
            f"{item['score']}"
        )

    print("\nOUTPUT:")
    print(out / "nne_final_all.csv")
    print(out / "nne_final_top100.csv")
    print(out / "nne_final_report.json")

if __name__ == "__main__":
    main()
