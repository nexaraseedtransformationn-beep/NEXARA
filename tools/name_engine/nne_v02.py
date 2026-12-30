import hashlib
import csv
import argparse
from pathlib import Path

ONSETS = [
    "b", "c", "d", "f", "g", "h", "j",
    "k", "l", "m", "n", "p", "r", "s",
    "t", "v", "w", "z"
]

VOWELS = ["a", "e", "i", "o", "u"]

CODAS = ["n", "r", "l", "m", "s", "t"]

BLOCKLIST = {
    "bitcoin", "ethereum", "solana", "ripple",
    "cardano", "monero", "stellar", "polygon",
    "near", "luna", "terra", "token"
}

def digest_for(seed, index, attempt):
    raw = f"{seed}|NNE-v0.2|{index}|{attempt}"
    return hashlib.sha256(raw.encode("utf-8")).digest()

def choose(items, value):
    return items[value % len(items)]

def generate_name(digest):
    # Dua suku kata: CV + CV atau CV + CVC
    onset1 = choose(ONSETS, digest[0])
    vowel1 = choose(VOWELS, digest[1])

    onset2 = choose(ONSETS, digest[2])
    vowel2 = choose(VOWELS, digest[3])

    use_coda = digest[4] % 3 != 0
    coda = choose(CODAS, digest[5]) if use_coda else ""

    first = onset1 + vowel1
    second = onset2 + vowel2 + coda

    name = first + second
    pronunciation = first + "-" + second

    return name, pronunciation

def score_name(name):
    score = 50
    length = len(name)

    # Panjang nama
    if 5 <= length <= 6:
        score += 15
    elif length == 4 or length == 7:
        score += 8
    else:
        score -= 15

    # Dua vokal utama adalah pola dasar generator
    vowel_count = sum(name.count(v) for v in VOWELS)

    if vowel_count == 2:
        score += 15
    else:
        score -= 5

    # Hindari pengulangan huruf berlebihan
    if len(set(name)) == len(name):
        score += 8

    # Akhiran yang relatif mudah diucapkan
    if name[-1] in ("n", "r", "l", "m", "s"):
        score += 7

    # Hindari dua suku kata dengan onset yang sama
    if name[0] == name[2]:
        score -= 10

    # Hindari vokal yang sama berturut-turut
    if name[1] == name[3]:
        score -= 5

    return max(0, min(100, score))

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--seed",
        default="NEXARA|L2|TOKEN|NNE-v0.2"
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
            4 <= len(name) <= 7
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

    # Hash digunakan sebagai pemecah skor seri,
    # bukan urutan alfabetis.
    results.sort(
        key=lambda item: (
            -item["score"],
            item["sha256"]
        )
    )

    full_file = output_dir / "nne_v0.2_candidates.csv"
    top_file = output_dir / "nne_v0.2_top100.csv"

    fields = [
        "name", "pronunciation_guess", "score",
        "seed", "sha256", "status"
    ]

    for filename, data in [
        (full_file, results),
        (top_file, results[:100])
    ]:
        with filename.open(
            "w", newline="", encoding="utf-8"
        ) as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            writer.writerows(data)

    print("\nNEXARA NAME ENGINE v0.2")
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
            f"{item['pronunciation_guess']:10} "
            f"Score: {item['score']}"
        )

    print("\nFiles:")
    print(full_file)
    print(top_file)

if __name__ == "__main__":
    main()
