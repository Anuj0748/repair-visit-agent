import argparse,json
from pathlib import Path
import agent, storage
from fixtures import CALLS

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--graph",action="store_true")
    p.add_argument("--model",action="store_true",help="Use LangGraph + LangChain + Ollama")
    p.add_argument("--live",action="store_true",help="Persist to fresh PostgreSQL and MongoDB")
    p.add_argument("--interactive",action="store_true")
    args=p.parse_args()
    run=agent.offline
    if args.graph or args.model:
        import graph
        run=graph.build(graph.local_model() if args.model else None).invoke
    calls=CALLS.copy()
    if args.interactive:
        print(agent.MENU)
        key=input("Visit 1 | key (blank for no answer): ").strip() or None
        print(agent.REPLIES.get(key,"Invalid key"))
        calls[0]=(key,input(agent.ASK+" ") if key in ("1","3") else "")
    result=storage.save(agent.batch(calls,run),args.live)
    for r in result["calls"]:
        print(r["visit"],r["action"],r["reason"])
    print(result["engine"],result["day"],result["schedule"],"Human queue",result["human"])
    Path("run.json").write_text(json.dumps(result,indent=2,ensure_ascii=False))
