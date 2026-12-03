# SynSched — Compiler-Aware Intelligent Process Scheduler

An educational, local-first Python/Flask application connecting SynLang source compilation to a deterministic process scheduler. Compiler estimates directly become alternating CPU/I/O bursts; the scheduler does not require re-entering those bursts.

## Run it

```bash
python3 -m venv .venv
. .venv/bin/activate       # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python run.py
```

Open http://127.0.0.1:5000. The development server binds to all interfaces for the Arena preview; for a local-only deployment bind it to 127.0.0.1 in `run.py`. No credentials, services, or database are required.

![SynSched dashboard](images/image%201%20%284%29.png)

## Workflow

1. Select an example or edit SynLang in Workbench.
2. Compile program to inspect tokens, AST, IR, diagnostics and cost metadata.
3. Choose policy, arrival, priority, quantum and context-switch cost.
4. Compile + simulate. Inspect measured metrics and Gantt trace.
5. Compare all policies or export a JSON result. Recent experiments are in History.

The editor and compile workflow: `image 1 (1)` shows diagnostics for a failed compile, while `image 1 (5)` shows a successful compile. `image 1 (3)` shows the compiler and simulation workflow together.

![Workbench with compiler diagnostics](images/image%201%20%281%29.png)

![Workbench after a successful compile](images/image%201%20%285%29.png)

![Compiler and simulation workflow](images/image%201%20%283%29.png)

## Language

Grammar (simplified EBNF):

```text
program    := "program" ID "{" statement* "}"
statement  := "let" ID "=" expr ";" | ID "=" expr ";"
           | "repeat" INTEGER "times" "{" statement* "}"
           | "if" "(" expr ")" "{" statement* "}" ("else" "{" statement* "}")?
           | "compute" "(" expr ")" ";" | "read_input" "(" ")" ";"
           | "write_output" "(" expr ")" ";" | "print" "(" expr ")" ";"
expr       := literals, identifiers, parentheses, unary -/not/!,
              arithmetic, comparisons, and/or (standard precedence)
```

Comments start with `//`. Values are int, float or bool. Variables are declared once in their lexical block. `compute(n)` represents bounded CPU work; constant n in [0, 1,000,000] has cost 10*n. Nonconstant compute inputs use documented conservative default 100 work units. `read_input()` returns an abstract integer value and emits a five-unit I/O event. `write_output(value)` emits a five-unit I/O event. `print` is modeled as one CPU unit.

## Architecture and cost model

`src/synsched/compiler/core.py` implements location-aware lexer, recursive-descent Pratt parser, AST, semantic checking, IR lowering and deterministic static analysis.

![Compiler explorer showing token output](images/image%201%20%286%29.png)

IR CPU operations are coalesced between I/O boundaries. One simple statement costs one CPU unit; each I/O event costs five simulated time units. Repeats are expanded for exact bounded iteration counts (maximum 100,000). Branches include both arms conservatively, not as an exact path prediction. Metadata schema 1.0 records identifier, model version, demand, operation counts, workload class, assumptions, limitations and uncertainty. The model's values are simulated units, not wall-clock measurements.

`src/synsched/scheduler/sim.py` simulates FCFS, non-preemptive SJF, preemptive SRTF, RR, non-preemptive priority (lowest integer first), and deterministic ADAPTIVE. Adaptive gives priority to priority value for CPU bursts over 20, otherwise remaining CPU duration; ties are arrival then pid. I/O waiting does not occupy CPU or count as ready wait. Discrete events run on integer simulated time. Simultaneous readiness events are processed before selecting; deterministic selection resolves ties. A context-switch transition incurs configured elapsed overhead and is excluded from CPU busy time. Metrics use total elapsed interval [0, final completion], including idle and switching time.

![Manual process configuration](images/image%201%20%287%29.png)

![Scheduler simulator metrics and state transitions](images/image%201%20%288%29.png)

![Scheduler Gantt chart](images/image%201%20%289%29.png)

API: `GET /api/health`, `GET /api/examples`, `POST /api/compile` (`{source}`), `POST /api/simulate` (manual `processes` or compiler `programs`, algorithm and parameters), `POST /api/compare` (`processes`), `GET /api/history`, and `POST /api/export` (`result`, format `json` or `csv`). Errors return structured JSON and appropriate 4xx codes.

## Tests

```bash
pytest -q
```

Current test suite includes compiler metadata changes, semantic/lexical errors, I/O workload construction, FCFS metrics, RR/I/O, and Flask integration. See `tests/`.

## Experiments and methodology

Policies receive identical manually configured burst sequences in comparison mode, making scheduler comparisons independent of compiler estimation. Compiler-assisted simulation uses compiler-generated burst boundaries and costs. Actual prediction error requires a known reference workload; this educational version does not assert prediction accuracy or performance improvement. Exported results preserve actual simulation output. History is in-memory for the current server process only.

![Performance comparison across scheduling policies](images/image%201%20%2810%29.png)

![Detailed experiment comparison](images/image%201%20%2811%29.png)

![Comparison charts for scheduling metrics](images/image%201%20%2812%29.png)

![Combined compiler and performance results](images/image%201%20%282%29.png)

## Limitations and future work

This intentionally small language does not execute user data, infer runtime values, or support functions/recursion/unbounded loops. Branch analysis is conservative; compute unknowns use a default. I/O duration is a fixed model. Simulator uses integer durations and no device contention. Adaptive policy is a heuristic, not machine learning. Future extensions: branch path profiling, calibration datasets, persistent experiment store, multi-device I/O, larger type system, accessibility audit, richer comparative visualization.

## Academic report outline

1. Problem motivation and objectives
2. Related compiler and OS scheduling concepts
3. SynLang grammar and compiler architecture
4. Static cost-model assumptions and uncertainty
5. Event simulation and policy definitions
6. Integration and experiment methodology
7. Results (report actual runs; do not generalize beyond tested workloads)
8. Limitations, ethics and future work

## Viva questions and short answers

- Why IR? It exposes compiler operations separately from surface syntax and permits inspectable workload lowering.
- Why static estimates? Repeat bounds and explicit compute/I/O markers yield reproducible, safe simulated demand without executing untrusted code.
- SRTF vs SJF? SRTF preempts when a shorter remaining burst becomes ready; SJF chooses only at dispatch.
- Why is I/O excluded from waiting? Waiting metric here specifically measures READY-queue time; blocked I/O is a separate state.
- Is adaptive ML? No; it is an explicit deterministic threshold heuristic.
- Are units seconds? No, simulated time units unless independently calibrated.