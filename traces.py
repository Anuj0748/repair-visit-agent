"""Explicit opt-in: publish only the two synthetic runs, never interactive input."""
import os, time, uuid
os.environ.setdefault("LANGSMITH_ENDPOINT","https://aws.api.smith.langchain.com")
os.environ["LANGSMITH_TRACING"]="true"
os.environ["LANGSMITH_PROJECT"]="repair-visit-demo"
from langsmith import Client
from langchain_core.tracers.langchain import wait_for_all_tracers
from graph import build
from fixtures import CALLS,SLOTS

def publish():
    client=Client()
    for fail in (False,True):
        rid=uuid.uuid4()
        name="detail-timeout-drill" if fail else "hindi-confirmation"
        s=dict(visit=10,key="1",text=CALLS[9][1],board={10:SLOTS[9]},human=False)
        try:
            result=build(fail=fail).invoke(s,config={"run_id":rid,"run_name":name})
            assert not fail and result["action"]=="confirmed"
        except TimeoutError:
            if not fail:
                raise
        wait_for_all_tracers()
        for _ in range(20):
            try:
                run=client.read_run(rid)
                if run.end_time:
                    break
            except Exception:
                pass
            time.sleep(1)
        else:
            raise RuntimeError(f"Trace {rid} was not recorded")
        assert bool(run.error)==fail
        print(name,client.share_run(rid))

if __name__=="__main__":
    if not os.getenv("LANGSMITH_API_KEY"):
        raise SystemExit("Set LANGSMITH_API_KEY privately first.")
    publish()
