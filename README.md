# TabFlow-Suspend

A terminal program for choosing which browser tabs to suspend. It uses an indexed binary min-heap by default. The optional Fibonacci heap runs the same command processor.

## Run

Requires Python 3.10+; no third-party packages are needed.

```sh
python3 main.py
python3 main.py examples/sample1.in
python3 main.py --heap fibonacci < examples/sample2.in
```

Enter one command per line. `END` prints the session-ending message; EOF exits quietly. Both PDF examples are in `examples/` with their expected output.

| Command | Behavior |
| --- | --- |
| `FORMULA <expression>` | Accept one scoring formula before opening any tabs. Print preorder, fully parenthesized inorder, and postorder. |
| `OPEN <id> parent=<p> visits=<v> idle=<m>` | Open a tab with a new positive integer ID. Use `0` for no parent; any other parent must be active. Visits and idle must be nonnegative. |
| `CLOSE <id>` | Delete an active or suspended tab. Its direct children become roots. A successfully opened ID cannot be reused. |
| `BOOST <id> <points>` | Add signed points to an active tab's bonus. |
| `IDLE <m>` | Advance every active tab's idle time by a nonnegative number of minutes. If any result is invalid, the entire command is rolled back. |
| `SUSPEND <k>` | Up to `k` times, suspend the eligible tab with the smallest `(score, id)`. A tab is eligible when it is active and has no active children. |
| `LIST` | Show active and suspended tabs in ascending ID order. |
| `END` | End the session. |

Formulas use `visits`, `idle`, decimal or integer literals, `+ - * / ^`, unary minus, and parentheses. `^` associates to the right, while other binary operators associate to the left. For an unambiguous negative base, use parentheses, as in `(-visits) ^ 2`. Numeric calculations use finite real floating-point numbers. Only output scores are rounded; heap comparisons use the computed values. Errors start with `Error:` and leave session state unchanged. Formula syntax errors include a 1-based position within the expression.

## Design and complexity

- **Expression tree** (`tabflow/expression.py`): the parser uses separate operator and subtree stacks, reducing each operator to a tree node. Traversals and score evaluation use explicit stacks, so deeply nested input does not require Python recursion. Parsing, printing the traversals, and one evaluation each take linear time in their input or tree size.
- **Tab relationships** (`tabflow/tabs.py`, `tabflow/session.py`): tabs link their direct children and count only active ones. Opening the first active child removes its parent from the heap. Closing or suspending the last active child makes the parent eligible immediately. Closing also unlinks the tab's direct children in time proportional to their number. A separate-chaining table gives expected constant-time ID lookup and retains closed IDs without retaining closed tabs.
- **Indexed binary heap** (`tabflow/heaps.py`): each heap member stores its array index, which is updated on swaps and moves. Removal and key changes need no search inside the heap and cost `O(log h)` for `h` eligible tabs. `IDLE` stages scores for all active tabs before changing anything, then rebuilds the heap in `O(h)` with bottom-up heapify.
- **Fibonacci heap** (`tabflow/heaps.py`): a tab stores a handle to its node. Insertion and decrease-key take amortized `O(1)`; extraction, arbitrary deletion and score increases take amortized `O(log h)`. A key increase deletes and reinserts the node. The heap uses circular lists, degree consolidation and cascading cuts.

The heap only stores currently eligible tabs, so suspension never needs to scan or set aside blocked tabs. A suspended child's score and idle time stay frozen; the parent link still exists until either end of the relationship is closed.

## Benchmark and submission

```sh
python3 benchmark.py --commands 12000 --repeats 5 --seed 42
python3 package_submission.py FirstnameLastname StudentNumber
```

See [BENCHMARK.md](BENCHMARK.md) for measured results and analysis. The second command creates `DSAProject2_FirstnameLastname_StudentNumber.zip` using your actual name and student number. Submit that ZIP on Quera.
