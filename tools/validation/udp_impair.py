#!/usr/bin/env python3
"""Loopback UDP impairment proxy for multiplayer validation (stdlib only, no install).

One proxy per client gives per-client impairment: the client connects to --listen, the proxy forwards to the
host at --target. Delay and jitter are ONE-WAY, applied in each direction, so observed RTT is about 2*delay.
Optional --stall-after S --stall-ms M drops nothing but holds all traffic for M ms starting S seconds in.

  python udp_impair.py --listen 7778 --target 7777 --delay-ms 50 --jitter-ms 10 --loss-pct 1 --seed 1

Then start that client with -csDoorPort 7778 (host stays on 7777). Prints a summary line on exit (Ctrl+C).
"""
import argparse, heapq, json, random, socket, sys, time

ap = argparse.ArgumentParser()
ap.add_argument("--listen", type=int, required=True)
ap.add_argument("--target", type=int, required=True)
ap.add_argument("--delay-ms", type=float, default=0)
ap.add_argument("--jitter-ms", type=float, default=0)
ap.add_argument("--loss-pct", type=float, default=0)
ap.add_argument("--stall-after", type=float, default=-1)
ap.add_argument("--stall-ms", type=float, default=0)
ap.add_argument("--seed", type=int, default=1)
ap.add_argument("--stats-file", default="", help="write a JSON summary here on exit")
ap.add_argument("--duration", type=float, default=0, help="exit after N seconds (0 = until Ctrl+C)")
a = ap.parse_args()

rng = random.Random(a.seed)
front = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); front.bind(("127.0.0.1", a.listen)); front.setblocking(False)
back = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); back.bind(("127.0.0.1", 0)); back.setblocking(False)
client = None
q, seq = [], 0
stats = {"up": 0, "down": 0, "dropped": 0}
added = []  # delay actually added per forwarded packet, ms (measured at send time)
t0 = time.monotonic()

def schedule(now, dest, data, key):
    global seq
    if rng.random() * 100 < a.loss_pct:
        stats["dropped"] += 1
        return
    d = max(0.0, (a.delay_ms + rng.uniform(-a.jitter_ms, a.jitter_ms)) / 1000.0)
    seq += 1
    heapq.heappush(q, (now + d, seq, dest, data, key, now))

def build_summary():
    srt = sorted(added)
    def pct(p): return round(srt[min(len(srt) - 1, int(len(srt) * p))], 1) if srt else None
    return {"config": vars(a), "packets_up": stats["up"], "packets_down": stats["down"], "dropped": stats["dropped"],
            "forwarded": len(srt), "loss_pct_observed": round(100.0 * stats["dropped"] / max(1, stats["up"] + stats["down"]), 2),
            "added_delay_ms": {"p50": pct(0.5), "p95": pct(0.95), "max": round(srt[-1], 1) if srt else None}, "still_queued": len(q)}

def write_summary():
    if a.stats_file:
        with open(a.stats_file, "w") as f:
            json.dump(build_summary(), f, indent=2)

last_write = 0.0
try:
    while True:
        now = time.monotonic()
        if now - last_write > 2.0:
            last_write = now
            write_summary()
        if a.duration and now - t0 > a.duration:
            break
        stalled = a.stall_after >= 0 and a.stall_after <= now - t0 < a.stall_after + a.stall_ms / 1000.0
        try:
            while True:
                data, addr = front.recvfrom(65535)
                client = addr
                stats["up"] += 1
                schedule(now, ("127.0.0.1", a.target), data, "up")
        except BlockingIOError:
            pass
        try:
            while True:
                data, _ = back.recvfrom(65535)
                stats["down"] += 1
                if client:
                    schedule(now, client, data, "down")
        except (BlockingIOError, ConnectionResetError):
            pass
        while q and q[0][0] <= now and not stalled:
            _, _, dest, data, key, born = heapq.heappop(q)
            added.append((now - born) * 1000.0)
            try:
                (back if key == "up" else front).sendto(data, dest)
            except OSError:
                pass
        time.sleep(0.0005)
except KeyboardInterrupt:
    pass
write_summary()
print("impair summary", json.dumps(build_summary()))
