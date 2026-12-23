from pathlib import Path
from tempfile import TemporaryDirectory

from lab import Lab, ROLES


def drain(lab):
    for _ in range(20):
        if not any([lab.step(role) for role in ROLES]):
            return
    raise RuntimeError("Demo queue did not converge")


def check(label, actual, expected):
    if actual != expected:
        raise RuntimeError(f"{label}: expected {expected!r}, got {actual!r}")
    print(f"PASS {label}: {actual}")


def main():
    with TemporaryDirectory() as directory:
        lab = Lab(Path(directory) / "demo.db")
        first = lab.submit("reliable-apis", "research_once")
        drain(lab)
        first = lab.get(first["id"])
        check("Transient failure", first["status"], "awaiting_approval")
        check("Stage attempts", [job["attempt"] for job in first["jobs"]], [1, 2, 1, 1])
        lab.review(first["id"], first["etag"], "approve", "Demo operator")
        check("Approved local export", lab.export(first["id"])["mode"], "synthetic-local-export")

        second = lab.submit("agent-guardrails", "bad_citation")
        drain(lab)
        second = lab.get(second["id"])
        check("Invalid citation", second["status"], "failed")
        check("Review attempts", second["jobs"][3]["attempt"], 2)
        lab.retry(second["id"])
        drain(lab)
        second = lab.get(second["id"])
        check("Operator recovery", second["status"], "awaiting_approval")
        check("Manual retries", second["manual_retries"], 1)
        check("Recorded provider attempts", lab.metrics()["model_calls"], 0)


if __name__ == "__main__":
    main()
