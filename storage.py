"""Write one immutable mock plan per day. Shared SQL for local and service tests."""
import json, os, sqlite3
from pathlib import Path
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from fixtures import SLOTS, TECH, WAIT

ROOT = Path(__file__).parent
DAY = (datetime.now(ZoneInfo("Asia/Kolkata")).date()+timedelta(days=1)).isoformat()
SCHEMA = (ROOT/"schema.sql").read_text()
QUERY = (ROOT/"schedule.sql").read_text()

def populate(conn,logs,pg=False):
    def add(table,*values):
        args = ",".join(["%s" if pg else "?"]*len(values))
        conn.execute(f"INSERT INTO {table} VALUES ({args})",values)
    for stmt in SCHEMA.split(";"):
        if stmt.strip():
            conn.execute(stmt)
    for tech,name in TECH.items():
        conn.execute("INSERT INTO technicians VALUES (%s,%s) ON CONFLICT DO NOTHING" if pg
                     else "INSERT INTO technicians VALUES (?,?)",(tech,name))
    for v in range(1,15):
        blocked = any(r["visit"]==v and r.get("blocked") for r in logs)
        if pg:
            conn.execute("INSERT INTO customers VALUES (%s,%s,%s) ON CONFLICT(id) DO UPDATE "
                         "SET blocked=customers.blocked OR excluded.blocked",(v,f"Mock {v}",blocked))
        else:
            add("customers",v,f"Mock {v}",blocked)
    for w,h in WAIT:
        add("waiting_list",DAY,w,h,any(r["visit"]==w for r in logs))
    for row in logs:
        v = row["visit"]
        add("visits",DAY,v,v,*(SLOTS[v-1] if v<=10 else (None,None)))
        if "key" in row:
            add("responses",DAY,v,1,row["key"],row["text"],row["action"])
        if row["slot"]:
            hour,tech = row["slot"]
            add("schedule",DAY,tech,hour,v,row["status"],row["reason"])

def save(logs,live=False):
    docs = [json.loads(json.dumps(dict(r,_id=f"{DAY}-{r['visit']}",day=DAY))) for r in logs]
    if live:
        import psycopg
        from pymongo import MongoClient
        with psycopg.connect(os.environ["DATABASE_URL"]) as db:
            db.execute("SET TIME ZONE 'Asia/Kolkata'")
            populate(db,logs,True)
            rows = db.execute(QUERY).fetchall()
        with MongoClient(os.environ["MONGO_URL"],serverSelectionTimeoutMS=5000) as client:
            c = client.repair.calls
            for d in docs:
                c.replace_one({"_id":d["_id"]},d,upsert=True)
            assert c.count_documents({"day":DAY})==len(docs)
            human = sorted(r["visit"] for r in c.find({"day":DAY,"human":True}))
            print("Mongo sample",c.find_one({"_id":docs[5]["_id"]}))
    else:
        db = sqlite3.connect(":memory:")
        populate(db,logs)
        rows = db.execute(QUERY.replace("CURRENT_DATE + 1","?"),(DAY,)).fetchall()
        human = [d["visit"] for d in docs if d["human"]]
    assert human==sorted(d["visit"] for d in docs if d["human"])
    assert len(rows)==sum(bool(r["slot"]) for r in logs)
    return dict(day=DAY,engine="PostgreSQL + MongoDB" if live else "SQLite + JSON",schedule=rows,human=human,calls=docs)
