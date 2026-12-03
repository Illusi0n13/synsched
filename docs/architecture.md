# Architecture notes

Data flow: HTTP JSON -> compiler source pipeline -> versioned metadata -> workload builder -> discrete-event scheduler -> measured process metrics/timeline -> JSON UI visualization/export. Compiler and scheduler are separately testable. Flask routes are in `src/synsched/web/routes.py`; browser code uses same-origin fetch calls.

Security: no eval/exec, shell, user-controlled file paths, or arbitrary source execution. This unauthenticated app is intended for local educational use, not public hosting.
