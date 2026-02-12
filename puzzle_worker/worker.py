"""
Distributed ticket worker client.

Fetches tickets from the ticket server, runs cuBitCrack to scan the key range
(including 3 proof-of-work challenge addresses), and submits results back.

Usage
-----
    puzzle-worker --server http://192.168.1.100:9000 --puzzle 71
    python -m puzzle_worker --server http://192.168.1.100:9000 --puzzle 71
"""

import argparse
import os
import re
import socket
import subprocess
import sys
import tempfile
import time

import requests

# ── Defaults (overridable via env vars) ──────────────────────────
DEFAULT_SERVER = os.environ.get("PUZZLE_SERVER", "https://scratchoff.chaoscorestorm.com")
DEFAULT_PUZZLE = int(os.environ.get("PUZZLE_NUMBER", "71"))
_BITCRACK_NAME = "cuBitCrack.exe" if sys.platform == "win32" else "cuBitCrack"
DEFAULT_BITCRACK = os.environ.get("PUZZLE_BITCRACK", _BITCRACK_NAME)

# BitCrack output patterns
RE_ADDRESS = re.compile(r"Address:\s*(\S+)", re.IGNORECASE)
RE_PRIVKEY = re.compile(r"Private\s*key:\s*([0-9a-fA-F]+)", re.IGNORECASE)
RE_STATUS = re.compile(
    r"(\d+[\d,.]*)\s*([MKG]?)Key/s\s*\(([0-9,]+)\s*total\)",
    re.IGNORECASE,
)


# ── Server communication ────────────────────────────────────────

def fetch_ticket(server_url: str, puzzle: int, worker_id: str) -> dict:
    resp = requests.get(
        f"{server_url}/ticket",
        params={"puzzle": puzzle, "worker_id": worker_id},
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()


def submit_result(server_url: str, data: dict) -> dict:
    resp = requests.post(
        f"{server_url}/submit",
        json=data,
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()


def server_status(server_url: str, puzzle: int) -> dict:
    resp = requests.get(
        f"{server_url}/status",
        params={"puzzle": puzzle},
        timeout=15,
    )
    resp.raise_for_status()
    return resp.json()


# ── BitCrack execution ──────────────────────────────────────────

def run_bitcrack(
    bitcrack_path: str,
    target_address: str,
    challenge_addresses: list[str],
    start_hex: str,
    end_hex: str,
) -> dict[str, str]:
    """
    Run cuBitCrack over [start_hex, end_hex] searching for the target address
    and the 3 challenge addresses.

    Returns {address: private_key_hex} for every key found.
    """
    # Write all target addresses to a temp file
    all_targets = [target_address] + challenge_addresses
    targets_file = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".txt", delete=False, prefix="targets_"
        ) as f:
            for addr in all_targets:
                f.write(addr + "\n")
            targets_file = f.name

        # Build cuBitCrack command
        cmd = [
            bitcrack_path,
            "--keyspace", f"{start_hex}:{end_hex}",
            "-i", targets_file,
            "-c",  # compressed keys only
        ]

        found: dict[str, str] = {}
        current_address: str | None = None
        last_rate = ""

        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
        )

        for raw_line in proc.stdout:  # type: ignore[union-attr]
            # BitCrack uses \r (carriage return) for progress updates.
            # In a pipe, \r doesn't create a line boundary, so progress
            # text and found-key text can merge into one \n-delimited line.
            # Split by \r to handle each segment independently.
            for line in raw_line.split("\r"):
                line = line.strip()
                if not line:
                    continue

                # Found-key output comes as Address: … then Private key: …
                # Check these BEFORE status because BitCrack can merge
                # progress text and [Info] Address onto the same line.
                m = RE_ADDRESS.search(line)
                if m:
                    current_address = m.group(1)

                m = RE_PRIVKEY.search(line)
                if m and current_address:
                    found[current_address] = m.group(1)
                    tag = (
                        "PUZZLE KEY"
                        if current_address == target_address
                        else "challenge"
                    )
                    print(f"\n  Found {tag}: {current_address} = {m.group(1)}")
                    current_address = None

                # Progress line
                m = RE_STATUS.search(line)
                if m:
                    last_rate = f"{m.group(1)} {m.group(2)}Key/s  ({m.group(3)} total)"
                    print(f"\r  {last_rate}", end="", flush=True)

        proc.wait()
        if last_rate:
            print()  # newline after progress

        return found

    finally:
        if targets_file and os.path.exists(targets_file):
            os.unlink(targets_file)


