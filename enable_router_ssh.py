#!/usr/bin/env python3
"""Enable and optionally persist SSH access on a FiberHome router.

This uses the local router API helpers bundled in this folder. It is intended
for the owner's LAN only.
"""
from __future__ import annotations

import argparse
import contextlib
import getpass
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
PERSIST_DIR = "/data/fiberhome-ssh"
PERSIST_SHADOW = f"{PERSIST_DIR}/shadow"
PERSIST_ORIGINAL = f"{PERSIST_DIR}/shadow.original"
PERSIST_RESTORE = f"{PERSIST_DIR}/restore.sh"
DROPBEAR_KEY = "/data/dropbear_rsa_key"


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


def generate_password() -> str:
    """Generate a random SSH password using the project's safe character set."""
    alphabet = string.ascii_letters + string.digits + "@%+=_"
    return "".join(secrets.choice(alphabet) for _ in range(18))


def load_saved_password() -> str | None:
    """Return the locally stored SSH password when one is available."""
    try:
        password = PASS_FILE.read_text(encoding="utf-8").strip()
        return password or None
    except (OSError, UnicodeError):
        return None


def save_password(password: str) -> None:
    """Atomically save the SSH password locally after router-side success."""
    PASS_FILE.parent.mkdir(parents=True, exist_ok=True)
    temporary = PASS_FILE.with_name(f".{PASS_FILE.name}.{os.getpid()}.tmp")
    temporary.write_text(password + "\n", encoding="utf-8")
    with contextlib.suppress(Exception):
        os.chmod(temporary, 0o600)
    os.replace(temporary, PASS_FILE)
    with contextlib.suppress(Exception):
        os.chmod(PASS_FILE, 0o600)


def save_password_safely(password: str) -> None:
    """Save the local password without hiding an otherwise successful run."""
    try:
        save_password(password)
    except OSError as exc:
        print(f"Warning: SSH is active, but the local password file could not be saved: {exc}")


def get_or_create_password() -> str:
    """Return the saved SSH password, or generate one without saving it yet."""
    return load_saved_password() or generate_password()


def prompt_new_password() -> str | None:
    """Prompt twice for a new SSH password without exposing it in shell history."""
    first = getpass.getpass("New SSH password: ")
    if not first:
        print("Password cannot be empty.")
        return None
    second = getpass.getpass("Confirm SSH password: ")
    if first != second:
        print("Passwords do not match.")
        return None
    return first


def make_restore_script() -> str:
    """Return the idempotent router-side script used for reboot persistence."""
    return f"""#!/bin/sh
ROUTER_IP='{ROUTER_IP}'
PERSIST_DIR='{PERSIST_DIR}'
SHADOW='{PERSIST_SHADOW}'
KEY='{DROPBEAR_KEY}'

[ -s "$SHADOW" ] || exit 1

umount /etc/shadow 2>/dev/null || true
mount --bind "$SHADOW" /etc/shadow || exit 1

[ -s "$KEY" ] || dropbearkey -t rsa -f "$KEY" >/dev/null 2>&1 || exit 1

listener_up() {{
    if command -v netstat >/dev/null 2>&1; then
        netstat -lnt 2>/dev/null | grep -Fq "$ROUTER_IP:22"
        return $?
    fi
    pidof dropbear >/dev/null 2>&1
}}

if ! listener_up; then
    dropbear -p "$ROUTER_IP:22" -r "$KEY" >/tmp/fiberhome-ssh-dropbear.log 2>&1 || exit 1
fi

LAN_IF="$(ip route show 192.168.8.0/24 2>/dev/null | awk '
    / dev / {{
        for (i = 1; i <= NF; i++) {{
            if ($i == "dev") {{ print $(i + 1); exit }}
        }}
    }}')"
[ -n "$LAN_IF" ] || LAN_IF='br0'

iptables -C INPUT -i "$LAN_IF" -d "$ROUTER_IP" -p tcp --dport 22 -j ACCEPT 2>/dev/null || \
    iptables -I INPUT 1 -i "$LAN_IF" -d "$ROUTER_IP" -p tcp --dport 22 -j ACCEPT
"""


