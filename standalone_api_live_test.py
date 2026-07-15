"""Standalone live API test for TA CMI.

This script performs real API calls against a local CMI using environment variables.

Usage (PowerShell):
    $env:TA_CMI_HOST="192.168.4.250"
    $env:TA_CMI_NODE_ID="1"
    $env:TA_CMI_USERNAME="admin"
    $env:TA_CMI_PASSWORD="admin"
    python standalone_api_live_test.py

Optional query/mapping values:
    $env:TA_CMI_QUERY_PARAMS="I,O,D"
    $env:TA_CMI_READING_MAP_INPUTS="1:T_kollektor 2:T_rl"
    $env:TA_CMI_READING_MAP_OUTPUTS="1:out_pump"

Optional output state read:
    $env:TA_CMI_READ_OUTPUTS="1"

Optional write test (be careful):
    $env:TA_CMI_RUN_WRITE="1"
    $env:TA_CMI_WRITE_KIND="fixwertImpuls"   # fixwertAnalog | fixwertDigital | fixwertImpuls
    $env:TA_CMI_WRITE_INDEX="3"
    $env:TA_CMI_WRITE_VALUE="1"

Optional SSH tunnel mode:
    $env:TA_CMI_USE_SSH_TUNNEL="1"
    $env:TA_CMI_SSH_HOST="my.jump.host"
    $env:TA_CMI_SSH_USER="myuser"
    $env:TA_CMI_SSH_KEY_FILE="C:/Users/me/.ssh/id_ed25519"  # optional
    $env:TA_CMI_SSH_LOCAL_PORT="18080"                       # optional, default 18080
    $env:TA_CMI_SSH_REMOTE_HOST="192.168.4.250"              # optional, defaults to TA_CMI_HOST
    $env:TA_CMI_SSH_REMOTE_PORT="80"                         # optional, default 80
    python standalone_api_live_test.py
"""

from __future__ import annotations

import importlib.util
import os
import pathlib
import re
import socket
import subprocess
import sys
import time
import types


def _load_symbols() -> tuple[type, object]:
    repo_root = pathlib.Path(__file__).resolve().parent
    package_root = repo_root / "custom_components" / "ta_cmi_uvr"

    if "custom_components" not in sys.modules:
        custom_components_pkg = types.ModuleType("custom_components")
        custom_components_pkg.__path__ = [str(repo_root / "custom_components")]
        sys.modules["custom_components"] = custom_components_pkg

    if "custom_components.ta_cmi_uvr" not in sys.modules:
        integration_pkg = types.ModuleType("custom_components.ta_cmi_uvr")
        integration_pkg.__path__ = [str(package_root)]
        sys.modules["custom_components.ta_cmi_uvr"] = integration_pkg

    for module_name in ("const", "helpers", "models"):
        qualified = f"custom_components.ta_cmi_uvr.{module_name}"
        if qualified in sys.modules:
            continue
        spec = importlib.util.spec_from_file_location(qualified, package_root / f"{module_name}.py")
        assert spec and spec.loader
        module = importlib.util.module_from_spec(spec)
        sys.modules[qualified] = module
        spec.loader.exec_module(module)

    api_name = "custom_components.ta_cmi_uvr.api"
    api_spec = importlib.util.spec_from_file_location(api_name, package_root / "api.py")
    assert api_spec and api_spec.loader
    api_module = importlib.util.module_from_spec(api_spec)
    sys.modules[api_name] = api_module
    api_spec.loader.exec_module(api_module)

    return api_module.TaCmiClient, api_module.TaCmiApiError


TaCmiClient, TaCmiApiError = _load_symbols()


def _required_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


