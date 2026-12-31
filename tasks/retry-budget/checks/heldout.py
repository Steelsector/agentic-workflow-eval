import sys
sys.path.insert(0, sys.argv[1])
from retry import retry
calls = []
def fail():
    calls.append(1)
    raise TimeoutError('remaining')
try:
    retry(fail, 2)
except TimeoutError as e:
    assert str(e) == 'remaining' and len(calls) == 2
else:
    raise AssertionError('must preserve final error')
try:
    retry(lambda: None, 0)
except ValueError:
    pass
else:
    raise AssertionError('invalid attempt budget')
calls.clear()
def permanent():
    calls.append(1)
    raise KeyError('bad')
try:
    retry(permanent, 3)
except KeyError:
    assert len(calls) == 1
else:
    raise AssertionError('permanent errors must propagate')
