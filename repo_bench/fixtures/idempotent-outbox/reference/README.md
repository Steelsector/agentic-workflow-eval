# idempotent-outbox

Persistent outbound message queue. enqueue KEY BODY returns {id,created}; a conflicting request is a machine-readable nonzero exit.

Python 3.11+, standard library only. Entry point: cli.py. SQLite path is supplied as the first positional argument.
