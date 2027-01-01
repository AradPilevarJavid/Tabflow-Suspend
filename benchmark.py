"""Compare both heap backends on the same deterministic command streams."""

import argparse
from collections import Counter
import gc
import platform
from random import Random
from statistics import median
from time import perf_counter_ns

from tabflow.session import Session


BASE_TABS = 2048000
MIN_COMMANDS = 10_000
WORKLOADS = ("mixed", "decrease", "increase")
BACKENDS = ("binary", "fibonacci")


def make_commands(workload: str, count: int, seed: int) -> list[str]:
    """Build exactly count commands, including the initial fill and final drain."""
    rng = Random(seed)
    commands = ["FORMULA visits * 3 - idle"]
    active_roots = list(range(1, BASE_TABS + 1))
    for tab_id in active_roots:
        visits = rng.randrange(1, 1024)
        idle = rng.randrange(21)
        commands.append(f"OPEN {tab_id} parent=0 visits={visits} idle={idle}")

    # Remove a known minimum before updates so Fibonacci trees have consolidated.
    next_id = BASE_TABS + 1
    commands.extend((f"OPEN {next_id} parent=0 visits=0 idle=1000000000", "SUSPEND 1"))
    next_id += 1

    stop_at = count - 3
    iteration = 0
    while len(commands) < stop_at:
        iteration += 1
        tab_id = rng.choice(active_roots)
        if workload != "mixed":
            change = rng.randint(1, 80)
            if workload == "decrease":
                change = -change
            commands.append(f"BOOST {tab_id} {change}")
            continue

        remaining = stop_at - len(commands)
        if iteration % 503 == 0:
            commands.append(f"IDLE {rng.randint(1, 4)}")
        elif iteration % 31 == 0 and remaining >= 2:
            # A known minimum child exercises blocking and re-enabling its parent.
            commands.extend((
                f"OPEN {next_id} parent={tab_id} visits=0 idle=1000000000",
                "SUSPEND 1",
            ))
            next_id += 1
        elif iteration % 17 == 0 and remaining >= 3:
            commands.extend((
                f"OPEN {next_id} parent={tab_id} visits=3 idle=1",
                f"BOOST {next_id} {rng.choice((-25, 25))}",
                f"CLOSE {next_id}",
            ))
            next_id += 1
        elif iteration % 29 == 0 and len(active_roots) > BASE_TABS // 2:
            commands.append(f"CLOSE {tab_id}")
            active_roots.remove(tab_id)
        else:
            commands.append(f"BOOST {tab_id} {rng.randint(-80, 80)}")

    commands.extend((f"SUSPEND {count}", "LIST", "END"))
    return commands


def verify_outputs(commands: list[str]) -> None:
    """Compare every response outside the timed section and reject invalid input."""
    binary, fibonacci = (Session(backend=backend) for backend in BACKENDS)
    for index, command in enumerate(commands, start=1):
        expected = binary.execute(command)
        actual = fibonacci.execute(command)
        if expected != actual:
            raise RuntimeError(
                f"Outputs differ at command {index}: {command!r}\n"
                f"Binary: {expected[:5]!r}\nFibonacci: {actual[:5]!r}"
            )
        if any(line.startswith("Error:") for line in expected):
            raise RuntimeError(f"Invalid benchmark command {index}: {command!r}: {expected!r}")
    if not (binary.ended and fibonacci.ended):
        raise RuntimeError("Both benchmark sessions must finish.")


def measure(commands: list[str], repeats: int) -> dict[str, float]:
    samples: dict[str, list[int]] = {backend: [] for backend in BACKENDS}
    for repeat in range(repeats):
        # Alternate order to reduce systematic warmup and drift effects.
        order = BACKENDS if repeat % 2 == 0 else BACKENDS[::-1]
        for backend in order:
            gc.collect()
            session = Session(backend=backend)
            execute = session.execute
            start = perf_counter_ns()
            for command in commands:
                execute(command)
            samples[backend].append(perf_counter_ns() - start)
    return {backend: median(runs) / 1_000_000 for backend, runs in samples.items()}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--commands", type=int, default=12_000, help="commands per workload (minimum 10000)")
    parser.add_argument("--repeats", type=int, default=5, help="timed runs per heap and workload")
    parser.add_argument("--seed", type=int, default=42, help="seed for deterministic workloads")
    args = parser.parse_args()
    if args.commands < MIN_COMMANDS:
        parser.error(f"--commands must be at least {MIN_COMMANDS}")
    if args.repeats < 1:
        parser.error("--repeats must be positive")

    print(f"Python {platform.python_version()} ({platform.python_implementation()}); "
          f"{platform.system()} {platform.machine()}")
    print(f"{args.commands:,} commands per workload; seed {args.seed}; "
          f"median of {args.repeats} measured runs")
    print("Timing includes command parsing, execution and response construction; no terminal I/O.")
    print(f"{'Workload':<12} {'Binary (ms)':>12} {'Fib. (ms)':>12} {'Fib./Binary':>12}")
    for workload in WORKLOADS:
        commands = make_commands(workload, args.commands, args.seed)
        verify_outputs(commands)
        times = measure(commands, args.repeats)
        ratio = times["fibonacci"] / times["binary"]
        print(f"{workload:<12} {times['binary']:>12.2f} {times['fibonacci']:>12.2f} {ratio:>11.2f}x")
        counts = Counter(command.split(maxsplit=1)[0] for command in commands)
        counts_text = ", ".join(f"{command}={count:,}" for command, count in sorted(counts.items()))
        print(f"  Identical outputs verified ({counts_text}).")


if __name__ == "__main__":
    main()
