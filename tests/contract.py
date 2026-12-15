import os, json, sys
sys.path.insert(0, ".")
from tingfeng import ApiError
if not os.getenv("TF_TEST_HEADERS") or not os.environ["TF_BASE_URL"].startswith("http://127.0.0.1:"):
    raise RuntimeError("仅允许本机测试")
import os
from tingfeng import Client

client = Client(os.environ["TF_BASE_URL"], os.environ["TF_API_KEY_ID"], os.environ["TF_API_SECRET"])
print(client.app()["app"]["id"])

address, height = "0x1111111111111111111111111111111111111111", "12345"
client.events()
page = client.addresses(25)
if page["next_after_id"]:
    page = client.addresses(25, page["next_after_id"])

basis = {"height": height}
item = client.create_address({"address": address, "effective_basis": basis, "custom_reference": "客户-42"})["monitor"]
key = item["id"]
detail = client.address(key)["monitor"]
paused = client.update_address(key, {"rule_version": detail["rule_version"], "own_state": "paused", "effective_basis": basis})["monitor"]
client.delete_address(key, {"rule_version": paused["rule_version"], "effective_basis": basis})
try:
    client.address("missing")
    raise AssertionError()
except ApiError as error:
    assert error.status == 404
headers = json.loads(os.environ["TF_TEST_HEADERS"])
body = os.environ["TF_TEST_BODY"].encode()
from tingfeng import verify_webhook
batch = verify_webhook(os.environ["TF_WEBHOOK_KEY_ID"], os.environ["TF_WEBHOOK_SECRET"], headers, body)
assert batch["request_id"] == "batch1"
try:
    verify_webhook("hook_demo", os.environ["TF_WEBHOOK_SECRET"], headers, body+b" ")
    raise AssertionError()
except ValueError:
    pass
