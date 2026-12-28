import copy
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
