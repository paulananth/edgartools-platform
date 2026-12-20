"""One background service on a loopback port of this machine, and the env files that hold its settings.

Whoever starts a service records its process, and only that process is ever signalled or sent a key. Nothing prints a value.
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
import urllib.request
from dataclasses import dataclass
from pathlib import Path


def read_env(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    pairs = (line.split("=", 1) for line in path.read_text().splitlines() if "=" in line and not line.startswith("#"))
    return {key.strip(): unquote(value.strip()) for key, value in pairs}


def unquote(value: str) -> str:
    """A value written as "x" or 'x' is x, as a shell reads it."""
    return value[1:-1] if len(value) > 1 and value[0] == value[-1] and value[0] in "\"'" else value


def write_private(path: Path, text: str) -> None:
    """The file is the owner's alone before it holds anything, and is at its path only once it is whole."""
    part = path.with_name(path.name + ".part")
    part.touch(mode=0o600)
    part.chmod(0o600)
    part.write_text(text)
    part.replace(path)


def private_folder(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)
    path.chmod(0o700)


def set_env(path: Path, values: dict[str, str]) -> None:
    """Set each key in an app's env file, keeping every other line and the file's mode."""
    lines, seen = [], set()
    for line in path.read_text().splitlines():
        key = line.split("=", 1)[0].strip()
        if key in values:
            lines.append(f"{key}={values[key]}")
            seen.add(key)
        else:
            lines.append(line)
    lines += [f"{key}={value}" for key, value in values.items() if key not in seen]
    path.write_text("\n".join(lines) + "\n")


def listeners(port: int) -> list[int]:
    """The processes listening on the port, found by the port itself."""
    found = subprocess.run(["lsof", "-t", f"-iTCP:{port}", "-sTCP:LISTEN"], capture_output=True, text=True).stdout.split()
    return [int(pid) for pid in found]


def owner(pid: int) -> int | None:
    found = subprocess.run(["ps", "-p", str(pid), "-o", "uid="], capture_output=True, text=True).stdout.strip()
    return int(found) if found.isdigit() else None


def owned(pid: int | None, listening: list[int], uid: int | None) -> bool:
    """The recorded process is the service while it listens on the port and runs as this user. Nothing a process says
    about itself counts: another service on the port is never signalled and never sent a key."""
    return pid is not None and pid in listening and uid == os.getuid()


def halt(process: subprocess.Popen) -> None:
    process.terminate()
    try:
        process.wait(timeout=30)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


@dataclass(frozen=True)
class Service:
    name: str
    port: int
    health: str
    log: Path
    pid: Path

    def recorded(self) -> int | None:
        """The process `up` started, as it recorded it in the owner-only folder."""
        try:
            return int(self.pid.read_text())
        except (OSError, ValueError):
            return None

    def running(self) -> int | None:
        pid = self.recorded()
        return pid if owned(pid, listeners(self.port), owner(pid) if pid else None) else None

    def up(self, command: list[str], env: dict[str, str]) -> None:
        if self.running():
            sys.exit(f"the {self.name} already serves port {self.port}")
        if listeners(self.port):
            sys.exit(f"another service holds port {self.port}; free it or stop that service yourself")
        # However `up` ends before the process is recorded (an interrupt, a stop signal, an exit), that process stops with it.
        # A stop is only noted where it lands, so it can never fall between the process starting and `up` holding it.
        stops: list[int] = []
        previous = {stop: signal.signal(stop, lambda signum, _: stops.append(signum)) for stop in (signal.SIGINT, signal.SIGTERM)}
        process = None
        try:
            with self.log.open("ab") as log:
                process = subprocess.Popen(command, env=os.environ | env, stdout=log, stderr=log, start_new_session=True)
            self.wait(process, stops)
            # Recorded only once this process serves the port: a launch that loses the port records nothing.
            try:
                write_private(self.pid, f"{process.pid}\n")
            except OSError as error:
                sys.exit(f"{self.name} stopped: its process could not be recorded in {self.pid} ({type(error).__name__})")
        except BaseException:
            if process:
                halt(process)
            raise
        finally:
            for stop, handler in previous.items():
                signal.signal(stop, handler)
        if stops:  # a stop that landed after `wait` last looked: the recorded process stops and its record goes
            halt(process)
            self.pid.unlink(missing_ok=True)
            sys.exit(f"up was stopped; the {self.name} was halted")
        print(f"{self.name} up on 127.0.0.1:{self.port}")

    def wait(self, process: subprocess.Popen, stops: list[int]) -> None:
        for _ in range(90):
            if stops:
                sys.exit(f"up was stopped before the {self.name} was recorded")
            if process.poll() is not None:
                sys.exit(f"{self.name} exited with {process.returncode}; read {self.log}")
            if process.pid in listeners(self.port) and self.answers():
                return
            time.sleep(1)
        sys.exit(f"{self.name} did not answer in 90 s and was stopped; read {self.log}")

    def answers(self) -> bool:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{self.port}{self.health}", timeout=2):
                return True
        except OSError:
            return False

    def stop(self) -> None:
        pid = self.running()
        if not pid:
            held = listeners(self.port)
            print(f"another service holds port {self.port}; left running" if held else f"{self.name} was not running")
            return
        os.kill(pid, signal.SIGTERM)
        for _ in range(30):
            if pid not in listeners(self.port):
                self.pid.unlink(missing_ok=True)
                print(f"{self.name} stopped")
                return
            time.sleep(1)
        sys.exit(f"port {self.port} is still served after 30 s")
