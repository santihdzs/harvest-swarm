"""run selected experiments from reproduce.py with a worker cap (shares the cpu with training)."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))


def main():
    import harvest_swarm.experiments as ex
    import reproduce
    workers = int(os.environ.get("WORKERS", "2"))
    orig = ex.run
    reproduce.run = lambda exp, cases, seeds=ex.TEST_SEEDS: orig(exp, cases, seeds=seeds, workers=workers)
    for name in sys.argv[1:]:
        rows = getattr(reproduce, name)()
        print(name, len(rows), flush=True)


if __name__ == "__main__":
    main()
