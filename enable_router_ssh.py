#!/usr/bin/env python3
"""One-shot SSH enabler for the user's FiberHome router.

This uses the local router API helpers bundled in this folder. It is intended
for the owner's LAN only.
"""
from __future__ import annotations

import contextlib
import hashlib
import http.server
import ipaddress
import json
import os
import secrets
import socket
import string
import sys
import tempfile
import threading
import time
from pathlib import Path

from api_client import RouterClient
from shared.auth_store import load_credentials
import router_api as api


ROUTER_IP = "192.168.8.1"
HTTP_PORT = 8765
PASS_FILE = Path.home() / ".fiberguard" / "ssh_password.txt"
SHADOW_SALT = "fbssh"


def _to64(value: int, length: int) -> str:
    alphabet = "./0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
    result = ""
    while length > 0:
        result += alphabet[value & 0x3F]
        value >>= 6
        length -= 1
    return result


def md5_crypt(password: str, salt: str = SHADOW_SALT) -> str:
    """Return a Linux /etc/shadow md5-crypt hash without needing openssl."""
    magic = "$1$"
    salt = salt.split("$", 1)[0][:8]
    pw = password.encode("utf-8")
    salt_b = salt.encode("ascii")
    magic_b = magic.encode("ascii")

    ctx = pw + magic_b + salt_b
    final = hashlib.md5(pw + salt_b + pw).digest()

    remaining = len(pw)
    while remaining > 0:
        ctx += final[: min(16, remaining)]
        remaining -= 16

    i = len(pw)
    while i:
        ctx += b"\x00" if i & 1 else pw[:1]
        i >>= 1

    final = hashlib.md5(ctx).digest()
    for i in range(1000):
        ctx = b""
        ctx += pw if i & 1 else final
        if i % 3:
            ctx += salt_b
        if i % 7:
            ctx += pw
        ctx += final if i & 1 else pw
        final = hashlib.md5(ctx).digest()

    encoded = (
        _to64((final[0] << 16) | (final[6] << 8) | final[12], 4)
        + _to64((final[1] << 16) | (final[7] << 8) | final[13], 4)
        + _to64((final[2] << 16) | (final[8] << 8) | final[14], 4)
        + _to64((final[3] << 16) | (final[9] << 8) | final[15], 4)
        + _to64((final[4] << 16) | (final[10] << 8) | final[5], 4)
        + _to64(final[11], 2)
    )
    return f"{magic}{salt}${encoded}"


def local_ip_for_router() -> str:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect((ROUTER_IP, 80))
        return s.getsockname()[0]
    finally:
        s.close()


def get_or_create_password() -> str:
    if PASS_FILE.exists():
        return PASS_FILE.read_text(encoding="utf-8").strip()

    alphabet = string.ascii_letters + string.digits + "@%+=_"
    password = "".join(secrets.choice(alphabet) for _ in range(18))
    PASS_FILE.parent.mkdir(parents=True, exist_ok=True)
    PASS_FILE.write_text(password + "\n", encoding="utf-8")
    with contextlib.suppress(Exception):
        os.chmod(PASS_FILE, 0o600)
    return password


def make_payload(root_hash: str) -> str:
    return f"""#!/bin/sh
ROOT_HASH='{root_hash}'

[ -f /data/shadow_orig ] || cp /etc/shadow /data/shadow_orig 2>/dev/null
umount /etc/shadow 2>/dev/null

cat > /tmp/shadow_new <<EOF
root:${{ROOT_HASH}}:18673:0:99999:7:::
daemon:*:0:0:99999:7:::
ftp:*:0:0:99999:7:::
network:*:0:0:99999:7:::
nobody:*:0:0:99999:7:::
dnsmasq:*:0:0:99999:7:::
sshd:*:0:0:99999:7:::
EOF

mount --bind /tmp/shadow_new /etc/shadow

KEY=/data/dropbear_rsa_key
[ -d /data ] || KEY=/tmp/dropbear_rsa_key
[ -f "$KEY" ] || dropbearkey -t rsa -f "$KEY" 2>/dev/null

pidof dropbear >/dev/null
if [ $? -ne 0 ]; then
    dropbear -p {ROUTER_IP}:22 -r "$KEY"
fi

iptables -C INPUT -p tcp --dport 22 -j ACCEPT 2>/dev/null
if [ $? -ne 0 ]; then
    iptables -I INPUT 1 -p tcp --dport 22 -j ACCEPT
fi
"""


def shell_quote(value: str) -> str:
    return "'" + value.replace("'", "'\"'\"'") + "'"


def likely_same_lan(local_ip: str, router_ip: str) -> bool:
    try:
        local_net = ipaddress.ip_network(f"{local_ip}/24", strict=False)
        router_net = ipaddress.ip_network(f"{router_ip}/24", strict=False)
        return local_net == router_net
    except ValueError:
        return False


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, fmt: str, *args) -> None:
        pass


