"""Summarize structurally valid submissions; compare only matched task repetitions."""
from __future__ import annotations

import argparse
import collections
import json
import statistics
from pathlib import Path

from . import __main__ as api
from workflow_eval.core import COUNTERS, digest


def summarize(rows):
    n=len(rows)
    statuses=collections.Counter(r['status'] for r in rows)
    criteria=collections.Counter(c['status'] for r in rows for c in r['criteria'].values())
    native={k:{'observed':len(values),'total':sum(values) if values else None} for k in COUNTERS for values in [[r['usage'][k] for r in rows if type(r['usage'][k]) is int]]}
    durations=[r['duration_ms'] for r in rows if type(r['duration_ms']) is int]
    return {'attempts':n,'verified':statuses['pass'],'failed':statuses['fail'],'blocked':statuses['blocked'],
            'criteria':dict(criteria),'scope_violations':sum(not r['scope_ok'] for r in rows),
            'unique_tasks':len({(r['tier'],r['task'],r['task_revision']) for r in rows}),
            'native_tokens':native,'duration_observed':len(durations),'mean_duration_ms':statistics.mean(durations) if durations else None}


def match_key(row):
    return tuple(row[k] for k in ('tier','task','task_revision','condition_digest','repeat'))


def report(data,left=None,right=None):
    api.validate_submission(data)
    groups={}
    for r in data['results']:
        group=groups.setdefault(digest(r['configuration']),{'configuration':r['configuration'],'rows':[]})
        group['rows'].append(r)
    summary={k:{'configuration':v['configuration'],**summarize(v['rows'])} for k,v in sorted(groups.items())}
    comparison=None
    if left is None and right is None and len(groups)==2:
        left,right=sorted(groups)
    if left is not None or right is not None:
        api.require(left in groups and right in groups and left!=right,'choose two listed configuration IDs')
        l,r=groups[left],groups[right]
        a={match_key(x):x for x in l['rows']};b={match_key(x):x for x in r['rows']}
        matched=sorted(a.keys()&b.keys())
        comparison={'left':left,'right':right,'matched_pairs':len(matched),'left_only':len(a.keys()-b.keys()),'right_only':len(b.keys()-a.keys()),
                    'changed_configuration':{k:[l['configuration'][k],r['configuration'][k]] for k in l['configuration'] if l['configuration'][k]!=r['configuration'][k]},
                    'left_matched':summarize([a[k] for k in matched]),'right_matched':summarize([b[k] for k in matched]),
                    'transitions':dict(collections.Counter(a[k]['status']+'->'+b[k]['status'] for k in matched)),
                    'pairs':[{'tier':k[0],'task':k[1],'task_revision':k[2],'condition_digest':k[3],'repeat':k[4],
                              'left':a[k]['status'],'right':b[k]['status']} for k in matched]}
    return {'provenance':'structurally valid self-reported submission, not independently attested','groups':summary,'comparison':comparison,
            'limitations':['Matching task revisions and repetitions is necessary but does not prove a causal model/harness comparison. Inspect changed configuration and runtime settings.',
                           'Native counters retain missing observations; different provider counter semantics cannot be equated to subscription or dollar cost.']}


def main():
    p=argparse.ArgumentParser();p.add_argument('submission',type=Path);p.add_argument('--left');p.add_argument('--right');p.add_argument('--out',type=Path)
    a=p.parse_args()
    try: result=report(api.read(a.submission),a.left,a.right)
    except (ValueError,TypeError,KeyError,OSError) as exc: p.error(str(exc))
    text=json.dumps(result,indent=2)+'\n'
    if a.out:a.out.write_text(text,encoding='utf-8')
    print(text)
if __name__=='__main__':main()