def _is_enabled(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _parse_mapping_text(raw: str | None) -> dict[int, str]:
    if not raw:
        return {}
    mapping: dict[int, str] = {}
    for token in raw.split():
        if ":" not in token:
            continue
        idx_text, name = token.split(":", 1)
        try:
            idx = int(idx_text)
        except ValueError:
            continue
        mapping[idx] = name
    return mapping


def _detect_number_indices(flattened: dict[str, object]) -> dict[str, list[int]]:
    """Detect available TA Number indices from flattened payload keys.

    Keys look like: Data_Inputs_0_Number=5 for list-based payloads.
    """
    pattern = re.compile(r"^Data_([A-Za-z0-9\-_]+)_\d+_Number$")
    detected: dict[str, set[int]] = {}

    for key, value in flattened.items():
        match = pattern.match(key)
        if not match:
            continue

        category = match.group(1)
        try:
            number = int(str(value))
        except (TypeError, ValueError):
            continue

        detected.setdefault(category, set()).add(number)

    return {category: sorted(numbers) for category, numbers in detected.items()}


def _wait_for_local_port(host: str, port: int, timeout_seconds: float = 8.0) -> bool:
    deadline = time.time() + timeout_seconds
    while time.time() < deadline:
        try:
            with socket.create_connection((host, port), timeout=0.4):
                return True
        except OSError:
            time.sleep(0.2)
    return False


def _start_ssh_tunnel(default_remote_host: str) -> tuple[subprocess.Popen[str], str]:
    ssh_host = _required_env("TA_CMI_SSH_HOST")
    ssh_user = _required_env("TA_CMI_SSH_USER")
    ssh_port = int(os.getenv("TA_CMI_SSH_PORT", "22"))
    local_port = int(os.getenv("TA_CMI_SSH_LOCAL_PORT", "18080"))
    remote_host = os.getenv("TA_CMI_SSH_REMOTE_HOST", default_remote_host)
    remote_port = int(os.getenv("TA_CMI_SSH_REMOTE_PORT", "80"))
    key_file = os.getenv("TA_CMI_SSH_KEY_FILE")
    strict_host_key = _is_enabled("TA_CMI_SSH_STRICT_HOST_KEY", default=True)

    tunnel_spec = f"{local_port}:{remote_host}:{remote_port}"

    cmd = [
        "ssh",
        "-N",
        "-L",
        tunnel_spec,
        "-p",
        str(ssh_port),
        "-o",
        "ExitOnForwardFailure=yes",
        "-o",
        "ServerAliveInterval=30",
        "-o",
        "ServerAliveCountMax=3",
    ]

    if not strict_host_key:
        null_device = "NUL" if os.name == "nt" else "/dev/null"
        cmd.extend(["-o", "StrictHostKeyChecking=no", "-o", f"UserKnownHostsFile={null_device}"])

    if key_file:
        cmd.extend(["-i", key_file])

    cmd.append(f"{ssh_user}@{ssh_host}")

    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )

    if not _wait_for_local_port("127.0.0.1", local_port, timeout_seconds=8.0):
        stderr = ""
        if proc.poll() is not None:
            _stdout, stderr = proc.communicate(timeout=1)
        try:
            proc.terminate()
            proc.wait(timeout=2)
        except Exception:  # noqa: BLE001
            pass
        msg = stderr.strip() if stderr else "SSH tunnel did not become ready"
        raise RuntimeError(msg)

    local_host = f"127.0.0.1:{local_port}"
    return proc, local_host


def _stop_ssh_tunnel(proc: subprocess.Popen[str] | None) -> None:
    if proc is None:
        return
    if proc.poll() is not None:
        return
    try:
        proc.terminate()
        proc.wait(timeout=4)
    except Exception:  # noqa: BLE001
        try:
            proc.kill()
            proc.wait(timeout=2)
        except Exception:  # noqa: BLE001
            pass


