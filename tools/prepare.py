"""Check local components. Restore only missing pinned files when explicitly requested."""
import argparse
import hashlib
from pathlib import Path
import sys
from urllib.request import urlopen

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/badminton-rally-review/scripts"
sys.path.insert(0, str(SCRIPTS))
import bridge

MODEL = "track/shuttle_tracknet.pth"
MODEL_SHA = "08b7e904dae4fd5250d51cd82c4d58d1663351f32037df6aed77547065f026a5"
MODEL_URL = ("https://raw.githubusercontent.com/indraseptianto/badminton-rallylens/"
             "cd32b981f39e562a45d2195d20ed228e5133b9d7/models/shuttle_tracknet.pth")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    choice = parser.add_mutually_exclusive_group()
    choice.add_argument("--from-skill", type=Path, help="Existing complete local skill directory")
    choice.add_argument("--fetch", action="store_true", help="Retrieve missing pinned components from GitHub")
    args = parser.parse_args()
    expected = {f"{repo.split('/')[-1]}/{path}": sha for (repo, path), sha in bridge.FILES.items()}
    expected[MODEL] = MODEL_SHA
    if args.fetch:
        bridge.sources(True)
    for rel, sha in expected.items():
        dest = SCRIPTS / rel
        if dest.exists():
            data = dest.read_bytes()
        elif args.from_skill:
            data = (args.from_skill / "scripts" / rel).read_bytes()
        elif args.fetch and rel == MODEL:
            with urlopen(MODEL_URL, timeout=90) as response:
                data = response.read()
        else:
            parser.error(f"Missing {rel}. Use --from-skill or --fetch")
        if hashlib.sha256(data).hexdigest() != sha:
            raise ValueError(f"Unexpected content: {rel}")
        if not dest.exists():
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open("xb") as f:
                f.write(data)
        print("OK", rel)


if __name__ == "__main__":
    main()
