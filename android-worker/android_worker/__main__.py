"""`python -m android_worker`: run trusted source from a local text file."""
import argparse
import json
from dataclasses import asdict
from pathlib import Path
from .host import HostWorker, Status

def main():
    parser = argparse.ArgumentParser(description="Host-only trusted learner code prototype (not a sandbox)")
    parser.add_argument("source", type=Path)
    parser.add_argument("--input", default="")
    parser.add_argument("--timeout", type=float, default=5)
    parser.add_argument("--output-cap", type=int, default=65536)
    args = parser.parse_args()
    worker = HostWorker(timeout=args.timeout, output_cap=args.output_cap)
    worker.start(args.source.read_text(encoding="utf-8"))
    if args.input:
        worker.send_input(args.input)
    worker.close_input()
    result = worker.wait(args.timeout + 3)
    print(json.dumps(asdict(result), ensure_ascii=False))
    return 0 if result.status is Status.OK else 1

if __name__ == "__main__":
    raise SystemExit(main())
