import sys
sys.path.insert(0, sys.argv[1])
from retry import retry
calls = []
def work():
    calls.append(1)
    if len(calls) < 3:
        raise TimeoutError('temporary')
    return 'ok'
assert retry(work, 3) == 'ok' and len(calls) == 3