def make_payload(root_hash: str, persist: bool = False) -> str:
    """Build the router-side SSH enable/password-update payload."""
    persistence_setup = ""
    if persist:
        restore_script = make_restore_script().rstrip("\n")
        persistence_setup = f"""
cat > '{PERSIST_RESTORE}' <<'FHSSH_RESTORE'
{restore_script}
FHSSH_RESTORE
chmod 700 '{PERSIST_RESTORE}' || exit 1

command -v uci >/dev/null 2>&1 || exit 1
INC_SECTION=''
for SECTION in $(uci show firewall 2>/dev/null | \
    sed -n 's/^firewall\\.\\([^=]*\\)=include$/\\1/p'); do
    if [ "$(uci -q get firewall.$SECTION.path 2>/dev/null)" = '{PERSIST_RESTORE}' ]; then
        INC_SECTION="$SECTION"
        break
    fi
done
if [ -z "$INC_SECTION" ]; then
    INC_SECTION="$(uci add firewall include)" || exit 1
fi
uci set firewall.$INC_SECTION.path='{PERSIST_RESTORE}' || exit 1
uci set firewall.$INC_SECTION.reload='1' || exit 1
uci commit firewall || exit 1
"""

    persist_flag = "1" if persist else "0"
    return f"""#!/bin/sh
ROOT_HASH='{root_hash}'
PERSIST_REQUEST='{persist_flag}'
PERSIST_DIR='{PERSIST_DIR}'
PERSIST_SHADOW='{PERSIST_SHADOW}'
PERSIST_ORIGINAL='{PERSIST_ORIGINAL}'

umount /etc/shadow 2>/dev/null || true

if [ "$PERSIST_REQUEST" = '1' ]; then
    [ -d /data ] && [ -w /data ] || exit 1
    mkdir -p "$PERSIST_DIR" || exit 1
    if [ ! -s "$PERSIST_ORIGINAL" ]; then
        cp /etc/shadow "$PERSIST_ORIGINAL" || exit 1
        chmod 600 "$PERSIST_ORIGINAL" 2>/dev/null || true
    fi
fi

if [ -s "$PERSIST_SHADOW" ]; then
    SHADOW_SOURCE="$PERSIST_SHADOW"
    SHADOW_TARGET="$PERSIST_SHADOW"
elif [ "$PERSIST_REQUEST" = '1' ]; then
    SHADOW_SOURCE='/etc/shadow'
    SHADOW_TARGET="$PERSIST_SHADOW"
else
    SHADOW_SOURCE='/etc/shadow'
    SHADOW_TARGET='/tmp/fiberhome_ssh_shadow'
fi

SHADOW_TMP="${{SHADOW_TARGET}}.tmp.$$"
if ! awk -F: -v OFS=: -v root_hash="$ROOT_HASH" '
    $1 == "root" {{ $2 = root_hash; found = 1 }}
    {{ print }}
    END {{ if (!found) exit 1 }}
' "$SHADOW_SOURCE" > "$SHADOW_TMP"; then
    rm -f "$SHADOW_TMP"
    exit 1
fi
chmod 600 "$SHADOW_TMP" 2>/dev/null || true
mv "$SHADOW_TMP" "$SHADOW_TARGET" || exit 1
{persistence_setup}
mount --bind "$SHADOW_TARGET" /etc/shadow || exit 1

KEY='{DROPBEAR_KEY}'
[ -d /data ] || KEY='/tmp/dropbear_rsa_key'
[ -s "$KEY" ] || dropbearkey -t rsa -f "$KEY" >/dev/null 2>&1 || exit 1

if command -v netstat >/dev/null 2>&1; then
    netstat -lnt 2>/dev/null | grep -Fq '{ROUTER_IP}:22' || \
        dropbear -p '{ROUTER_IP}:22' -r "$KEY" >/tmp/fiberhome-ssh-dropbear.log 2>&1 || exit 1
elif ! pidof dropbear >/dev/null 2>&1; then
    dropbear -p '{ROUTER_IP}:22' -r "$KEY" >/tmp/fiberhome-ssh-dropbear.log 2>&1 || exit 1
fi

LAN_IF="$(ip route show 192.168.8.0/24 2>/dev/null | awk '
    / dev / {{
        for (i = 1; i <= NF; i++) {{
            if ($i == "dev") {{ print $(i + 1); exit }}
        }}
    }}')"
[ -n "$LAN_IF" ] || LAN_IF='br0'
iptables -C INPUT -i "$LAN_IF" -d '{ROUTER_IP}' -p tcp --dport 22 -j ACCEPT 2>/dev/null || \
    iptables -I INPUT 1 -i "$LAN_IF" -d '{ROUTER_IP}' -p tcp --dport 22 -j ACCEPT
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


def local_ip_for_router() -> str:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect((ROUTER_IP, 80))
        return s.getsockname()[0]
    finally:
        s.close()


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


def parse_args(argv=None):
    """Parse command-line options while keeping the original mode as default."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--persist",
        action="store_true",
        help="restore SSH automatically after router reboot",
    )
    password_group = parser.add_mutually_exclusive_group()
    password_group.add_argument(
        "--change-password",
        action="store_true",
        help="prompt for and apply a new SSH password",
    )
    password_group.add_argument(
        "--regenerate-password",
        action="store_true",
        help="generate and apply a fresh random SSH password",
    )
    return parser.parse_args(argv)


def print_success(password: str, persist: bool, password_changed: bool) -> None:
    print("")
    if password_changed:
        print("SSH password updated.")
    else:
        print("SSH is enabled.")
    print(f"Login command: ssh root@{ROUTER_IP}")
    print(f"Password: {password}")
    print("")
    if persist:
        print("SSH persistence is enabled and will be restored after reboot.")
    else:
        print("Note: use --persist to restore SSH automatically after a router reboot.")


def main(argv=None) -> int:
    args = parse_args(argv)

    with contextlib.suppress(Exception):
        sys.stdout.reconfigure(line_buffering=True)

    if args.change_password:
        password = prompt_new_password()
        if password is None:
            return 2
    elif args.regenerate_password:
        password = generate_password()
    else:
        password = get_or_create_password()

    password_changed = args.change_password or args.regenerate_password
    root_hash = md5_crypt(password)
    bind_ip = local_ip_for_router()
    payload = make_payload(root_hash, persist=args.persist)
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

            if password_changed:
                print("Applying SSH password update...")
            elif args.persist:
                print("Enabling SSH with reboot persistence...")
            else:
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
                    save_password_safely(password)
                    print_success(password, args.persist, password_changed)
                    return 0

                print("HTTP delivery did not open SSH; trying inline payload fallback...")

            send_inline_payload(client, payload)

            if wait_for_ssh(timeout=50):
                save_password_safely(password)
                print_success(password, args.persist, password_changed)
                return 0

            print(
                "SSH did not open. Try running this file again while connected "
                "to the router Wi-Fi/LAN."
            )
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
