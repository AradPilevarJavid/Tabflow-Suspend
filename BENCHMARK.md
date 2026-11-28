# Indexed binary heap vs. Fibonacci heap

## Reproduce

```sh
python3 benchmark.py --commands 12000 --repeats 5 --seed 42
```

Each workload starts with 2,048 active root tabs and a known minimum that is suspended before the update phase. That first extraction consolidates the Fibonacci heap. The mixed workload includes both boost directions, `IDLE`, and parent/child changes through `OPEN`, `CLOSE`, and `SUSPEND`. The decrease and increase workloads each issue 9,946 boosts in one direction. Every stream finishes by draining the heap and listing the session state.

Both implementations receive exactly the same commands. The benchmark compares every response and checks that no command failed before collecting timings. Timings include command parsing, execution, and response construction; they exclude terminal I/O and the comparison pass. Run order alternates by repetition.

## Results

CPython 3.14.10 on Linux x86-64. The medians are over five runs per backend and workload, using seed 42. All 36,000 command responses matched.

| Workload (12,000 commands each) | Binary (ms) | Fibonacci (ms) | Fibonacci / binary |
| --- | ---: | ---: | ---: |
| Mixed | 81.10 | 97.85 | 1.21× |
| Decrease | 44.36 | 50.76 | 1.14× |
| Increase | 44.33 | 59.58 | 1.34× |

## Analysis

- **Decreases** produced the smallest gap. Fibonacci decrease-key is amortized `O(1)`; a binary decrease can sift up in `O(log h)` for `h` eligible tabs. The benchmark measures entire sessions, including parsing and the final drain. Most binary updates may move only a few levels, and Python object links and node bookkeeping can offset the theoretical advantage at this size. This run did not profile those costs individually.
- **Increases** produced the largest gap. The Fibonacci implementation deletes the old node and reinserts the tab, whereas the indexed binary heap repairs the existing position. Both operations have an `O(log h)` bound (amortized for Fibonacci).
- **IDLE** evaluates the expression for every active tab regardless of backend. With `a` active tabs, an expression with `t` nodes, `h` eligible tabs, and `i` eligible keys that increase, binary costs `O(a t + h)` via bottom-up heapify. Fibonacci costs amortized `O(a t + h + i log h)` by using decrease-key where possible and deleting and reinserting increases. The mixed workload uses `visits * 3 - idle`, so its `IDLE` calls decrease keys; a formula with the opposite dependence could behave differently.

The indexed binary heap was faster for these workloads and remains the default. These timings describe one runtime, heap size and family of command streams; they do not change the asymptotic bounds or predict every workload.

Reference: Michael L. Fredman and Robert E. Tarjan, *Fibonacci Heaps and Their Uses in Improved Network Optimization Algorithms*, JACM 34(3), 1987, pp. 596–615. DOI: `10.1145/28869.28874`.
