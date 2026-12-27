import importlib.util, json, sqlite3, unittest
import agent as a
import storage
from fixtures import CALLS, SLOTS

class TestRepair(unittest.TestCase):
    def setUp(self):
        self.rows=a.batch(CALLS)

    def test_eight(self):
        self.assertEqual([x["action"] for x in self.rows[:8]],
            "wrong_key no_answer unavailable clarify full urgent unknown opt_out".split())
        self.assertEqual(self.rows[5]["priority"],"urgent")
        self.assertTrue(self.rows[7]["blocked"])
        self.assertEqual(self.rows[6]["source"],"missing")
        self.assertEqual(self.rows[4]["slot"],SLOTS[4])
        self.assertEqual(storage.save(self.rows)["human"],[3,4,5,6,7,8])

    def test_hindi(self):
        self.assertEqual(self.rows[9]["details"],
            dict(problem="फ्रिज ठंडा नहीं कर रहा",landmark="मंदिर",hour=15))

    def test_backfill(self):
        self.assertEqual([(r["visit"],r["slot"]) for r in self.rows[10:]],[(12,(11,1)),(11,(13,3))])
        self.assertEqual(sum(r["status"]=="dispatch" for r in self.rows),3)

    def test_collision(self):
        db=sqlite3.connect(":memory:")
        storage.populate(db,self.rows)
        self.assertEqual(db.execute("SELECT count(*) FROM responses").fetchone()[0],10)
        with self.assertRaises(sqlite3.IntegrityError):
            db.execute("INSERT INTO schedule VALUES (?,1,9,3,'dispatch','collision')",(storage.DAY,))

    def test_supported_price(self):
        r=a.batch([("1","What is the visit fee?")])[0]
        self.assertEqual(r["source"],"F1")
        self.assertIn("299",r["transcript"][-2])
        self.assertIsNone(a.retrieve("visit fee and repair cost"))

    def test_move(self):
        r=a.batch([("3","Washer leaking, near clinic, 3 pm")])[0]
        self.assertEqual((r["action"],r["slot"]),("moved",(15,1)))

    def test_ambiguous(self):
        for text in ("maybe 1 pm","after 1 pm","1 pm or 3 pm","शायद 3 बजे"):
            self.assertIsNone(a.extract(text)["hour"])

    def test_samples(self):
        lines=storage.ROOT.joinpath("training.jsonl").read_text().splitlines()
        self.assertEqual(len(lines),10)
        for line in lines:
            example=json.loads(line)
            self.assertEqual(a.extract(example["input"]),example["output"])

    @unittest.skipUnless(importlib.util.find_spec("langgraph"),"install requirements")
    def test_graph(self):
        from graph import build
        self.assertEqual(a.batch(CALLS,build().invoke),self.rows)
        with self.assertRaises(TimeoutError):
            build(fail=True).invoke(dict(visit=1,key="1",board={1:(9,1)},text="test"))
