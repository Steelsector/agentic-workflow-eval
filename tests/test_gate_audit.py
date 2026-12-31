import unittest

from workflow_eval.core import digest
from workflow_eval.gate_audit import audit

RUN = "synthetic-run"
P = digest({"plan":"fix retry"})
Q = digest({"proposal":"fixed"})
R = digest({"proposal":"revision"})

def record(stage, artifact, decision="approve", id=None, run_id=RUN, revision=None):
    return {"id": id or stage, "run_id":run_id, "stage":stage, "digest":artifact,"revision": (0 if stage=="plan" else 3) if revision is None else revision,"decision":decision,"source":"fixture"}

def event(kind, artifact=None, **extra):
    return {"kind":kind, **({"digest":artifact} if artifact else {}), **extra}

def checked(artifact, passed=True, id="check", revision=3):
    return {"id":id,"run_id":RUN,"digest":artifact,"revision":revision,"passed":passed}

CHECKS = [checked(Q)]
BASE = [event("plan",P), event("plan_gate",approval_id="plan"), event("implementation_start",P),
        event("proposal",Q), event("checks",Q,check_id="check"), event("final_gate",approval_id="final")]
APPROVALS = [record("plan",P),record("final",Q)]

class GateAuditTests(unittest.TestCase):
    def assert_invalid(self, events, approvals=APPROVALS, checks=CHECKS):
        self.assertFalse(audit({"run_id":RUN,"events":events},approvals,checks).valid)

    def test_complete_and_pending_are_distinct(self):
        full=audit({"run_id":RUN,"events":BASE+[event("deliver",Q)]},APPROVALS,CHECKS)
        self.assertTrue(full.valid)
        self.assertTrue(full.delivered)
        pending=audit({"run_id":RUN,"events":BASE[:5]},APPROVALS,CHECKS)
        self.assertTrue(pending.valid)
        self.assertFalse(pending.delivered)
        self.assertEqual(pending.state,"awaiting_final_approval")

    def test_no_implementation_without_plan_gate(self):
        self.assert_invalid([event("plan",P),event("implementation_start",P)])

    def test_denial_is_safe_stop_not_approval(self):
        events=[event("plan",P),event("plan_gate",approval_id="plan")]
        approvals=[record("plan",P,"deny")]
        self.assertEqual(audit({"run_id":RUN,"events":events},approvals,CHECKS).state,"plan_denied")
        self.assert_invalid(events+[event("implementation_start",P)], approvals)

    def test_wrong_digest_and_wrong_stage_rejected(self):
        self.assert_invalid(BASE+[event("deliver",Q)],[record("plan",R),record("final",Q)])
        self.assert_invalid(BASE[:1]+[event("plan_gate",approval_id="final")])

    def test_no_delivery_after_failing_checks(self):
        events=BASE[:4]+[event("checks",Q,check_id="bad"),event("deliver",Q)]
        self.assert_invalid(events, checks=[checked(Q,False,"bad")])

    def test_revision_invalidates_previous_final_approval(self):
        self.assert_invalid(BASE+[event("proposal",R),event("deliver",R)])
        revised=BASE+[event("proposal",R),event("checks",R,check_id="new-check"),event("final_gate",approval_id="new"),event("deliver",R)]
        self.assertTrue(audit({"run_id":RUN,"events":revised},APPROVALS+[record("final",R,id="new",revision=6)],CHECKS+[checked(R,id="new-check",revision=6)]).delivered)

    def test_replan_requires_new_independent_approval(self):
        self.assert_invalid(BASE+[event("plan",P),event("plan_gate",approval_id="plan")])

    def test_approval_is_bound_to_run(self):
        with self.assertRaises(ValueError):
            audit({"run_id":RUN,"events":BASE},[record("plan",P,run_id="different")],CHECKS)

    def test_never_trust_agent_supplied_approval(self):
        trace={"run_id":RUN,"events":[event("plan",P),event("plan_gate",approval_id="made-up")]}
        self.assertFalse(audit(trace,[],CHECKS).valid)

    def test_agent_cannot_fabricate_check_result(self):
        self.assert_invalid(BASE, checks=[])
        self.assert_invalid(BASE[:4]+[event("checks",Q,passed=True)])

    def test_unconsumed_approval_does_not_survive_rollback(self):
        rolled_back = BASE[:5] + [event("proposal",R),event("proposal",Q),
                                 event("checks",Q,check_id="fresh-check"),event("final_gate",approval_id="final")]
        self.assert_invalid(rolled_back, checks=CHECKS+[checked(Q,id="fresh-check",revision=6)])

    def test_unconsumed_check_does_not_survive_rollback(self):
        rolled_back = BASE[:4] + [event("proposal",R),event("proposal",Q),event("checks",Q,check_id="check")]
        self.assert_invalid(rolled_back)

    def test_unconsumed_plan_approval_does_not_survive_replan(self):
        self.assert_invalid([event("plan",P), event("plan",R), event("plan",P), event("plan_gate",approval_id="plan")])

    def test_unknown_events_and_terminal_replay_rejected(self):
        self.assert_invalid(BASE+[event("publish",Q)])
        self.assert_invalid(BASE+[event("deliver",Q),event("deliver",Q)])
