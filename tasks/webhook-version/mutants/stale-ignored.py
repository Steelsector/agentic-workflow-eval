def solve(events):
    state = {}
    for ident,ver,status in events:
        if ident not in state or ver != state[ident][0]:
            state[ident]=(ver,status)
        elif ver == state[ident][0] and status != state[ident][1]:
            raise ValueError("conflict")
    return {k:v[1] for k,v in state.items()}
