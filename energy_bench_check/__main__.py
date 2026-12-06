"""Run the checker: python3 -B -m energy_bench_check [--json] FILE."""
import sys

from .cli import main

sys.exit(main(sys.argv[1:], sys.stdout, sys.stderr))
