# durable-retry-budget

Job retry scheduler with explicit clock input. add NOW; claim NOW; fail ID NOW. No external clock or mocked persistence is required.

Python 3.11+, standard library only. Entry point: cli.py. SQLite path is supplied as the first positional argument.
