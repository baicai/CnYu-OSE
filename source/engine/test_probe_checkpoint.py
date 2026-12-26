"""Regression: second cohort preflight must save the first completed receipt."""
import json, unittest, uuid
from input_window import ROOT
from profile_first_stable_partial import checkpoint,cohort_preflight

class Tests(unittest.TestCase):
    def test_preflight_checkpoint_keeps_first_evidence_not_complete(self):
        out=ROOT/"data/workspace"/("probe-checkpoint-"+uuid.uuid4().hex+".json")
        assert not out.exists()
        e={"complete":False,"rows":[{"completed_fixture":"fixture1"}]}
        try:
            checkpoint(out,e)
            self.assertEqual(cohort_preflight(out,e,"first",lambda floor:10.1),10.1)
            def low(floor):
                self.assertEqual(floor,10)
                raise RuntimeError("research RAM floor 9.82 of 10 GiB")
            with self.assertRaises(RuntimeError):cohort_preflight(out,e,"second",low)
            observed=json.loads(out.read_text("utf8"))
            self.assertFalse(observed["complete"])
            self.assertEqual(observed["rows"],[{"completed_fixture":"fixture1"}])
            self.assertEqual(observed["blocked_cohort"],"second")
        finally:
            if out.exists():out.unlink()
