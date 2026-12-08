"""Synthetic controls for explicit Stage5 example parity admission."""
import copy
import hashlib
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"Tools"))
from build_quality_gated_lexical_candidate_v1 import require_example_parity
from test_audit_example_projection_parity_v1 import ALIAS, fixture

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

class Stage5ExampleParityTests(unittest.TestCase):
    def test_explicit_supported_source(self):
        raw=fixture({"presentation_examples":ALIAS})
        report=require_example_parity(raw,sha(raw))
        self.assertEqual((report["cards"],report["compared_views"],report["issues"]),(1,1,0))
    def test_wrong_expected_source_hash(self):
        raw=fixture({"presentation_examples":ALIAS})
        with self.assertRaisesRegex(ValueError,"EXAMPLE_PARITY_SOURCE_SHA_MISMATCH"):
            require_example_parity(raw,"0"*64)
    def test_missing_projection_does_not_pass(self):
        raw=fixture({})
        with self.assertRaisesRegex(ValueError,"EXAMPLE_PROJECTION_PARITY_BLOCKED"):
            require_example_parity(raw,sha(raw))
    def test_translation_mismatch_blocks(self):
        a=copy.deepcopy(ALIAS)
        a[0]["translations"]["en"]="Goodbye!"
        raw=fixture({"presentation_examples":a})
        with self.assertRaisesRegex(ValueError,"EXAMPLE_PROJECTION_PARITY_BLOCKED"):
            require_example_parity(raw,sha(raw))

if __name__=="__main__":
    unittest.main()
