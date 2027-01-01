# transactional-event-checkpoint

Persistent event consumer. apply STREAM SEQ DELTA [fail]. Fail simulates a crash after the effect write; all three persisted records must roll back.

Python 3.11+, standard library only. cli.py is the entry point.
