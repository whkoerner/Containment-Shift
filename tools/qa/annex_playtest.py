"""Drive two real Linux Unity players on one virtual X11 desktop."""
import csv
import io
import json
import math
import subprocess
import sys
import time
from pathlib import Path

EVIDENCE = Path("annex-evidence").absolute()
RESULTS = {}


def command(*args):
    return subprocess.check_output(args, text=True, stderr=subprocess.PIPE, timeout=12)


def xdo(*args):
    return command("xdotool", *map(str, args))


def wait(description, read, timeout=20):
    until = time.monotonic() + timeout
    while time.monotonic() < until:
        value = read()
        if value:
            return value
        time.sleep(0.15)
    raise RuntimeError("Timed out waiting for " + description)


class Player:
    def __init__(self, role, executable):
        self.role = role
        self.telemetry = EVIDENCE / (role + ".jsonl")
        self.process = subprocess.Popen([
            str(executable), "-force-glcore", "-screen-fullscreen", "0",
            "-screen-width", "960", "-screen-height", "600",
            "-logFile", str(EVIDENCE / (role + ".log")), "-annexTelemetry",
            str(self.telemetry)
        ], cwd=executable.parent)
        self.window = None

    def state(self):
        if self.process.poll() is not None:
            raise RuntimeError(f"{self.role} exited {self.process.returncode}")
        if not self.telemetry.is_file():
            return {}
        for row in reversed(self.telemetry.read_text().splitlines()[-3:]):
            try:
                return json.loads(row)
            except json.JSONDecodeError:
                continue
        return {}

    def focus(self):
        def find_window():
            try:
                return xdo("search", "--onlyvisible", "--pid", self.process.pid).split()[-1]
            except (subprocess.CalledProcessError, IndexError):
                return None
        self.window = self.window or wait(self.role + " window", find_window, 40)
        xdo("windowactivate", "--sync", self.window)
        wait(self.role + " active X11 window", lambda: xdo("getactivewindow").strip() == self.window)
        wait(self.role + " telemetry", self.state)

    def screenshot(self, label):
        file = EVIDENCE / (label + ".png")
        command("import", "-window", self.window, str(file))
        return file

    def click(self, label):
        name = self.role + "-" + label.replace(" ", "-")
        def find_label():
            file = self.screenshot(name)
            menu = EVIDENCE / (name + "-menu.png")
            command("convert", str(file), "-crop", "292x160+0+0", "+repage",
                    "-resize", "200%", "-colorspace", "Gray", "-auto-level", str(menu))
            words = command("tesseract", str(menu), "stdout", "--psm", "11", "tsv")
            for row in csv.DictReader(io.StringIO(words), delimiter="\t"):
                if row["text"].strip().lower() == label.lower():
                    return ((int(row["left"]) + int(row["width"]) // 2) // 2,
                            (int(row["top"]) + int(row["height"]) // 2) // 2)
            return None
        x, y = wait(self.role + " menu button " + label, find_label)
        xdo("mousemove", "--window", self.window, x, y)
        xdo("mousedown", "1")
        time.sleep(0.12)
        xdo("mouseup", "1")

    def press(self, key, duration=0.15):
        xdo("keydown", key)
        try:
            time.sleep(duration)
        finally:
            xdo("keyup", key)


def position(state, owner):
    for player in state.get("players", []):
        if player["id"] == owner:
            point = player["position"]
            return point["x"], point["y"], point["z"]
    return None


def measured(label, value):
    RESULTS[label] = value
    (EVIDENCE / "results.json").write_text(json.dumps(RESULTS, indent=2) + "\n")
    print(label, json.dumps(value), flush=True)


def joined(player, count, host):
    return wait(player.role + " player count " + str(count), lambda: (
        state if (state := player.state()).get("host") == host
        and state.get("owner") and len(state.get("players", [])) == count else None
    ))


def move(player, key):
    state = player.state()
    owner = state["owner"]
    before = position(state, owner)
    player.press(key, 0.65)
    after = wait(player.role + " movement", lambda: (
        current if (current := position(player.state(), owner)) is not None
        and math.hypot(current[0] - before[0], current[2] - before[2]) > 0.3 else None
    ), 4)
    time.sleep(0.25)
    settled = position(player.state(), owner) or after
    return math.hypot(settled[0] - before[0], settled[2] - before[2]), settled


def run(executable):
    processes = []
    try:
        host = Player("host", executable)
        processes.append(host)
        host.focus()
        host.click("Start")
        host_state = joined(host, 1, True)
        measured("solo_host_spawn", host_state["owner"])
        distance, _ = move(host, "w")
        measured("host_W_horizontal_metres", round(distance, 3))

        client = Player("client", executable)
        processes.append(client)
        client.focus()
        client.click("Join")
        client_state = joined(client, 2, False)
        joined(host, 2, True)
        client_id = client_state["owner"]
        assert client_id != host_state["owner"], "Host and client own the same player"
        measured("loopback_join", {"client_id": client_id, "players_on_each_peer": 2})
        client.screenshot("client-joined")

        host_baseline = wait("client baseline on host", lambda: position(host.state(), client_id))
        distance, destination = move(client, "w")
        measured("client_W_horizontal_metres", round(distance, 3))
        observed = wait("host receives client's new position", lambda: (
            p if (p := position(host.state(), client_id)) is not None
            and math.dist(p, host_baseline) > 0.3 and math.dist(p, destination) < 0.25 else None
        ))
        measured("client_position_replication", {
            "host_position": observed, "client_position": destination,
            "host_focused": host.state()["focused"]
        })

        client.press("Escape")
        wait("client Escape releases controls", lambda: not client.state().get("captured", True))
        before = position(client.state(), client_id)
        client.press("w", 0.5)
        after = position(client.state(), client_id)
        if math.hypot(after[0] - before[0], after[2] - before[2]) > 0.08:
            raise RuntimeError("W moved the client with the menu open")
        measured("escape_blocks_movement", True)

        client.click("Disconnect")
        wait("client returns to lobby", lambda: client.state().get("listening") is False)
        joined(host, 1, True)
        client.click("Join")
        rejoined = joined(client, 2, False)
        joined(host, 2, True)
        measured("client_disconnect_and_rejoin", {"new_client_id": rejoined["owner"]})
    finally:
        for player in processes:
            if player.process.poll() is None and player.window is not None:
                try:
                    measured(player.role + "_final_sample", player.state())
                    player.screenshot(player.role + "-final")
                except (subprocess.SubprocessError, OSError):
                    pass
        for player in processes:
            if player.process.poll() is None:
                player.process.terminate()
        for player in processes:
            try:
                player.process.wait(timeout=4)
            except subprocess.TimeoutExpired:
                player.process.kill()
                player.process.wait()


if __name__ == "__main__":
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    try:
        run(Path(sys.argv[1]).resolve(strict=True))
    except Exception as error:
        measured("failure", str(error))
        raise
