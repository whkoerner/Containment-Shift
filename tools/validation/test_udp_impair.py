"""Self-test for udp_impair.py against a UDP echo server (no Unity). Run: python tools/validation/test_udp_impair.py"""
import json, os, socket, subprocess, sys, tempfile, threading, time, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PROXY = os.path.join(HERE, "udp_impair.py")


def free_port():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


class Echo:
    def __init__(self):
        self.port = free_port(); self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind(("127.0.0.1", self.port)); self.sock.settimeout(0.2); self.stop = False
        threading.Thread(target=self.run, daemon=True).start()

    def run(self):
        while not self.stop:
            try:
                d, a = self.sock.recvfrom(100); self.sock.sendto(d, a)
            except socket.timeout:
                pass


def probe(extra, n=60, spacing=0.0):
    echo = Echo(); listen = free_port(); stats = tempfile.mktemp(suffix=".json")
    proc = subprocess.Popen([sys.executable, PROXY, "--listen", str(listen), "--target", str(echo.port), "--stats-file", stats] + extra,
                            stdout=subprocess.DEVNULL)
    time.sleep(0.6)
    c = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); c.settimeout(0.25); rtts = []
    for i in range(n):
        t = time.perf_counter(); c.sendto(b"p%d" % i, ("127.0.0.1", listen))
        try:
            c.recvfrom(100); rtts.append((time.perf_counter() - t) * 1000)
        except socket.timeout:
            pass
        time.sleep(spacing)
    time.sleep(2.2)  # the proxy rewrites its stats every 2 s
    proc.terminate(); proc.wait(); echo.stop = True
    with open(stats) as f:
        return rtts, json.load(f)


class ImpairTests(unittest.TestCase):
    def test_zero_impairment_is_transparent(self):
        rtts, st = probe([])
        self.assertEqual(len(rtts), 60)
        self.assertLess(sorted(rtts)[30], 20)
        self.assertEqual(st["dropped"], 0)

    def test_delay_doubles_into_rtt_and_matches_stats(self):
        rtts, st = probe(["--delay-ms", "40"], n=25)
        med = sorted(rtts)[len(rtts) // 2]
        self.assertTrue(70 <= med <= 110, med)
        self.assertTrue(35 <= st["added_delay_ms"]["p50"] <= 50, st["added_delay_ms"])

    def test_loss_rate_is_close_to_configured(self):
        rtts, st = probe(["--loss-pct", "30", "--seed", "5"], n=200)
        self.assertTrue(15 <= st["loss_pct_observed"] <= 45, st["loss_pct_observed"])
        self.assertLess(len(rtts), 200)


if __name__ == "__main__":
    unittest.main(verbosity=2)
