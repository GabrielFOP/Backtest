from dataclasses import dataclass, field
import sys

@dataclass(frozen=True, slots=True)
class Args():
    symbol: str = field(default="btcbrl")
    start_date: str = field(default="2026-02-01")
    end_date: str = field(default="2026-02-02")

def get_args() -> Args:
    raw_args = sys.argv[1:]
    if len(raw_args) == 0:
        return Args()
    elif len(raw_args) == 1:
        return Args(raw_args[0])
    elif len(raw_args) == 2:
        return Args(raw_args[0], raw_args[1])
    elif len(raw_args) == 3:
        return Args(raw_args[0], raw_args[1], raw_args[2])
    else:
        raise RuntimeError(f"Must have at most 3 args! {len(raw_args)}")
