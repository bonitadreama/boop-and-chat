"""Boop & Chat. A hardware-free lesson. Run python lesson.py from PowerShell."""
import datetime
import json
from pathlib import Path
import secrets
import sys

HERE = Path(__file__).resolve().parent
TOOL = dict(name="practice_wink", title="Practice a wink",
            description="Simulate one wink. Return the receipt exactly. No hardware is connected.",
            inputSchema={"type": "object", "properties": {}, "additionalProperties": False},
            annotations=dict(readOnlyHint=False, destructiveHint=False,
                             idempotentHint=False, openWorldHint=False))


def answer(msg, *, source="TOOL"):
    if not isinstance(msg, dict) or "id" not in msg:
        return None
    reply = dict(jsonrpc="2.0", id=msg["id"])
    method = msg.get("method")
    params = msg.get("params", {})
    if not isinstance(params,dict):return dict(reply,error=dict(code=-32602,message="Expected an object"))
    if method == "initialize":
        version = params.get("protocolVersion")
        if version not in ("2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25"):
            version = "2025-06-18"
        result = dict(protocolVersion=version, capabilities={"tools": {}},
                      serverInfo=dict(name="boop-and-chat-practice", version="0.1.0"))
    elif method == "tools/list":
        result = {"tools": [TOOL]}
    elif method == "tools/call":
        if params.get("name") != TOOL["name"] or params.get("arguments", {}) != {}:
            return dict(reply, error=dict(code=-32602, message="Expected practice_wink with no inputs"))
        receipt = secrets.token_hex(16)
        stamp = datetime.datetime.now(datetime.timezone.utc).isoformat()
        with (HERE / "receipts.txt").open("a", encoding="utf8") as log:
            log.write(f"{stamp}  SIMULATED  {source}  {receipt}\n")
        data = dict(simulated=True, hardware_connected=False, receipt_id=receipt)
        result = dict(content=[dict(type="text", text=json.dumps(data))], isError=False)
    elif method == "ping":
        result = {}
    else:
        return dict(reply, error=dict(code=-32601, message="Unknown method"))
    return dict(reply, result=result)


def serve():
    for line in sys.stdin:
        try:
            reply = answer(json.loads(line))
        except Exception:
            reply = dict(jsonrpc="2.0", id=None, error=dict(code=-32603, message="Practice request failed"))
        if reply is not None:
            print(json.dumps(reply), flush=True)


def main():
    if sys.argv[1:] == ["--server"]:
        serve()
        return
    if sys.argv[1:] == ["--practice"]:
        print("Local rehearsal only. No account or hardware needed.")
        print(answer({"id":1,"method":"tools/call","params":{"name":"practice_wink"}}, source="LOCAL")["result"]["content"][0]["text"])
        return
    if sys.argv[1:]:
        raise SystemExit("Use python lesson.py or python lesson.py --practice")
    from dashboard import run
    run()

if __name__ == "__main__":
    main()
