from copy import deepcopy
def solve(defaults, overrides):
    result = deepcopy(defaults)
    for k,v in overrides.items():
        if isinstance(v,dict) and isinstance(result.get(k),dict):
            result[k] = solve(result[k],v)
        else:
            if v is not None: result[k] = deepcopy(v)
    return result
