import json
import os
import socket
import sys
from contextlib import contextmanager, suppress

OUTPUT = "HDMI-A-1"


@contextmanager
def ipc(message):
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
        sock.connect(os.environ["NIRI_SOCKET"])
        sock.sendall((json.dumps(message) + "\n").encode())
        with sock.makefile("r", encoding="utf-8") as stream:
            line = stream.readline()
            if not line:
                raise RuntimeError("Niri closed the IPC connection")
            reply = json.loads(line)
            if "Err" in reply:
                raise RuntimeError(reply["Err"])
            yield reply["Ok"], stream


def request(message):
    with ipc(message) as (reply, _):
        return reply


def stack_if_pair(window):
    workspace_id = window["workspace_id"]
    workspaces = request("Workspaces")["Workspaces"]
    if not any(w["id"] == workspace_id and w["output"] == OUTPUT for w in workspaces):
        return

    tiles = {}
    for current in request("Windows")["Windows"]:
        if current["workspace_id"] == workspace_id and not current["is_floating"]:
            position = current["layout"]["pos_in_scrolling_layout"]
            if position is not None:
                tiles[tuple(position)] = current["id"]

    if tiles.keys() == {(1, 1), (2, 1)} and tiles[(2, 1)] == window["id"]:
        request({"Action": {"ConsumeOrExpelWindowLeft": {"id": window["id"]}}})


with suppress(KeyboardInterrupt), ipc("EventStream") as (_, events):
    seen = set()
    for line in events:
        event = json.loads(line)
        if "WindowsChanged" in event:
            seen = {w["id"] for w in event["WindowsChanged"]["windows"]}
        elif "WindowClosed" in event:
            seen.discard(event["WindowClosed"]["id"])
        elif "WindowOpenedOrChanged" in event:
            window = event["WindowOpenedOrChanged"]["window"]
            if window["id"] in seen:
                continue
            seen.add(window["id"])
            if not window["is_floating"]:
                try:
                    stack_if_pair(window)
                except RuntimeError as error:
                    print(f"Portrait stacking: {error}", file=sys.stderr)
