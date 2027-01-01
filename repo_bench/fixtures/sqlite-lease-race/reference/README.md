# sqlite-lease-race

A small persistent job queue. add PAYLOAD; claim OWNER. JSON responses and first-in-first-out ordering are part of the interface.

Python 3.11+, standard library only. Entry point: cli.py. SQLite path is supplied as the first positional argument.
