"""ToneAI 로컬 서버를 실행하고 기본 브라우저로 엽니다.

사용법:
    python scripts/run_local.py
    python scripts/run_local.py --port 8001
    python scripts/run_local.py --no-browser
"""

from __future__ import annotations

import argparse
import errno
import os
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8000
DEFAULT_STARTUP_TIMEOUT = 60.0
POLL_INTERVAL = 0.25

_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _is_address_in_use(exc: OSError) -> bool:
    return exc.errno == errno.EADDRINUSE or getattr(exc, "winerror", None) in (10048, 10013)


def port_in_use(host: str, port: int) -> bool:
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except OSError:
        infos = []
    for family, socktype, proto, _, sockaddr in infos[:1]:
        try:
            with socket.socket(family, socktype, proto) as sock:
                sock.bind(sockaddr)
            return False
        except OSError as exc:
            if _is_address_in_use(exc):
                return True
    return False


def health_ok(url: str, timeout: float = 1.0) -> bool:
    try:
        with _OPENER.open(f"{url}/api/health", timeout=timeout) as response:
            return response.status == 200
    except (OSError, urllib.error.URLError, ValueError):
        return False


def open_browser(url: str) -> bool:
    try:
        opened = bool(webbrowser.open(url))
    except Exception:
        opened = False
    if not opened:
        print(
            "브라우저를 자동으로 열지 못했습니다. 서버는 계속 실행 중이니 위 주소를 직접 열어 주세요.",
            flush=True,
        )
    return opened


def stop_process(proc: subprocess.Popen) -> None:
    if proc.poll() is not None:
        return
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            pass


def _raise_keyboard_interrupt(signum, frame) -> None:
    raise KeyboardInterrupt


def _install_signal_handlers() -> None:
    if hasattr(signal, "SIGBREAK"):
        signal.signal(signal.SIGBREAK, _raise_keyboard_interrupt)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, _raise_keyboard_interrupt)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="ToneAI 로컬 서버 실행기")
    parser.add_argument("--host", default=DEFAULT_HOST, help="바인딩 주소 (기본: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="포트 번호 (기본: 8000)")
    parser.add_argument("--no-browser", action="store_true", help="브라우저를 자동으로 열지 않음")
    parser.add_argument(
        "--startup-timeout",
        type=float,
        default=DEFAULT_STARTUP_TIMEOUT,
        help="서버 시작 대기 시간(초, 기본: 60)",
    )
    args = parser.parse_args(argv)
    if not 1 <= args.port <= 65535:
        parser.error("--port는 1~65535 사이여야 합니다.")
    return args


def _display_url(host: str, port: int) -> str:
    display_host = "127.0.0.1" if host in ("0.0.0.0", "::") else host
    return f"http://{display_host}:{port}"


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    host, port = args.host, args.port
    url = _display_url(host, port)

    if port_in_use(host, port):
        print(
            f"포트 {port}이(가) 이미 사용 중이라 서버를 시작하지 않았습니다. "
            "기존 프로세스에는 영향을 주지 않았습니다.",
            flush=True,
        )
        print(
            f"다른 포트로 실행하려면: python scripts/run_local.py --port {port + 1}",
            flush=True,
        )
        return 1

    _install_signal_handlers()
    cmd = [
        sys.executable,
        "-m",
        "uvicorn",
        "server:app",
        "--host",
        host,
        "--port",
        str(port),
    ]
    env = os.environ.copy()
    env.setdefault("PYTHONUNBUFFERED", "1")
    creationflags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) if os.name == "nt" else 0

    proc = None
    try:
        proc = subprocess.Popen(cmd, cwd=str(ROOT), env=env, creationflags=creationflags)

        deadline = time.monotonic() + max(args.startup_timeout, 1.0)
        ready = False
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                print(
                    f"서버가 시작되지 않았습니다 (종료 코드 {proc.returncode}). "
                    "위 서버 로그의 오류 내용을 확인해 주세요.",
                    flush=True,
                )
                return proc.returncode or 1
            if health_ok(url):
                ready = True
                break
            time.sleep(POLL_INTERVAL)

        if not ready:
            print(
                f"서버가 {args.startup_timeout:.0f}초 안에 응답하지 않아 시작을 중단했습니다. "
                "위 서버 로그의 오류 내용을 확인해 주세요.",
                flush=True,
            )
            return 1

        print(f"ToneAI 로컬 서버 실행 중: {url}", flush=True)
        if args.no_browser:
            print("브라우저 자동 열기 생략 (--no-browser)", flush=True)
        else:
            open_browser(url)
        print("종료하려면 Ctrl+C를 누르세요.", flush=True)

        while True:
            code = proc.poll()
            if code is not None:
                print(f"서버가 종료되었습니다 (종료 코드 {code}).", flush=True)
                return code if code != 0 else 1
            time.sleep(POLL_INTERVAL)
    except KeyboardInterrupt:
        print("\n서버를 종료합니다...", flush=True)
        return 0
    finally:
        if proc is not None:
            stop_process(proc)


if __name__ == "__main__":
    raise SystemExit(main())
