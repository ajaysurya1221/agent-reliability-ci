"""Answer Claude Code's requests on this machine with fixed texts, in place of a model."""

import json
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from itertools import count
from typing import Any

NUMBERS = count(1)
SKILL = "yes-or-no:yes-or-no"


def reply(body: dict[str, Any]) -> dict[str, Any]:
    """The next block of the answer. A yes-or-no question leads to the skill, if it is there."""
    said = json.dumps(body["messages"])
    if "You are grading the output" in said:
        return {"type": "text", "text": "PASS"}
    if "Good morning" in said:
        return {"type": "text", "text": "Good morning to you, too."}
    if SKILL not in json.dumps(body):
        return {"type": "text", "text": "Seven is a prime number."}
    if "tool_result" not in said:
        return {"type": "tool_use", "name": "Skill", "input": {"skill": SKILL}}
    return {"type": "text", "text": "Yes, 7 is a prime number."}


def events(body: dict[str, Any]) -> Iterator[dict[str, Any]]:
    number, block = next(NUMBERS), reply(body)
    usage = {"input_tokens": 100, "output_tokens": 20}
    message = {"id": f"msg_{number:08}", "type": "message", "role": "assistant", "content": []}
    message |= {"model": body["model"], "stop_reason": None, "stop_sequence": None, "usage": usage}
    yield {"type": "message_start", "message": message}
    if block["type"] == "text":
        opening, stop = {"type": "text", "text": ""}, "end_turn"
        piece = {"type": "text_delta", "text": block["text"]}
    else:
        opening, stop = {**block, "id": f"toolu_{number:08}", "input": {}}, "tool_use"
        piece = {"type": "input_json_delta", "partial_json": json.dumps(block["input"])}
    yield {"type": "content_block_start", "index": 0, "content_block": opening}
    yield {"type": "content_block_delta", "index": 0, "delta": piece}
    yield {"type": "content_block_stop", "index": 0}
    end = {"stop_reason": stop, "stop_sequence": None}
    yield {"type": "message_delta", "delta": end, "usage": {"output_tokens": 20}}
    yield {"type": "message_stop"}


class StandIn(BaseHTTPRequestHandler):
    def do_POST(self) -> None:
        body = json.loads(self.rfile.read(int(self.headers["content-length"])))
        self.send_response(200)
        self.send_header("content-type", "text/event-stream")
        self.end_headers()
        for event in events(body):
            self.wfile.write(f"event: {event['type']}\ndata: {json.dumps(event)}\n\n".encode())


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", 18766), StandIn).serve_forever()
