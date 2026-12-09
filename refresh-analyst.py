"""Verify an Analyst-key capture and rebuild the local and hosted demos."""

import getpass
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from dashboard import render


def main():
    here = Path(__file__).resolve().parent
    key = os.environ.get("COINGECKO_PRO_API_KEY")
    if not key:
        if not sys.stdin.isatty():
            raise SystemExit("Open the launcher in Terminal for the private key prompt.")
        key = getpass.getpass("CoinGecko Analyst key (hidden as you type or paste): ").strip()
    if not key or any(character.isspace() for character in key):
        raise SystemExit("The CoinGecko Analyst key must be a single, nonempty value.")

    archive = here / "evidence"
    with tempfile.TemporaryDirectory(prefix="exit-depth-analyst-") as temp_dir:
        temp = Path(temp_dir)
        subprocess.run([sys.executable, "-B", str(here / "live.py"), "--sizes", "50", "200",
                        "--archive", str(temp)], check=True,
                       env={**os.environ, "COINGECKO_PRO_API_KEY": key})
        snapshot, = temp.glob("live-*.json")
        content = snapshot.read_text(encoding="utf-8")
        if key in content:
            raise SystemExit("The provider response contained the API key. The capture was discarded.")
        rows = json.loads(content)["results"]
        if len(rows) != 3 or any(row.get("pool_record", {}).get("provider") != "CoinGecko API Pro"
                                 for row in rows):
            raise SystemExit("Direct CoinGecko API capture failed for at least one pool. The demos were left as-is.")
        if any({check["input_usdc"] for check in row.get("size_checks", []) if "quote_metrics" in check}
               != {"50", "200"} for row in rows):
            raise SystemExit("At least one Jupiter quote pair failed. Retry the refresh. The demos were left as-is.")
        archive.mkdir(exist_ok=True)
        saved = archive / snapshot.name
        shutil.copyfile(snapshot, saved)

    render(archive, here / "dashboard-template.html", here / "index.html")
    shutil.copyfile(here / "index.html", here / "docs" / "index.html")
    print(f"Verified three CoinGecko API Pro pools and six Jupiter quote pairs. Saved {saved.name}.")


if __name__ == "__main__":
    main()
