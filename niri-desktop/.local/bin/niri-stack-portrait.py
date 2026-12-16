import fcntl
import json
import os
import socket
import sys
from contextlib import contextmanager, suppress
from pathlib import Path

MAIN_OUTPUT = "DP-2"
PORTRAIT_OUTPUT = "HDMI-A-1"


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


def workspace_columns(workspace_id):
    columns = {}
    for window in request("Windows")["Windows"]:
        position = window["layout"]["pos_in_scrolling_layout"]
        if window["workspace_id"] == workspace_id and position is not None:
            column, _ = position
            columns.setdefault(column, []).append(window)
    return columns


def main_output_width():
    output = request("Outputs")["Outputs"].get(MAIN_OUTPUT)
    if output and output["logical"]:
        return output["logical"]["width"]
    return 0


def normal_width(window, output_width):
    layout = window["layout"]
    # On DP-2, fullscreen and maximized-to-edges tiles cover the outer gaps.
    if layout["pos_in_scrolling_layout"] is not None and layout["tile_size"][0] < output_width:
        return layout["window_size"][0]
    return 0


def read_widths(path):
    try:
        widths = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(widths, dict):
            raise ValueError("expected a JSON object")
        return {app: width for app, width in widths.items()
                if type(width) in (int, float) and 0 < width < 1}
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as error:
        print(f"Niri window layout: cannot read saved widths: {error}", file=sys.stderr)
        return {}


class DesktopLayout:
    def __init__(self, path):
        self.path = path
        self.widths = read_widths(path)
        self.windows = {}
        self.workspace_outputs = {}
        self.pending_widths = {}

    def opened(self, window):
        workspace_id = window["workspace_id"]
        output = self.workspace_outputs.get(workspace_id)
        window_id = window["id"]
        remembered = self.widths.get(window["app_id"])
        if window["is_floating"] or not (output == PORTRAIT_OUTPUT or
                                         (output == MAIN_OUTPUT and remembered is not None)):
            return

        columns = workspace_columns(workspace_id)
        for column, tiles in columns.items():
            if len(tiles) != 1 or tiles[0]["id"] != window_id:
                continue
            if output == PORTRAIT_OUTPUT:
                if len(columns.get(column - 1, [])) == 1:
                    request({"Action": {"ConsumeOrExpelWindowLeft": {"id": window_id}}})
            else:
                output_width = main_output_width()
                width = normal_width(tiles[0], output_width)
                target = max(1, round(remembered * output_width))
                if width and width != target:
                    request({"Action": {"SetWindowWidth": {
                        "id": window_id, "change": {"SetFixed": target},
                    }}})
                    # A window closed before its resize arrives must not save the fallback over it.
                    self.pending_widths[window_id] = width
            return

    def update_layout(self, window_id, layout):
        self.windows[window_id]["layout"] = layout
        if window_id in self.pending_widths and layout["window_size"][0] != self.pending_widths[window_id]:
            self.pending_widths.pop(window_id)

    def closed(self, window_id):
        window = self.windows.pop(window_id, None)
        if self.pending_widths.pop(window_id, None) is not None or not window:
            return
        app_id = window["app_id"]
        if not app_id or self.workspace_outputs.get(window["workspace_id"]) != MAIN_OUTPUT:
            return

        output_width = main_output_width()
        width = normal_width(window, output_width)
        if not width:
            return
        proportion = width / output_width
        if self.widths.get(app_id) == proportion:
            return

        widths = self.widths | {app_id: proportion}
        temporary = self.path.with_suffix(".tmp")
        try:
            temporary.write_text(json.dumps(widths, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            temporary.replace(self.path)
        finally:
            temporary.unlink(missing_ok=True)
        self.widths = widths

    def handle(self, event):
        match event:
            case {"WorkspacesChanged": {"workspaces": workspaces}}:
                # A workspace may vanish just before the close event for its last window.
                occupied = {w["workspace_id"] for w in self.windows.values()}
                self.workspace_outputs = {
                    key: output for key, output in self.workspace_outputs.items() if key in occupied
                } | {w["id"]: w["output"] for w in workspaces}
            case {"WindowsChanged": {"windows": windows}}:
                self.windows = {w["id"]: w for w in windows}
                self.pending_widths = {
                    key: width for key, width in self.pending_widths.items() if key in self.windows
                }
            case {"WindowOpenedOrChanged": {"window": window}}:
                window_id = window["id"]
                is_new = window_id not in self.windows
                self.windows[window_id] = window
                self.update_layout(window_id, window["layout"])
                if is_new:
                    self.opened(window)
            case {"WindowLayoutsChanged": {"changes": changes}}:
                for window_id, layout in changes:
                    if window_id in self.windows:
                        self.update_layout(window_id, layout)
            case {"WindowClosed": {"id": window_id}}:
                self.closed(window_id)


def main():
    state_dir = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "niri"
    state_dir.mkdir(parents=True, exist_ok=True)
    path = state_dir / "main-window-widths.json"
    with path.with_suffix(".lock").open("a") as lock:
        with suppress(BlockingIOError):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            desktop = DesktopLayout(path)
            with suppress(KeyboardInterrupt), ipc("EventStream") as (_, events):
                for line in events:
                    try:
                        desktop.handle(json.loads(line))
                    except (OSError, RuntimeError) as error:
                        print(f"Niri window layout: {error}", file=sys.stderr)


if __name__ == "__main__":
    main()