# ── Main loop ────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Distributed Bitcoin Puzzle Worker",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
environment variables:
  PUZZLE_SERVER    Server URL       (default: https://scratchoff.chaoscorestorm.com)
  PUZZLE_NUMBER    Puzzle number    (default: 71)
  PUZZLE_BITCRACK  BitCrack path    (default: cuBitCrack.exe)

examples:
  puzzle-worker --server http://192.168.1.50:9000 --puzzle 71
  puzzle-worker --bitcrack ./cuBitCrack.exe --loops 10
  python -m puzzle_worker --server http://10.0.0.5:9000
        """,
    )
    parser.add_argument("--server", default=DEFAULT_SERVER, help="Ticket server URL")
    parser.add_argument("--puzzle", type=int, default=DEFAULT_PUZZLE, help="Puzzle number")
    parser.add_argument("--worker-id", default=None, help="Worker identifier")
    parser.add_argument("--bitcrack", default=DEFAULT_BITCRACK, help="Path to cuBitCrack")
    parser.add_argument("--loops", type=int, default=0, help="Tickets to process (0 = infinite)")
    parser.add_argument("--retry-delay", type=int, default=10, help="Seconds between retries on error")
    args = parser.parse_args()

    if not args.worker_id:
        args.worker_id = f"{socket.gethostname()}-{os.getpid()}"

    print("=" * 60)
    print("  Bitcoin Puzzle Distributed Worker")
    print("=" * 60)
    print(f"  Worker ID : {args.worker_id}")
    print(f"  Server    : {args.server}")
    print(f"  Puzzle    : #{args.puzzle}")
    print(f"  BitCrack  : {args.bitcrack}")
    print(f"  Loops     : {'infinite' if args.loops == 0 else args.loops}")
    print("=" * 60)
    print()

    # Verify BitCrack exists
    if not os.path.isfile(args.bitcrack):
        # Try PATH
        try:
            subprocess.run(
                [args.bitcrack, "--help"],
                capture_output=True, timeout=5,
            )
        except FileNotFoundError:
            print(f"ERROR: cuBitCrack not found at '{args.bitcrack}'")
            print("Download from: https://github.com/brichard19/BitCrack/releases")
            sys.exit(1)
        except subprocess.TimeoutExpired:
            pass  # it exists, just hung

    # Verify server is reachable
    try:
        requests.get(f"{args.server}/health", timeout=5)
        print("Server is reachable.\n")
    except Exception as e:
        print(f"WARNING: Cannot reach server: {e}\n")

    count = 0
    while args.loops == 0 or count < args.loops:
        count += 1
        t0 = time.time()
        try:
            # ── 1. Fetch ticket ──────────────────────────────
            print(f"[Ticket {count}]  Requesting work...")
            ticket = fetch_ticket(args.server, args.puzzle, args.worker_id)

            idx = ticket["ticket_index"]
            print(f"  Index     : {idx}")
            print(f"  Range     : {ticket['range_start']}  →  {ticket['range_end']}")
            print(f"  Target    : {ticket['target_address']}")
            print(f"  Challenges: {len(ticket['challenge_addresses'])} addresses")

            # ── 2. Run BitCrack ──────────────────────────────
            print("  Scanning with cuBitCrack...")
            start_hex = ticket["range_start"].replace("0x", "")
            end_hex = ticket["range_end"].replace("0x", "")

            found = run_bitcrack(
                args.bitcrack,
                ticket["target_address"],
                ticket["challenge_addresses"],
                start_hex,
                end_hex,
            )

            elapsed = time.time() - t0

            # ── 3. Categorise results ────────────────────────
            challenge_keys: list[str] = []
            for addr in ticket["challenge_addresses"]:
                if addr in found:
                    challenge_keys.append(found[addr])
                else:
                    print(f"  WARNING: challenge address not found: {addr}")

            found_key: str | None = found.get(ticket["target_address"])
            if found_key:
                print(f"\n  *** PUZZLE KEY FOUND: {found_key} ***\n")

            # ── 4. Submit proof ──────────────────────────────
            passed = len(challenge_keys) == len(ticket["challenge_addresses"])
            if passed:
                result = submit_result(args.server, {
                    "puzzle_number": args.puzzle,
                    "ticket_index": idx,
                    "worker_id": args.worker_id,
                    "challenge_keys": challenge_keys,
                    "found_key": found_key,
                })
                print(f"  Result    : {result['message']}")
            else:
                print(
                    f"  FAILED: only {len(challenge_keys)}/"
                    f"{len(ticket['challenge_addresses'])} challenges found — skipping submit"
                )

            print(f"  Time      : {elapsed:.1f}s")
            print()

        except KeyboardInterrupt:
            print("\nWorker stopped by user.")
            break

        except requests.HTTPError as e:
            print(f"  Server error: {e.response.status_code} {e.response.text}")
            print(f"  Retrying in {args.retry_delay}s...\n")
            time.sleep(args.retry_delay)

        except Exception as e:
            print(f"  Error: {e}")
            print(f"  Retrying in {args.retry_delay}s...\n")
            time.sleep(args.retry_delay)

    # Final status
    try:
        st = server_status(args.server, args.puzzle)
        print(f"\n{'=' * 60}")
        print(f"  Puzzle #{st['puzzle_number']}  Coverage: {st['coverage_pct']:.8f}%")
        print(f"  Checked: {st['checked']:,}  Leased: {st['leased']:,}  Remaining: {st['remaining']:,}")
        print(f"{'=' * 60}")
    except Exception:
        pass


if __name__ == "__main__":
    main()
