"""Run live tests; token comes from DEMO_TOKEN or a local .demo-token file."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen

APP = "uc06-feedback-ese"


def aws(*args):
    output = subprocess.check_output(
        ["aws", "--region", "ap-south-1", "--no-cli-pager", *args, "--output", "json"], text=True)
    return json.loads(output)


def utc():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def request(base, token, path, method="GET", body=None, drill=False):
    headers = {"Content-Type": "application/json"}
    if drill:
        headers["X-UC06-Drill"] = "true"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = Request(base.rstrip("/") + path, headers=headers, method=method,
                  data=json.dumps(body).encode() if body is not None else None)
    try:
        result = urlopen(req, timeout=10)
    except HTTPError as error:
        result = error
    with result:
        return {"status": result.status, "release": result.headers.get("X-Release"),
                "version": result.headers.get("X-Lambda-Version"), "body": json.loads(result.read())}


def smoke(base, token):
    results = {}
    def check(name, status, path, method="GET", body=None, auth=True):
        result = request(base, token if auth else "", path, method, body)
        results[name] = result
        assert result["status"] == status, (name, status, result)
        return result["body"]

    check("unauthorized", 401, "/feedback", auth=False)
    check("health", 200, "/health")
    example = {"comment": "UC06 live test", "rating": 5}
    record = check("create", 201, "/feedback", "POST", example)
    item = "/feedback/" + record["id"]
    try:
        assert check("get", 200, item) == record
        listed = check("list", 200, "/feedback")
        assert record in listed["items"], listed
        updated = {"comment": "UC06 live test updated", "rating": 4}
        assert check("update", 200, item, "PUT", updated) == {"id": record["id"], **updated}
        check("invalid_rating", 400, "/feedback", "POST", {"comment": "test", "rating": True})
        check("invalid_id", 400, "/feedback/invalid")
        check("unsupported", 405, "/feedback", "PATCH")
    finally:
        check("delete", 200, item, "DELETE")
    check("get_deleted", 404, item)
    check("update_deleted", 404, item, "PUT", example)
    check("delete_again", 404, item, "DELETE")
    return results


def sample(base, token, count, pool, drill=False):
    totals = Counter()
    while count > 0:
        size = min(count, 5)
        for result in pool.map(lambda _: request(base, token, "/health", drill=drill), range(size)):
            tag = f'{result["status"]}/{result["release"]}/{result["version"]}'
            totals[tag] += 1
        count -= size
        if count:
            time.sleep(0.85)
    return dict(totals)


def alias():
    result = aws("lambda", "get-alias", "--function-name", APP, "--name", "live")
    return {"primary": result["FunctionVersion"],
            "weights": result.get("RoutingConfig", {}).get("AdditionalVersionWeights", {})}


def observe(base, token, evidence, output, count, expect_rollback):
    with ThreadPoolExecutor(max_workers=5) as pool:
        deadline = time.monotonic() + 900
        prior = alias()
        evidence["before"] = {"at": utc(), "alias": prior, "responses": sample(base, token, 10, pool)}
        while time.monotonic() < deadline:
            current = alias()
            if current["weights"]:
                break
            time.sleep(4)
        else:
            raise RuntimeError("No weighted alias became visible before timeout")
        candidate = next(iter(current["weights"]))
        evidence["weighted"] = {"at": utc(), "alias": current, "windows": []}
        while current["weights"] and time.monotonic() < deadline:
            window = {"start": utc(), "responses": sample(base, token, min(count, 50), pool, drill=expect_rollback), "end": utc()}
            window["closing_alias"] = alias()
            evidence["weighted"]["windows"].append(window)
            output.write_text(json.dumps(evidence, indent=2))
            current = window["closing_alias"]
            if current["weights"]:
                time.sleep(4)
        expected = prior["primary"] if expect_rollback else candidate
        evidence["after"] = {"at": utc(), "alias": current, "responses": sample(base, token, 40, pool)}
        assert not current["weights"] and current["primary"] == expected, evidence["after"]
        assert all(key.startswith("200/") and key.endswith("/" + expected)
                   for key in evidence["after"]["responses"]), evidence["after"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["smoke", "canary", "rollback"])
    parser.add_argument("--url")
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--window-size", type=int, default=50)
    args = parser.parse_args()
    token = os.environ.get("DEMO_TOKEN") or Path(".demo-token").read_text().strip()
    base = args.url
    if not base:
        stack = aws("cloudformation", "describe-stacks", "--stack-name", APP)["Stacks"][0]
        base = next(entry["OutputValue"] for entry in stack["Outputs"] if entry["OutputKey"] == "ApiUrl")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    evidence = {"mode": args.mode, "startedAt": utc(), "api": base}
    try:
        if args.mode == "smoke":
            evidence["tests"] = smoke(base, token)
        else:
            observe(base, token, evidence, args.out, args.window_size, args.mode == "rollback")
    finally:
        evidence["endedAt"] = utc()
        args.out.write_text(json.dumps(evidence, indent=2))
    print(f"Verified {args.mode}; evidence written to {args.out}")


if __name__ == "__main__":
    main()
