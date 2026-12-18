import fcntl
import json
import os
import socket
import sys
from contextlib import contextmanager, suppress
from pathlib import Path

MAIN_OUTPUT = "DP-2"
PORTRAIT_OUTPUT = "HDMI-A-1"
# DP-2 uses the shared Niri layout's 2 px gaps and has no horizontal struts.
MAIN_GAP = 2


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


def main_output_geometry():
    return request("Outputs")["Outputs"].get(MAIN_OUTPUT, {}).get("logical")


def fit_right_edge(columns, output_width, restored=None):
    if len(columns) < 2:
        return
    rightmost = max(columns)
    focused = next((window for window in columns[rightmost] if window["is_focused"]), None)
    if focused is None:
        return

    widths = {column: max(window["layout"]["tile_size"][0] for window in tiles)
              for column, tiles in columns.items()}
    if widths[rightmost] >= output_width:
        return

    # Focus far enough to the left that focusing right again brings the rightmost
    # column to the screen edge. If it all fits, the first column can bring it all back.
    right_padding = min(MAIN_GAP, (output_width - widths[rightmost]) / 2)
    span = widths[rightmost] + right_padding
    for column in sorted(widths, reverse=True)[1:]:
        span += MAIN_GAP + widths[column]
        left_padding = min(MAIN_GAP, max(0, (output_width - widths[column]) / 2))
        covered = span + left_padding
        if covered >= output_width:
            break
    else:
        if restored is None:
            return
        window_id, initial_tile_width = restored
        resized_column = next((index for index, tiles in columns.items()
                               if any(window["id"] == window_id for window in tiles)), None)
        if resized_column is None:
            return
        initial_covered = covered + initial_tile_width - widths[resized_column]
        if initial_covered <= output_width:
            return

    request({"Action": {"FocusColumn": {"index": column}}})
    request({"Action": {"FocusWindow": {"id": focused["id"]}}})


def normal_width(window, output_width):
    layout = window["layout"]
    # On DP-2, fullscreen and maximized-to-edges tiles cover the outer gaps.
    if layout["pos_in_scrolling_layout"] is not None and layout["tile_size"][0] < output_width:
        return layout["window_size"][0]
    return 0


def maximized_to_edges(window, output):
    layout = window["layout"]
    width, height = layout["tile_size"]
    # Niri 26.04 reports geometry only. On DP-2, maximizing to edges fills
    # the width and leaves room for the bar. Fullscreen covers the bar too.
    return (layout["pos_in_scrolling_layout"] is not None
            and width == output["width"] and 0 < height < output["height"])


def read_widths(path):
    try:
        widths = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(widths, dict):
            raise ValueError("expected a JSON object")
        layouts = {}
        for app, entry in widths.items():
            if isinstance(entry, dict):
                proportion = entry.get("proportion")
                maximized = entry.get("maximized") is True
            else:
                # Older files stored a proportion directly for each app.
                proportion = entry
                maximized = False
            if type(proportion) not in (int, float) or not 0 < proportion < 1:
                proportion = None
            if proportion is not None or maximized:
                layouts[app] = {"proportion": proportion, "maximized": maximized}
        return layouts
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
        self.pending_restores = {}

    def opened(self, window):
        workspace_id = window["workspace_id"]
        output = self.workspace_outputs.get(workspace_id)
        window_id = window["id"]
        remembered = self.widths.get(window["app_id"])
        if window["is_floating"] or output not in (MAIN_OUTPUT, PORTRAIT_OUTPUT):
            return

        columns = workspace_columns(workspace_id)
        for column, tiles in columns.items():
            if len(tiles) != 1 or tiles[0]["id"] != window_id:
                continue
            if output == PORTRAIT_OUTPUT:
                if len(columns.get(column - 1, [])) == 1:
                    request({"Action": {"ConsumeOrExpelWindowLeft": {"id": window_id}}})
            else:
                geometry = main_output_geometry()
                if geometry is None:
                    return
                if remembered is not None:
                    self.restore(tiles[0], remembered, geometry)
                if tiles[0]["is_focused"] and window_id not in self.pending_restores:
                    fit_right_edge(columns, geometry["width"])
            return

    def restore(self, window, remembered, output):
        output_width = output["width"]
        width = normal_width(window, output_width)
        maximize = remembered["maximized"]
        if not width and not (maximize and maximized_to_edges(window, output)):
            return

        window_id = window["id"]
        proportion = remembered["proportion"]
        change = None
        if proportion is not None:
            target = max(1, round(proportion * output_width))
            if width != target:
                change = {"SetFixed": target}
        elif maximize:
            # Use Niri's full-width column with gaps if no tiled width was saved.
            change = {"SetProportion": 100.0}

        if change is not None:
            # Setting the width clears edge maximization and sets the width for unmaximizing.
            request({"Action": {"SetWindowWidth": {"id": window_id, "change": change}}})
        if maximize:
            request({"Action": {"MaximizeWindowToEdges": {"id": window_id}}})
            if width:
                self.pending_restores[window_id] = {"edges_width": output_width}
        elif change is not None:
            self.pending_restores[window_id] = {
                "initial_width": width,
                "initial_tile_width": window["layout"]["tile_size"][0],
            }

    def update_layout(self, window_id, layout):
        window = self.windows[window_id]
        window["layout"] = layout
        pending = self.pending_restores.get(window_id)
        if pending is None:
            return
        if "edges_width" in pending:
            restored = layout["tile_size"][0] == pending["edges_width"]
        else:
            restored = layout["window_size"][0] != pending["initial_width"]
        if restored:
            self.pending_restores.pop(window_id)
            initial_tile_width = pending.get("initial_tile_width")
            workspace_id = window["workspace_id"]
            if initial_tile_width is not None and self.workspace_outputs.get(workspace_id) == MAIN_OUTPUT:
                output = main_output_geometry()
                if output:
                    fit_right_edge(workspace_columns(workspace_id), output["width"],
                                   restored=(window_id, initial_tile_width))

    def closed(self, window_id):
        window = self.windows.pop(window_id, None)
        # A window closed before the restore arrives must not overwrite its saved layout.
        if self.pending_restores.pop(window_id, None) is not None or not window:
            return
        app_id = window["app_id"]
        if not app_id or self.workspace_outputs.get(window["workspace_id"]) != MAIN_OUTPUT:
            return

        output = main_output_geometry()
        if not output:
            return
        width = normal_width(window, output["width"])
        previous = self.widths.get(app_id, {})
        if width:
            remembered = {"proportion": width / output["width"], "maximized": False}
        elif maximized_to_edges(window, output):
            remembered = {"proportion": previous.get("proportion"), "maximized": True}
        else:
            return
        if previous == remembered:
            return

        widths = self.widths | {app_id: remembered}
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
                self.pending_restores = {
                    key: pending for key, pending in self.pending_restores.items() if key in self.windows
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
