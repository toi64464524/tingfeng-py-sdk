import os, json, sys
sys.path.insert(0, ".")
from tingfeng import ApiError
if not os.getenv("TF_TEST_HEADERS") or not os.environ["TF_BASE_URL"].startswith("http://127.0.0.1:"):
    raise RuntimeError("仅允许本机测试")
import os
from tingfeng import Client

client = Client(os.environ["TF_BASE_URL"], os.environ["TF_API_KEY_ID"], os.environ["TF_API_SECRET"])
print(client.app()["app"]["id"])

address = "0x1111111111111111111111111111111111111111"
client.events()
page = client.addresses(25)
if page["next_after_id"]:
    page = client.addresses(25, page["next_after_id"])

result = client.batch_create_addresses([
    {"address": "0x1111111111111111111111111111111111111111"},
    {"address": "0x2222222222222222222222222222222222222222", "min_income_usd": "5", "min_expense_usd": "2.50"}
])
assert result["results"][1]["status"] == 201
result = client.batch_update_addresses([
    {"id": "monitor_A", "own_state": "paused"},
    {"id": "monitor_B", "own_state": "active", "min_income_usd": "1", "min_expense_usd": "2.50"}
])
assert result["results"][1]["status"] == 200
result = client.batch_delete_addresses([
    {"id": "monitor_A"},
    {"id": "monitor_B"}
])
assert result["results"][1]["status"] == 404
result = client.batch_query_addresses([
    {"id": "monitor_A"},
    {"id": "monitor_B"}
])
assert result["results"][1]["status"] == 200
batch = client.batch_addresses("query", [{"id":"monitor_A"}, {"id":"monitor_B"}])
assert batch["results"][1]["status"] == 404
client.create_address(address)
client.update_address("monitor_X", {"expires_at":1893456000,"min_income_usd":"1", "min_expense_usd":"2.50","transaction_types":["normal"]})
client.delete_address("monitor_X")
item = client.create_address({"address": address, "custom_reference": "客户-42",
    "event_codes": ["ethereum.usdt.income"],
    Client.MIN_INCOME_USD: "0.10", Client.MIN_EXPENSE_USD: "2.50", "transaction_types": [Client.TRANSACTION_NORMAL]})["monitor"]
key = item["id"]
detail = client.address(key)["monitor"]
paused = client.update_address(key, {"rule_version": detail["rule_version"], "rule_mode":"inherit","expires_at":"2030-01-01T00:00:00.000Z",Client.MIN_INCOME_USD:"0.25", Client.MIN_EXPENSE_USD:"2.50", "own_state": "paused"})["monitor"]
client.delete_address(key, {"rule_version": paused["rule_version"]})
try:
    client.address("missing")
    raise AssertionError()
except ApiError as error:
    assert error.status == 404
headers = json.loads(os.environ["TF_TEST_HEADERS"])
body = os.environ["TF_TEST_BODY"].encode()
from tingfeng import verify_webhook
batch = verify_webhook(os.environ["TF_WEBHOOK_KEY_ID"], os.environ["TF_WEBHOOK_SECRET"], headers, body)
assert [n["event"][Client.AMOUNT_USD] for n in batch["notifications"][:2]] == ["0.123456789123456789", None]
assert [n["transaction_type"] for n in batch["notifications"][:2]] == [Client.TRANSACTION_NORMAL, Client.TRANSACTION_INTERNAL]
sender, subject, principal, reward = batch["notifications"][2:6]
for i, item in enumerate(batch["notifications"][6:]):
    assert item["match_role"] == (Client.MATCH_ROLE_OWNER if i < 2 else Client.MATCH_ROLE_SPENDER)
    assert item["event"]["event_data"][Client.APPROVAL_ACTION] == (Client.APPROVAL_REVOKE if i % 2 else Client.APPROVAL_APPROVE)
assert principal["event_code"] == reward["event_code"] == Client.TRON_STAKING_WITHDRAW
assert principal["event"]["event_data"][Client.WITHDRAW_TYPE] == Client.WITHDRAW_PRINCIPAL
assert reward["event"]["event_data"][Client.WITHDRAW_TYPE] == Client.WITHDRAW_REWARD
assert reward["event"]["amount_units"] == "26954855371"
assert sender["event_code"] == subject["event_code"] == Client.TRON_ACCOUNT_ACTIVATE
assert sender["match_role"] == Client.MATCH_ROLE_SENDER and subject["match_role"] == Client.MATCH_ROLE_SUBJECT
assert sender["event"]["event_data"][Client.ACTIVATION_FEE_SUN] == "1000000"
assert Client.ACTIVATION_FEE_SUN not in subject["event"]["event_data"]
assert batch["request_id"] == "batch1"
try:
    verify_webhook("hook_demo", os.environ["TF_WEBHOOK_SECRET"], headers, body+b" ")
    raise AssertionError()
except ValueError:
    pass
