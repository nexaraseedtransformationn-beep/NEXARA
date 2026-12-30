import hashlib
import csv
import argparse
from pathlib import Path

ONSETS = [
    "b", "c", "d", "f", "g", "h", "j",
    "k", "l", "m", "n", "p", "r", "s",
    "t", "v", "w"
]

VOWELS = ["a", "e", "i", "o", "u"]

CODAS = ["n", "r", "l", "m", "s", "t"]

BLOCKLIST = {
    "bitcoin", "ethereum", "solana", "ripple",
    "cardano", "monero", "stellar", "polygon",
    "near", "luna", "terra", "token"
}

def digest_for(seed, index, attempt):
    raw = f"{seed}|NNE-v0.1|{index}|{attempt}"
    return hashlib.sha256(raw.encode("utf-8")).digest()

def choose(items, value):
    return items[value % len(items)]

def generate_name(digest):
    first_onset = choose(ONSETS, digest[0])
    first_vowel = choose(VOWELS, digest[1])

    first_coda = ""
    if digest[2] % 3 != 0:
        first_coda = choose(CODAS, digest[2])

    second_onset = choose(ONSETS, digest[3])
    second_vowel = choose(VOWELS, digest[4])

    second_coda = ""
    if digest[5] % 4 == 0:
        second_coda = choose(CODAS, digest[5])

    first = first_onset + first_vowel + first_coda
    second = second_onset + second_vowel + second_coda

    return first + second, first + "-" + second

def score_name(name):
    score = 50
    length = len(name)
    vowels = sum(name.count(v) for v in VOWELS)

    if 5 <= length <= 7:
        score += 15
    elif length in (4, 8):
        score += 8
    else:
        score -= 15

    if vowels == 2:
        score += 15
    elif vowels == 3:
        score += 8
    else:
        score -= 8

    if len(set(name)) == len(name):
        score += 8

    if name[-1] in ("n", "r", "l", "s"):
        score += 5

    if any(name[i] == name[i+1] for i in range(len(name)-1)):
        score -= 10

    difficult_clusters = [
        "bc", "bd", "bf", "bg", "bk", "bp",
        "bt", "df", "dg", "dk", "dt", "fs",
        "gb", "gd", "gf", "gk", "gm", "gt",
        "kb", "kd", "kg", "kp", "kt",
        "lb", "lg", "lk", "lp", "lt",
        "mb", "md", "mf", "mg", "mk",
        "nb", "nd", "nf", "ng", "nk",
        "rb", "rd", "rf", "rg", "rk",
        "sb", "sd", "sf", "sg", "sk",
        "tb", "td", "tf", "tg", "tk",
        "vb", "vd", "vg", "vk", "vt"
    ]

    for cluster in difficult_clusters:
        if cluster in name:
            score -= 12

    return max(0, min(100, score))

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--seed",
        default="NEXARA|L2|TOKEN|NNE-v0.1"
    )
    parser.add_argument("--count", type=int, default=10000)
    args = parser.parse_args()

    if not 1 <= args.count <= 100000:
        raise SystemExit("Count harus antara 1 dan 100000.")

    output_dir = Path(__file__).parent / "output"
    output_dir.mkdir(exist_ok=True)

    results = []
    seen = set()
    index = 0
    attempts = 0
    max_attempts = args.count * 100

    while len(results) < args.count and attempts < max_attempts:
        digest = digest_for(args.seed, index, attempts)
        name, pronunciation = generate_name(digest)
        key = name.lower()

        attempts += 1

        if (
            4 <= len(name) <= 8
            and key not in seen
            and key not in BLOCKLIST
        ):
            seen.add(key)
            results.append({
                "name": name.upper(),
                "pronunciation_guess": pronunciation,
                "score": score_name(name),
                "seed": args.seed,
                "sha256": digest.hex(),
                "status": "UNVERIFIED"
            })

        index += 1

    results.sort(
        key=lambda item: (-item["score"], item["name"])
    )

    full_file = output_dir / "nne_v0.1_candidates.csv"
    top_file = output_dir / "nne_v0.1_top100.csv"

    fields = [
        "name", "pronunciation_guess", "score",
        "seed", "sha256", "status"
    ]

    with full_file.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(results)

    with top_file.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(results[:100])

    print("\nNEXARA NAME ENGINE v0.1")
    print("----------------------")
    print("Seed:", args.seed)
    print("Target:", args.count)
    print("Generated:", len(results))
    print("Attempts:", attempts)
    print("Unique:", len(seen))
    print("\nTOP 20 CANDIDATES")

    for i, item in enumerate(results[:20], 1):
        print(
            f"{i:02}. {item['name']:8} "
            f"{item['pronunciation_guess']:12} "
            f"Score: {item['score']}"
        )

    print("\nFiles:")
    print(full_file)
    print(top_file)

if __name__ == "__main__":
    main()