def start_http_server(directory: Path, bind_ip: str):
    handler = lambda *args, **kwargs: QuietHandler(*args, directory=str(directory), **kwargs)
    server = http.server.ThreadingHTTPServer((bind_ip, HTTP_PORT), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server


def wait_for_ssh(timeout: int = 35) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with socket.create_connection((ROUTER_IP, 22), timeout=3):
                return True
        except OSError:
            time.sleep(2)
    return False


def sms_payload(command: str) -> dict:
    return {"recv_number": "10000", "encode_schema": "GSM_8BIT", "content": f"x`{command}`"}


def send_sms_commands(
    client: RouterClient,
    commands: list[str],
    *,
    per_command_timeout: float = 3.0,
    delay: float = 0.35,
):
    if not commands:
        return 0

    payloads = [sms_payload(command) for command in commands]
    total_timeout = max(8, int((per_command_timeout + delay) * len(commands) + 5))
    js = f"""
(async () => {{
    const payloads = {json.dumps(payloads)};
    const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
    const withTimeout = (promise, ms) => Promise.race([
        promise,
        sleep(ms).then(() => ({{timeout: true}}))
    ]);
    let sent = 0;
    for (const payload of payloads) {{
        try {{
            await withTimeout($post('send_msg', payload), {int(per_command_timeout * 1000)});
        }} catch (e) {{}}
        sent += 1;
        await sleep({int(delay * 1000)});
    }}
    return sent;
}})()
"""
    with client._eval_lock:
        return client._eval(js, timeout=total_timeout)


def send_sms_command(client: RouterClient, command: str):
    return send_sms_commands(client, [command])


def send_http_fetch_commands(client: RouterClient, url: str) -> None:
    send_sms_commands(
        client,
        [
            "rm -f /tmp/ssh_enable.sh",
            f"curl -sSLk -o /tmp/ssh_enable.sh {url}",
            f"[ -s /tmp/ssh_enable.sh ] || wget -O /tmp/ssh_enable.sh {url}",
            f"[ -s /tmp/ssh_enable.sh ] || busybox wget -O /tmp/ssh_enable.sh {url}",
            "sh /tmp/ssh_enable.sh",
        ],
        per_command_timeout=4,
        delay=0.5,
    )


def send_inline_payload(client: RouterClient, payload: str, delay: float = 0.3) -> None:
    lines = payload.splitlines()
    write_commands = ["rm -f /tmp/ssh_enable.sh", ": > /tmp/ssh_enable.sh"]
    write_commands.extend(
        f"printf '%s\\n' {shell_quote(line)} >> /tmp/ssh_enable.sh"
        for line in lines
    )

    chunk_size = 8
    for start in range(0, len(write_commands), chunk_size):
        chunk = write_commands[start : start + chunk_size]
        send_sms_commands(client, chunk, per_command_timeout=3, delay=delay)
        sent_lines = min(max(start + chunk_size - 2, 0), len(lines))
        if sent_lines:
            print(f"  sent inline payload lines {sent_lines}/{len(lines)}...")

    send_sms_commands(client, ["chmod +x /tmp/ssh_enable.sh", "sh /tmp/ssh_enable.sh"], delay=0.5)


def main() -> int:
    with contextlib.suppress(Exception):
        sys.stdout.reconfigure(line_buffering=True)

    password = get_or_create_password()
    root_hash = md5_crypt(password)
    bind_ip = local_ip_for_router()
    payload = make_payload(root_hash)
    same_lan = likely_same_lan(bind_ip, ROUTER_IP)

    with tempfile.TemporaryDirectory(prefix="fh_ssh_") as tmp:
        tmpdir = Path(tmp)
        (tmpdir / "ssh_enable.sh").write_text(payload, encoding="utf-8")
        server = start_http_server(tmpdir, bind_ip) if same_lan else None

        username, router_password, _ = load_credentials()
        if not username or not router_password:
            username, router_password = "superadmin", "F1ber$dm"

        client = RouterClient(ROUTER_IP)
        original_sms_enabled = None
        try:
            print("Connecting to router...")
            if not client.login(username, router_password):
                print(f"Login failed: {client.last_error}")
                return 2

            advance = api.get_advance(client)
            if advance:
                original_sms_enabled = str(advance.get("SmsDisable")) == "0"

            print("Sending SSH enable commands...")
            print(f"Local callback address: {bind_ip}:{HTTP_PORT}")
            if not same_lan:
                print(
                    "Warning: your PC and router appear to be on different /24 subnets; "
                    "skipping HTTP delivery and using inline fallback."
                )

            api.set_sms_enable(client, True)
            if same_lan:
                send_http_fetch_commands(client, f"http://{bind_ip}:{HTTP_PORT}/ssh_enable.sh")

                if wait_for_ssh():
                    print("")
                    print("SSH is enabled.")
                    print(f"Login command: ssh root@{ROUTER_IP}")
                    print(f"Password: {password}")
                    print("")
                    print("Note: run this file again after a router reboot.")
                    return 0

                print("HTTP delivery did not open SSH; trying inline payload fallback...")

            send_inline_payload(client, payload)

            if wait_for_ssh(timeout=50):
                print("")
                print("SSH is enabled.")
                print(f"Login command: ssh root@{ROUTER_IP}")
                print(f"Password: {password}")
                print("")
                print("Note: run this file again after a router reboot.")
                return 0

            print("SSH did not open. Try running this file again while connected to the router Wi-Fi/LAN.")
            return 3
        finally:
            with contextlib.suppress(Exception):
                if original_sms_enabled is not None:
                    api.set_sms_enable(client, original_sms_enabled)
            with contextlib.suppress(Exception):
                client.close()
            if server is not None:
                server.shutdown()


if __name__ == "__main__":
    raise SystemExit(main())
