"""Regrade an explicitly provided portable response; never trust submission claims."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import __main__ as api


def verify(prepared: Path, response: Path, claimed: Path,*,reviewed_synthetic=False):
    previous=api.validate_result(api.read(claimed))
    actual=api.grade_response(api.read(prepared/'request.json'),api.read(response),api.read(prepared/'calibration.json'),reviewed_synthetic=reviewed_synthetic)
    api.validate_result(actual)
    identical=previous==actual
    independently_graded=identical and actual['invocation_status']=='returned' and actual['scope_ok'] and all(row['status'] in ("pass","fail") for row in actual['criteria'].values())
    return {'matches_claimed_result':identical,'independently_regraded_candidate':independently_graded,
            'model_usage_or_authorship_verified':False,'status':actual['status'],'candidate_digest':actual['candidate_digest']}


def main():
    p=argparse.ArgumentParser();p.add_argument('--prepared',type=Path,required=True);p.add_argument('--response',type=Path,required=True);p.add_argument('--claimed',type=Path,required=True);p.add_argument("--reviewed-synthetic",action="store_true")
    args=p.parse_args()
    try: result=verify(args.prepared,args.response,args.claimed,reviewed_synthetic=args.reviewed_synthetic)
    except (ValueError,TypeError,KeyError,OSError) as exc: p.error(str(exc))
    print(json.dumps(result,indent=2))
    return 0 if result['independently_regraded_candidate'] else 1

if __name__=='__main__': raise SystemExit(main())
