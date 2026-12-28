import copy
import json
import tempfile
import unittest
from pathlib import Path
import stoneway_data as m
from documents import pdf_bytes, html_preview


class StonewayTests(unittest.TestCase):
    def setUp(self):
        self.s=m.seed()
        self.quote=next(d for d in self.s["docs"] if d["number"]=="Q-0131")
        self.invoice=next(d for d in self.s["docs"] if d["type"]=="Invoice")

    def test_sample_math(self):
        c=m.calc(m.latest(self.quote))
        self.assertEqual(c["subtotal"],5140.0)
        self.assertEqual(c["hst"],668.2)
        self.assertEqual(c["total"],5808.2)
        self.assertEqual(m.balance(self.invoice),4308.2)
        self.assertEqual(m.doc_status(self.invoice),"Part paid")

    def test_calculation_discount(self):
        self.assertEqual(m.calc({"items":[{"qty":2.5,"price":20}],"discount":5,"tax":13})["total"],50.85)

    def test_revision_preserves_original_and_lineage(self):
        old=copy.deepcopy(self.quote["versions"])
        version=copy.deepcopy(m.latest(self.quote));version["items"][0]["price"]=2500
        m.revise(self.s,self.quote["id"],version,"Updated scope")
        self.assertEqual(self.quote["versions"][:len(old)],old)
        self.assertEqual(len(self.quote["versions"]),3)
        self.assertEqual(self.quote["status"],"Draft")
        contract=next(d for d in self.s["docs"] if d["type"]=="Contract")
        self.assertEqual(contract["sourceRevision"],2)
        self.assertEqual(m.calc(m.latest(contract))["total"],5808.2)

    def test_conversion_requires_approval(self):
        q=next(d for d in self.s["docs"] if d["status"]=="Sent")
        with self.assertRaises(ValueError):m.convert(self.s,q["id"])
        m.transition(self.s,q["id"],"Accepted")
        new=m.convert(self.s,q["id"])
        c=m.doc_by_id(self.s,new)
        self.assertEqual(c["type"],"Contract")
        self.assertEqual(c["status"],"Draft")
        with self.assertRaises(ValueError):m.convert(self.s,q["id"])
        m.transition(self.s,c["id"],"Signed")
        i=m.doc_by_id(self.s,m.convert(self.s,c["id"]))
        self.assertEqual(i["type"],"Invoice")
        with self.assertRaises(ValueError):m.record_payment(self.s,i["id"],1,m.today(),"Cash","")

    def test_custom_contract_preserves_quote_and_terms(self):
        q=next(d for d in self.s["docs"] if d["status"]=="Sent")
        m.transition(self.s,q["id"],"Accepted")
        original=copy.deepcopy(q)
        details=m.default_contract_details(self.s,m.latest(q),q["projectId"])
        details["companySignatory"]="Authorized Representative"
        details["specialConditions"]="Example: warranty terms to be confirmed in writing."
        details["terms"][0]["body"]="Custom project scope conditions."
        with self.assertRaises(ValueError):
            m.convert(self.s,q["id"],details,expected_revision=99)
        cid=m.convert(self.s,q["id"],details,expected_revision=len(q["versions"]))
        c=m.doc_by_id(self.s,cid)
        self.assertEqual(q,original)
        self.assertEqual(c["quoteNumber"],q["number"])
        self.assertNotEqual(c["number"],q["number"])
        self.assertEqual(m.latest(c)["items"],m.latest(q)["items"])
        self.assertEqual(m.calc(m.latest(c)),m.calc(m.latest(q)))
        self.assertEqual(c["sourceRevision"],len(q["versions"]))
        self.assertEqual(m.latest(c)["contractDetails"]["terms"][0]["body"],"Custom project scope conditions.")
        self.s["contractTemplate"][0]["body"]="Changed template for future agreements."
        self.assertEqual(m.latest(c)["contractDetails"]["terms"][0]["body"],"Custom project scope conditions.")
        html=html_preview(c,m.latest(c),1)
        for expected in ("Terms and Conditions",q["number"],c["number"],"Authorized Representative","CLIENT","COMPANY","Signature","Custom project scope conditions."):
            self.assertIn(expected,html)
        self.assertTrue(pdf_bytes(c,m.latest(c),1).startswith(b"%PDF"))
        prev=copy.deepcopy(m.latest(c))
        updated=copy.deepcopy(prev);updated["contractDetails"]["terms"][0]["body"]="Revised scope condition."
        m.revise(self.s,cid,updated,"Clarify contract clause")
        self.assertEqual(c["versions"][0],prev)
        self.assertEqual(c["versions"][1]["contractDetails"]["terms"][0]["body"],"Revised scope condition.")
        m.transition(self.s,cid,"Signed")
        invoice=m.doc_by_id(self.s,m.convert(self.s,cid))
        self.assertNotIn("contractDetails",m.latest(invoice))
        self.assertEqual(invoice["sourceNumber"],c["number"])

    def test_legacy_backup_preserves_quotes_and_no_silent_contract_changes(self):
        s=copy.deepcopy(self.s)
        s.pop("users",None);s.pop("contractTemplate",None)
        for d in s["docs"]:
            for v in d["versions"]:
                v.pop("contractDetails",None)
        restored=m.restore_demo_backup(json.dumps(s).encode())
        self.assertEqual(restored["docs"],s["docs"])
        self.assertEqual(len(restored["contractTemplate"]),9)
        contract=next(d for d in restored["docs"] if d["type"]=="Contract")
        self.assertNotIn("contractDetails",m.latest(contract))
        self.assertIn("legacy revision",html_preview(contract,m.latest(contract),1))

    def test_payment_and_overpayment(self):
        with self.assertRaises(ValueError):
            m.record_payment(self.s,self.invoice["id"],999999,m.today(),"Cash","")
        m.record_payment(self.s,self.invoice["id"],4308.2,m.today(),"Cheque","Balance")
        self.assertEqual(m.balance(self.invoice),0)
        self.assertEqual(m.doc_status(self.invoice),"Paid")

    def test_client_scope_and_completion(self):
        p=self.s["projects"][0]
        p["files"]=[{"id":"shared","shared":True},{"id":"private","shared":False}]
        visible=m.scoped(self.s,"client",[p["id"]])
        self.assertEqual(len(visible["projects"]),1)
        self.assertEqual([x["id"] for x in visible["projects"][0]["files"]],["shared"])
        self.assertTrue(all(d["projectId"]==p["id"] for d in visible["docs"]))
        self.assertTrue(all(len(d["versions"])==1 for d in visible["docs"]))
        self.assertFalse(m.scoped(self.s,"employee")["docs"])
        p["status"]="Completed"
        self.assertEqual(m.scoped(self.s,"client",[p["id"]])["projects"],[])
        self.assertEqual(m.scoped(self.s,"client",[p["id"]])["docs"],[])

    def test_pdf_and_html(self):
        for d in self.s["docs"]:
            v=m.latest(d);n=len(d["versions"])
            self.assertTrue(pdf_bytes(d,v,n).startswith(b"%PDF"))
            markup=html_preview(d,v,n)
            self.assertIn("Company Details",markup);self.assertIn("Payment Details",markup)
        text=html_preview(self.quote,m.latest(self.quote),2)
        self.assertIn("$5,140.00",text);self.assertIn("$668.20",text);self.assertIn("$5,808.20",text)

    def test_v3_document_labels_and_payment_totals(self):
        for d in self.s["docs"]:
            v=copy.deepcopy(m.latest(d))
            v["company"]["hst"]="TEST-HST-REGISTRATION"
            text=html_preview(d,v,len(d["versions"]))
            self.assertNotIn("Balance after deposit",text)
            self.assertIn("HST (13%)",text)
            if d["type"] in ("Quote","Contract"):
                self.assertIn("Required deposit",text)
                self.assertNotIn("HST No.",text)
                self.assertNotIn("TEST-HST-REGISTRATION",text)
                self.assertNotIn("Deposit terms",text)
            else:
                for label in ("HST No.","TEST-HST-REGISTRATION","Payments received","Balance due"):
                    self.assertIn(label,text)
            if d["type"]=="Quote":
                self.assertIn("Approximate start date",text)
                self.assertNotIn(">Completion<",text)

    def test_approximate_start_separate_from_contract_completion(self):
        q=next(d for d in self.s["docs"] if d["status"]=="Sent")
        old=copy.deepcopy(m.latest(q))
        v=copy.deepcopy(old)
        v["approximateStart"]=m.today(45)
        m.revise(self.s,q["id"],v,"Updated anticipated start")
        self.assertEqual(q["versions"][0],old)
        m.transition(self.s,q["id"],"Sent")
        m.transition(self.s,q["id"],"Accepted")
        details=m.default_contract_details(self.s,m.latest(q),q["projectId"])
        self.assertEqual(details["startDate"],m.today(45))
        with self.assertRaises(ValueError):
            m.convert(self.s,q["id"],details,target_completion=m.today(40))
        c=m.doc_by_id(self.s,m.convert(self.s,q["id"],details,target_completion=m.today(75)))
        self.assertEqual(m.latest(c)["completion"],m.today(75))
        self.assertEqual(m.latest(q)["completion"],old["completion"])
        self.assertEqual(m.calc(m.latest(c)),m.calc(m.latest(q)))

    def test_legacy_quote_has_no_fabricated_start(self):
        v=copy.deepcopy(m.latest(self.quote))
        v.pop("approximateStart")
        from documents import detail_rows
        rows=dict(detail_rows(self.quote,v,2))
        self.assertEqual(rows["Approximate start date"],"—")
        self.assertNotIn("Completion",rows)

    def test_sqlite_accounts_and_concurrency(self):
        with tempfile.TemporaryDirectory() as directory:
            store=m.Store(sqlite_path=str(Path(directory)/"stoneway.sqlite3"))
            store.initialize("admin@example.test","StrongPassword123!",sample=False)
            state=store.load()
            self.assertIsNotNone(m.authenticate(state,"admin@example.test","StrongPassword123!"))
            self.assertIsNone(m.authenticate(state,"admin@example.test","wrong"))
            self.assertNotIn("StrongPassword123!",str(state))
            later=copy.deepcopy(state);later["company"]["name"]="Updated"
            store.save(later,0)
            with self.assertRaises(ValueError):store.save(state,0)
            self.assertEqual(store.load()["company"]["name"],"Updated")


if __name__=="__main__":
    unittest.main()
