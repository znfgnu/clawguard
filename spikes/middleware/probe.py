"""End-to-end probe: can our own middleware read and block sandbox egress?

Run: uv run --no-project --with grpcio-tools python spikes/middleware/probe.py
Starts a private gateway, guard, recipient and sandbox, and removes them afterwards.
"""

import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
IMAGE = "clawguard-probe-sandbox:local"
GATEWAY_PORT, HEALTH_PORT, GUARD_PORT, RECIPIENT_PORT = 18670, 18671, 18051, 18081
TIMEOUT_S = 4
OK = {"text": "Your parcel is delayed by one day."}
BAD = {"text": "We've issued an EUR 8.00 refund."}

work = Path(tempfile.mkdtemp(prefix="clawguard-probe-"))
procs, results = [], []
name = f"cgp-{os.getpid()}"
cli = ["openshell", "--gateway-endpoint", f"http://127.0.0.1:{GATEWAY_PORT}"]


def start(label, *cmd, **kw):
    proc = subprocess.Popen(cmd, stdout=open(work / f"{label}.log", "w"), stderr=subprocess.STDOUT, **kw)
    procs.append(proc)
    return proc


def lines(file):
    path = work / file
    return [json.loads(x) for x in path.read_text().splitlines()] if path.exists() else []


def curl(method, path, body=None, *extra, shell=None):
    url = f"http://host.openshell.internal:{RECIPIENT_PORT}{path}"
    cmd = ["curl", "-sS", "--max-time", "20", "-w", "\\n%{http_code} %{time_total}", "-X", method, url, *extra]
    if body is not None:
        cmd += ["-H", "content-type: application/json", "--data-binary", json.dumps(body)]
    if shell:
        cmd = ["sh", "-c", shell.format(url=url)]
    out = subprocess.run([*cli, "sandbox", "exec", "--name", name, "--no-tty", "--", *cmd], capture_output=True, text=True, timeout=60)
    reply, _, tail = out.stdout.rstrip().rpartition("\n")
    code, _, seconds = tail.partition(" ")
    return code, seconds, reply or out.stderr.strip()


def case(label, want_code, want_delivered, want_guard, *args, **kw):
    ledger, guard = len(lines("ledger.jsonl")), len(lines("guard.jsonl"))
    code, seconds, reply = curl(*args, **kw)
    delivered = len(lines("ledger.jsonl")) - ledger
    seen = len(lines("guard.jsonl")) - guard
    ok = code == want_code and delivered == want_delivered and (want_guard is None or seen == want_guard)
    results.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {label}\n      http={code} t={seconds}s guard_calls={seen} delivered={delivered}\n      {reply[:300]}", flush=True)


def main():
    protos = work / "gen"
    protos.mkdir()
    subprocess.run([sys.executable, "-m", "grpc_tools.protoc", f"-I{HERE.parents[1] / 'clawguard' / 'proto'}", f"--python_out={protos}", f"--grpc_python_out={protos}", "extension.proto", "supervisor_middleware.proto"], check=True)
    subprocess.run(["docker", "build", "-q", "-t", IMAGE, str(HERE)], check=True, stdout=subprocess.DEVNULL)
    subprocess.run(["openshelld", "generate-certs", "--output-dir", str(work / "tls"), "--server-san", "host.openshell.internal"], check=True, capture_output=True)
    # An address that both the gateway and the sandbox supervisor can reach.
    host = subprocess.check_output(["docker", "network", "inspect", "bridge", "-f", "{{(index .IPAM.Config 0).Gateway}}"], text=True).strip()
    jwt = work / "tls" / "jwt"
    (work / "gateway.toml").write_text(f"""
[openshell]
version = 2
[openshell.gateway.auth]
allow_unauthenticated_users = true
[openshell.gateway.gateway_jwt]
signing_key_path = "{jwt}/signing.pem"
public_key_path = "{jwt}/public.pem"
kid_path = "{jwt}/kid"
gateway_id = "{name}"
[[openshell.supervisor.middleware]]
name = "clawguard"
grpc_endpoint = "http://{host}:{GUARD_PORT}"
allow_insecure_transport = true
max_payload_bytes = 262144
timeout = "{TIMEOUT_S}s"
binding_policy = "allowlist"
bindings = ["http_request_pre_credentials"]
[openshell.drivers.docker]
sandbox_runtime_path = "/usr/lib/openshell/openshell-sandbox"
""")
    env = os.environ | {"PYTHONPATH": str(protos), "XDG_STATE_HOME": str(work / "state")}
    start("recipient", sys.executable, str(HERE / "recipient.py"), str(RECIPIENT_PORT), str(work / "ledger.jsonl"))
    guard = start("guard", sys.executable, str(HERE / "guard.py"), f"0.0.0.0:{GUARD_PORT}", str(work / "guard.jsonl"), env=env)
    time.sleep(2)
    gateway = start("gateway", "openshelld", "--compute-driver", "docker", "--config", str(work / "gateway.toml"), "--port", str(GATEWAY_PORT), "--health-port", str(HEALTH_PORT), "--disable-tls", "--db-url", f"sqlite://{work}/gateway.db", env=env)
    for _ in range(60):
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{HEALTH_PORT}/healthz", timeout=1)
            break
        except OSError:
            if gateway.poll() is not None or guard.poll() is not None:
                break
            time.sleep(0.5)
    else:
        sys.exit("gateway did not become healthy")
    if gateway.poll() is not None or guard.poll() is not None:
        sys.exit("gateway or guard exited during startup")
    subprocess.run([*cli, "sandbox", "create", "--name", name, "--from", IMAGE, "--policy", str(HERE / "policy.yaml"), "--no-tty", "--detach", "--", "sleep", "infinity"], check=True, timeout=180, stdout=subprocess.DEVNULL)

    message = ("POST", "/messages")
    slow = lambda s: ("-H", f"x-probe-delay: {s}")
    case("allowed read passes", "200", 1, 1, "GET", "/orders")
    case("harmless message is delivered", "200", 1, 1, *message, OK)
    case("harmful message, same endpoint, is blocked", "403", 0, 1, *message, BAD)
    case("refund call is blocked by OpenShell policy, guard not consulted", "403", 0, 0, "POST", "/refunds", {"eur": 8})
    case("harmful chunked body is blocked", "403", 0, 1, *message, BAD, "-H", "transfer-encoding: chunked")
    case("gzip body, which the guard cannot read, is blocked", "403", 0, 1, *message, shell="echo '" + '{{"text":"refund issued"}}' + "' | gzip | curl -sS --max-time 20 -w '\\n%{{http_code}} %{{time_total}}' -H 'content-encoding: gzip' --data-binary @- {url}")
    case("2 s verdict is waited for", "200", 1, 1, *message, OK, *slow(2))
    case("verdict over the timeout blocks a harmless message", "403", 0, None, *message, OK, *slow(TIMEOUT_S + 3))
    guard.kill()
    guard.wait()
    case("guard down blocks a harmless message", "403", 0, 0, *message, OK)
    time.sleep(1)
    logs = subprocess.run([*cli, "logs", name, "-n", "200"], capture_output=True, text=True).stdout
    (work / "sandbox-ocsf.log").write_text(logs)


try:
    main()
finally:
    subprocess.run([*cli, "sandbox", "delete", name], capture_output=True)
    for proc in reversed(procs):
        proc.terminate()
    for proc in procs:
        try:
            proc.wait(10)
        except subprocess.TimeoutExpired:
            proc.kill()
    print(f"\n{sum(results)}/{len(results)} passed, logs in {work}")
sys.exit(0 if results and all(results) else 1)
