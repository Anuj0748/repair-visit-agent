"""Pure state transitions shared by the LangGraph and offline runners."""
import json
import re
from pathlib import Path
from typing import TypedDict
from fixtures import SLOTS, WAIT

FAQ = json.loads(Path(__file__).with_name("faq.json").read_text())
MENU = "Press 1 to confirm tomorrow’s visit, 2 to cancel, 3 to reschedule."
ASK = "What is the appliance problem, nearest landmark and preferred time (9 am, 11 am, 1 pm or 3 pm)?"
REPLIES = {"1":"Thanks for confirming.", "2":"Your visit is cancelled.",
           "3":"Let's check another slot.", None:"No answer recorded."}

class State(TypedDict, total=False):
    visit: int
    key: str | None
    text: str
    board: dict
    transcript: list
    details: dict
    source: str
    action: str
    reason: str
    human: bool
    priority: str
    blocked: bool
    error: str

def call(s):
    key = s["key"]
    log = [MENU, key, REPLIES.get(key, "Invalid key. Please use 1, 2 or 3.")]
    if key in ("1","3"):
        log.append(ASK)
    if s["text"]:
        log.append(s["text"])
    return {"transcript":log}

def needs_details(s):
    return s["key"] in ("1","3") or bool(s["text"])

def extract(text):
    """Conservative grammar for offline fixtures. Unknown fields stay null."""
    t = text.lower().translate(str.maketrans("०१२३४५६७८९","0123456789"))
    parts = re.split(r"[,;।]", t)
    problem = next((p.strip() for p in parts if re.search(
        r"leak|broken|noise|not (?:cooling|working|starting)|burning|smoke|रिस|खराब|नहीं कर|आवाज़|जलने|धुआ",p)),None)
    landmark = re.search(r"(?:near |opposite )([^,;.]+)|(?:^|[,;])\s*([^,;]+?) के पास",t)
    hours = [h for h,pat in [(9,r"\b9\s*(?:am|बजे)"),(11,r"\b11\s*(?:am|बजे)"),
                             (13,r"\b1\s*(?:pm|बजे)|\b13:00"),(15,r"\b3\s*(?:pm|बजे)|\b15:00")]
             if re.search(pat,t)]
    return dict(problem=problem, landmark=(landmark[1] or landmark[2]).strip() if landmark else None,
                hour=hours[0] if len(hours)==1 and not re.search("maybe|शायद|after|before",t) else None)

def retrieve(t):
    if re.search("repair cost|total|parts|मरम्मत| and | और ",t):
        return None
    hits = [d for d in FAQ if any(term in t for term in d["terms"])]
    return hits[0] if len(hits)==1 else None

def detail(s, parser=extract, generate=None):
    t = s["text"].lower()
    doc = retrieve(t)
    if doc or re.search(r"\?|how much|कितना|क्या|cost|price",t):
        answer = "I don't have that information. A person will review your question."
        if doc:
            answer = doc["answer"]
            if generate:
                # Only allow a verbatim retrieved answer.
                candidate = generate(t, answer)
                if candidate.strip() == answer:
                    answer = candidate.strip()
        return dict(source=doc["id"] if doc else "missing",transcript=s["transcript"]+[answer])
    return {"details":parser(t)}

def decide(s):
    v, key, t = s["visit"], s["key"], s["text"].lower()
    board = s["board"].copy()
    blocked = bool(re.search("do not call|don't call|stop calling|फोन मत|कॉल मत",t))
    def finish(action,reason):
        return dict(board=board,action=action,reason=reason,blocked=blocked,
                    transcript=s["transcript"]+[reason])
    if re.search("burning|smoke|spark|जलने|धुआ|चिंगारी",t):
        return finish("urgent","Urgent hazard reported. Dispatch paused for immediate human review.")
    if blocked:
        return finish("opt_out","Future calls stopped. Visit status needs manual review.")
    if re.search("not be home|won't be home|घर पर नहीं|cancel|रद्द",t) or key=="2":
        board.pop(v)
        return finish("cancel" if key=="2" or re.search("cancel|रद्द",t) else "unavailable",
                      "Visit released because the customer cancelled or will be away.")
    if key is None:
        return finish("no_answer","Hold for one retry because nobody answered.")
    if key not in ("1","3"):
        return finish("wrong_key","Hold for retry because the key was invalid.")
    if s.get("error"):
        return finish("review","Extraction failed. Verify the details manually.")
    if s.get("source")=="missing":
        return finish("unknown","No supported FAQ answer. Refer the question to staff.")
    d = s.get("details",{})
    if not all(d.get(k) for k in ("hour","landmark","problem")):
        return finish("clarify","Hold until staff confirm the problem, landmark and exact time.")
    old = board[v]
    if old[0]==d["hour"] and key=="1":
        return finish("confirmed","Details match the reserved time. Keep the original technician.")
    if old[0]==d["hour"]:
        return finish("clarify","Requested time matches the old slot. Ask for another time.")
    free = next((x for x in SLOTS if x[0]==d["hour"] and x not in board.values()),None)
    if not free:
        return finish("full","Requested time is full. Hold the original and ask about alternatives.")
    board[v] = free
    return finish("moved",f"Requested opening available. Moved to {free[0]}:00 with T{free[1]}.")

def review_needed(s):
    return s["action"] in {"urgent","opt_out","unknown","clarify","full","review","unavailable"}

def handoff(s):
    return {"human":True,"priority":"urgent" if s["action"]=="urgent" else "normal"}

def offline(s):
    s = {**s,**call(s)}
    if needs_details(s):
        s.update(detail(s))
    s.update(decide(s))
    if review_needed(s):
        s.update(handoff(s))
    return s

def batch(calls, run=offline):
    board = dict(enumerate(SLOTS[:len(calls)],1))
    logs = []
    for v,(key,text) in enumerate(calls,1):
        s = run(dict(visit=v,key=key,text=text,board=board,human=False))
        board = s.pop("board")
        logs.append(s)
    # Only replace openings actually released from the original ten.
    for slot in SLOTS[:len(calls)]:
        if slot in board.values():
            continue
        w = next((w for w,h in WAIT if h==slot[0] and w not in board),None)
        if w:
            board[w] = slot
            logs.append(dict(visit=w,action="backfill",human=False,
                             reason="First preconfirmed waiting customer matching the opening."))
    for row in logs:
        v = row["visit"]
        row["slot"] = board.get(v)
        row["status"] = ("dispatch" if row["action"] in ("confirmed","moved","backfill")
                         else "hold" if v in board else "released")
    return logs
