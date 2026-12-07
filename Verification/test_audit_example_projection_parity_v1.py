import copy, csv, io, json, unittest
from audit_example_projection_parity_v1 import audit

PRIMARY=[{'id':'a-ex-01','text':'Hallo!','translations':[{'lang':'fa-IR','text':'سلام!'}, {'lang':'en-US','text':'Hello!'}]}]
ALIAS=[{'example_id':'a-ex-01','text_de':'Hallo!','translations':{'fa':'سلام!','en':'Hello!'}}]

def fixture(views, primary=None):
    s=io.StringIO(newline='')
    w=csv.writer(s,delimiter='\t',lineterminator='\n')
    w.writerow(['id','examples','custom_fields'])
    w.writerow(['a',json.dumps(PRIMARY if primary is None else primary,ensure_ascii=False),json.dumps(views,ensure_ascii=False)])
    return s.getvalue().encode()

class ParityTests(unittest.TestCase):
    def test_equal_with_schema_aliases(self):
        r=audit(fixture({'presentation_examples':ALIAS,'canonical_unit':{'examples':ALIAS}}))
        self.assertEqual((r['compared_views'],r['affected_cards'],r['cards_without_compared_views']),(2,0,0))
    def test_stale_persian(self):
        a=copy.deepcopy(ALIAS);a[0]['translations']['fa']='درود'
        self.assertEqual(audit(fixture({'canonical_examples':a}))['issue_counts'],{'translation_mismatch':1})
    def test_stale_english(self):
        a=copy.deepcopy(ALIAS);a[0]['translations']['en']='Goodbye!'
        self.assertEqual(audit(fixture({'canonical_unit':{'examples':a}}))['issue_counts'],{'translation_mismatch':1})
    def test_changed_german(self):
        a=copy.deepcopy(ALIAS);a[0]['text_de']='Guten Tag!'
        self.assertEqual(audit(fixture({'presentation_examples':a}))['issue_counts'],{'german_mismatch':1})
    def test_wrong_id(self):
        a=copy.deepcopy(ALIAS);a[0]['example_id']='wrong'
        self.assertEqual(audit(fixture({'presentation_examples':a}))['issue_counts'],{'example_id_order_mismatch':1})
    def test_missing_english(self):
        a=copy.deepcopy(ALIAS);del a[0]['translations']['en']
        self.assertEqual(audit(fixture({'presentation_examples':a}))['issue_counts'],{'unsupported_projection':1})
    def test_absence_is_not_coverage(self):
        self.assertEqual(audit(fixture({}))['cards_without_compared_views'],1)
    def test_duplicate_language_alias(self):
        a=copy.deepcopy(ALIAS);a[0]['translations']['en-US']='Hello!'
        self.assertEqual(audit(fixture({'canonical_examples':a}))['issue_counts'],{'unsupported_projection':1})
    def test_missing_primary(self):
        self.assertEqual(audit(fixture({'canonical_examples':ALIAS},[]))['issue_counts'],{'unsupported_primary_or_custom_fields':1})

if __name__=='__main__': unittest.main()
