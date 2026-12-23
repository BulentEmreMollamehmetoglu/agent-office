# Verification

Python 3.12.16. 17 regression tests passed using python -m unittest discover -s tests -v.

Live HTTP smoke on the Uvicorn entry point:

- Health: HTTP 200
- Dashboard: HTTP 200
- Transient research retry: awaiting approval; preapproval export blocked
- Human approval: local export succeeds
- Invalid citation: failed after two reviewer attempts
- Operator recovery: writer rerun, planner retained
- Recorded model calls: zero; JSONL replay: 200 synthetic input tokens

No real-provider requests, remote service calls, or external publication. Javascript parsed successfully; visual browser review not independently verified.
