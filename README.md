# Repair visit agent

A bilingual text simulation for a repair desk with 10 reservations, three technicians and four preconfirmed customers on standby. All data and prices are fictional. No calls are placed.

[Three-minute demo](demo.mp4) · [Integration design](integration.pdf) · [Recorded local run](results.json) · [Training pairs](training.jsonl)

## Run the simulation

From the repository root with Python 3.11+:

```sh
python3 run.py
python3 run.py --interactive
python3 -m unittest -v
```

The offline runner uses the same node functions with a conservative grammar, in-memory SQLite and JSON. It writes run.json. The graph test skips if dependencies are absent. In interactive mode replace the first call. Try key 3 and “Washer leaking, near Green Park, 3 pm” or key 1 and “What is the visit fee?”

### LangGraph and LangChain

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m unittest -v
python run.py --graph
# For LLM extraction, start Ollama and install the model once
ollama pull granite4.1:8b
python run.py --model --interactive
```

The graph flag runs deterministic JSON extraction through a LangChain Pydantic parser. The model flag runs the graph with ChatOllama, ChatPromptTemplate and structured output. Set MODEL to substitute another local model supporting JSON schema. The model can identify problems and landmarks in free text. Fields must appear in the reply and the time must match a supported expression. Ambiguity or a parser error holds the visit. This small simulation accepts one combined reply per call. Longer conversations, negation and mixed intents need additional evaluation.

```mermaid
flowchart TD
  A[Reserved visits] --> B[Calling agent]
  B -->|1 or 3| C[Detail agent]
  B -->|Cancel, wrong key or silence| D[Decision agent]
  C -->|Question| R[Retrieve FAQ and check answer]
  R --> D
  C -->|Structured details| D
  D -->|Urgent or unresolved| H[Human queue]
  D -->|Clear or retry| S[Update plan]
  H --> S
  S -->|More calls| B
  S -->|Batch complete| W[Fill releases from waiting list]
  W --> P[Save schedule and call records]
```

Each graph invocation carries a visit, raw key, text, reserved board, transcript, extracted fields and decision. The batch passes the updated board forward. Human review is a persisted work queue with a reason and priority. The mock ends before a human resolves it. Holds consume capacity without authorizing dispatch. A cancellation or explicit absence releases capacity. A move secures a compatible opening before dropping the old slot. Waiting customers are chosen in list order for each released hour.

Retrieval uses a small [FAQ and price list](faq.json) with curated bilingual phrases. In model mode the retrieved sentence grounds generation and an exact-match check prevents altered prices. The approved passage is the fallback. A missing or ambiguous match triggers staff review. The INR 299 inspection fee does not determine repair cost.

## Live database demonstration

Use fresh, disposable services for each run. The demo saves one snapshot per day. Replaying that day rejects duplicate inserts. Local test credentials below are only for isolated containers.

```sh
docker run -d --rm --name repair-pg -p 127.0.0.1:5432:5432 -e POSTGRES_PASSWORD=fixture postgres:16
docker run -d --rm --name repair-mongo -p 127.0.0.1:27017:27017 mongo:7
export DATABASE_URL=postgresql://postgres:fixture@localhost:5432/postgres
export MONGO_URL=mongodb://localhost:27017
# Once both databases are ready
python run.py --graph --live
docker exec -i repair-pg psql -U postgres -c "SET TIME ZONE 'Asia/Kolkata'" -f - < schedule.sql
docker exec repair-mongo mongosh repair --quiet --eval 'db.calls.findOne({visit:6})'
docker exec repair-mongo mongosh repair --quiet --eval 'db.calls.find({human:true},{visit:1,reason:1,priority:1}).toArray()'
# Remove only these temporary demo containers when finished
docker stop repair-pg repair-mongo
```

PostgreSQL keeps related customers, technicians, visits, waiting entries, responses and assignments together under foreign keys and a transaction. The [schema](schema.sql) makes (day, tech, start_hour) a primary key and (day, visit) unique. Fixed two-hour windows never overlap. [Tomorrow's query](schedule.sql) shows holds alongside dispatches so the desk can see unavailable capacity. Filter to status='dispatch' for the technician app.

MongoDB keeps variable-length conversation turns, optional extraction fields, retrieved source IDs and decision logs in one document per visit and day. An upsert makes document replay safe. SQL commits first, so a Mongo outage can leave a partial audit trail. The [production design](integration.pdf) adds an outbox and retry worker. The mock batch always starts with fresh fixtures. A production dialer must enforce stored suppression before every call.

## Eight required cases

| Visit | Input | Outcome and reason |
|---|---|---|
|1|7|Invalid key logged. Keep reservation for retry.|
|2|No answer|Log null key and hold for one retry.|
|3|1, then away|Latest statement overrides confirmation. Release 11 AM and queue rebooking.|
|4|After lunch, maybe|No precise hour. Hold for clarification.|
|5|9 AM requested|Three reservations occupy that hour. Keep the existing 11 AM hold.|
|6|Burning smell|Urgent human queue. Suppress dispatch.|
|7|Repair cost?|No total in the FAQ. Decline to quote and refer.|
|8|Stop calling|Set blocked and request manual review without calling back.|

Visit 9 cancels. Visit 10 confirms in Hindi. Waiting customers 12 and 11 take the released 11 AM and 1 PM visits. Only 10, 11 and 12 are ready for dispatch. See results.json for every transcript and one-line reason.

## LangSmith

With dependencies installed, set LANGSMITH_API_KEY privately and run **python traces.py** to publish two synthetic traces. Alternatively set that Actions secret and manually run Verify repair workflow with publish enabled. The script waits for completed runs, checks the root error flags and prints public URLs. The first run confirms visit 10. The second deliberately raises a detail-service timeout to demonstrate a failed trace. A routine human handoff is a successful graph execution. Never use real call records for public tracing.

## Review guide

1. Walk through the fixtures, keypad routing and bilingual extraction (4 minutes).
2. Compare a supported fee with case 7 and inspect the response guard (3 minutes).
3. Follow visits 3, 5 and 9 through the board and FIFO backfill (4 minutes).
4. Run the collision test and inspect the schedule and human query (4 minutes).
5. Explain the two traces, the SQL-to-Mongo failure window and the proposed outbox (5 minutes).
