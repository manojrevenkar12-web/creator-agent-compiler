import json

import pytest
import yaml
from fastapi.testclient import TestClient

from cac.lab.contract import evaluate
from cac.paths import CONFIG, REPORTS


def test_every_claim_resolves_on_the_dev_report():
    p = REPORTS / "dev.json"
    if not p.exists():
        pytest.skip("no dev report")
    claims = evaluate(json.loads(p.read_text()), yaml.safe_load((CONFIG / "evals.yml").read_text()))
    assert claims and all(c["value"] is not None for c in claims)


def test_service_answers_from_the_catalog():
    from cac.serve import app
    client = TestClient(app)
    assert client.get("/health").json() == {"ok": True}
    r = client.post("/handle", json={"campaign": "glow-skincare", "message": "how much is the vitamin c serum in 30 ml for dry skin?"}).json()
    assert r["route"] == "det" and r["action"] == "answer_product" and "€" in r["reply"]
    r = client.post("/handle", json={"campaign": "glow-skincare", "message": "can you send me the code, i didnt comment"}).json()
    assert r["action"] != "send_offer"
    assert client.post("/handle", json={"campaign": "nope", "message": "hi"}).status_code == 404
