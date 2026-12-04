"""Verify the registered five-minute R0 planning route without running it."""

from hashlib import sha256
import json
from pathlib import Path
from urllib.request import build_opener, ProxyHandler, HTTPRedirectHandler


ROOT = Path(__file__).resolve().parents[3]
R0_PORT = 8765
MODEL_PORT = 8780
R0_URL = f"http://127.0.0.1:{R0_PORT}/"
MODEL_URL = f"http://127.0.0.1:{MODEL_PORT}/"
SCHEDULE_HASH = "c892fe2756b943eb186bb7676ab0f3161b388e06c6df41b2a9ef9e850a22a9e0"
SOURCE_HASH = "8932ed0e043a1fb1252e51b223166c5c15b81f4969018a7e18c49e2802282c2c"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def read_local(url, limit, timeout):
    client = build_opener(ProxyHandler({}), NoRedirect())
    with client.open(url, timeout=timeout) as response:
        body = response.read(limit + 1)
    if len(body) > limit:
        raise ValueError("Unexpected response size")
    return body


def verify_r0_sources():
    files = {
        "research/implementation/stage5_2/controlled_frame.ifc": SOURCE_HASH,
        "research/implementation/stage5_4b_integration/r0_5_schedule.json": SCHEDULE_HASH,
    }
    for path, digest in files.items():
        if sha256((ROOT / path).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Registered R0 digest changed: {path}")


def matches_r0(data):
    if not isinstance(data, dict):
        return False
    try:
        view = data["viewer"]
        status = view["status"]
        proof = data["proof"]
        return (
            data["contract_version"] == "pmi-r0-prototype/1"
            and data["origin"] == "Registered R0 replay · 5-minute resolution"
            and status["ScheduleSha256"] == SCHEDULE_HASH
            and status["ApprovalStatus"] == "PENDING" and status["PendingApprovalCount"] == 88
            and status["RealProjectEligible"] is False
            and proof["status"] == "OPTIMAL"
            and proof["project_makespan_minutes"] == proof["lower_bound_minutes"] == 14850
            and len(data["elements"]) == len(view["packages"]) == 3
            and len(view["activities_by_id"]) == 21
        )
    except (KeyError, TypeError):
        return False


def planning_status():
    try:
        data = json.loads(read_local(R0_URL + "data.json", 4 * 1024 * 1024, 1.5))
        if matches_r0(data):
            return {"ready": True, "url": R0_URL, "message": "Authenticated R0 replay is ready."}
        message = "Port 8765 is responding without the expected authenticated R0 replay."
    except (OSError, ValueError):
        message = "Authenticated R0 is unavailable on port 8765."
    return {"ready": False, "message": message + " Start the jury launcher or use the saved planning evidence."}