def main() -> int:
    host = _required_env("TA_CMI_HOST")
    node_id = int(_required_env("TA_CMI_NODE_ID"))
    username = os.getenv("TA_CMI_USERNAME", "admin")
    password = os.getenv("TA_CMI_PASSWORD", "admin")
    query_params = os.getenv("TA_CMI_QUERY_PARAMS", "I,O,D")
    use_ssh_tunnel = _is_enabled("TA_CMI_USE_SSH_TUNNEL", default=False)

    mapping_by_category = {
        "inputs": _parse_mapping_text(os.getenv("TA_CMI_READING_MAP_INPUTS")),
        "outputs": _parse_mapping_text(os.getenv("TA_CMI_READING_MAP_OUTPUTS")),
        "dl_bus": _parse_mapping_text(os.getenv("TA_CMI_READING_MAP_DL_BUS")),
        "logging_analog": _parse_mapping_text(os.getenv("TA_CMI_READING_MAP_LOGGING_ANALOG")),
        "logging_digital": _parse_mapping_text(os.getenv("TA_CMI_READING_MAP_LOGGING_DIGITAL")),
    }

    tunnel_proc: subprocess.Popen[str] | None = None
    effective_host = host

    try:
        if use_ssh_tunnel:
            print("[0/3] Starting SSH tunnel...")
            tunnel_proc, effective_host = _start_ssh_tunnel(default_remote_host=host)
            print(f"[OK] SSH tunnel ready at http://{effective_host}")

        client = TaCmiClient(
            host=effective_host,
            node_id=node_id,
            username=username,
            password=password,
            query_params=query_params,
            mapping_by_category=mapping_by_category,
        )

        print("[1/3] Reading JSON snapshot...")
        snapshot = client.fetch_snapshot()
        print(f"[OK] status={snapshot.data.status} model={snapshot.data.model} api={snapshot.data.api_version}")
        mapped_count = len(snapshot.data.readings)
        print(f"[OK] mapped readings count={mapped_count}")

        if mapped_count == 0:
            print("[WARN] No mapped readings were extracted. This usually means no reading mappings are configured or indices do not match.")
            detected = _detect_number_indices(snapshot.flattened)
            if detected:
                print("[INFO] Detected Number indices in payload:")
                for category in sorted(detected.keys()):
                    values = ", ".join(str(v) for v in detected[category])
                    print(f"  - {category}: {values}")
                print("[INFO] Example: set TA_CMI_READING_MAP_INPUTS to values like '5:T_kollektor 6:T_rl'.")
            else:
                print("[INFO] Could not detect numbered categories automatically; verify TA_CMI_QUERY_PARAMS and payload format.")

        for name in sorted(snapshot.data.readings.keys())[:15]:
            item = snapshot.data.readings[name]
            unit = f" {item.unit}" if item.unit else ""
            print(f"  - {name}: {item.value}{unit}")

        if os.getenv("TA_CMI_READ_OUTPUTS", "0") == "1":
            print("[2/3] Reading output states...")
            states, _ = client.fetch_output_states(mapping_by_category["outputs"])
            print(f"[OK] output states count={len(states)}")
            for name in sorted(states.keys()):
                print(f"  - {name}: {states[name]}")
        else:
            print("[2/3] Skipping output state read (set TA_CMI_READ_OUTPUTS=1 to enable)")

        if os.getenv("TA_CMI_RUN_WRITE", "0") == "1":
            kind = os.getenv("TA_CMI_WRITE_KIND", "fixwertImpuls")
            index = int(_required_env("TA_CMI_WRITE_INDEX"))
            value = _required_env("TA_CMI_WRITE_VALUE")
            print(f"[3/3] Running write: kind={kind} index={index} value={value}")
            client.set_fixwert(kind, index, value)
            print("[OK] Write request sent")
        else:
            print("[3/3] Skipping write test (set TA_CMI_RUN_WRITE=1 to enable)")
    finally:
        if use_ssh_tunnel:
            _stop_ssh_tunnel(tunnel_proc)

    print("All checks completed.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except TaCmiApiError as err:
        print(f"[FAIL] API error: {err}")
        raise SystemExit(2)
    except Exception as err:  # noqa: BLE001
        print(f"[FAIL] {err}")
        raise SystemExit(1)
