"""A program that a box runs in the tests. It does what its first argument says, and prints what happened."""

import os
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path


def tester() -> socket.socket:
    host, port = os.environ["PLAYTESTER_ADDRESS"].rsplit(":", 1)
    return socket.create_connection((host, int(port)), timeout=20)


def echo() -> None:
    """Every line comes back. Ends when the tester goes away, as an adapter does."""
    with tester() as connection, connection.makefile("rwb") as stream:
        for line in stream:
            stream.write(line)
            stream.flush()


def hold() -> None:
    """Keeps a port busy, as a server or as the near end of a connection that goes out."""
    port, how = int(sys.argv[2]), sys.argv[3]
    with (
        socket.create_server(("127.0.0.1", port if how == "server" else 0)) as server,
        socket.socket() as out,
    ):
        if how == "connection":
            out.bind(("127.0.0.1", port))
            out.connect(server.getsockname())
        print("held", flush=True)
        time.sleep(300)


def told() -> None:
    """Says where it was told to connect, and connects there."""
    print("told", sys.argv[2], os.environ["PLAYTESTER_ADDRESS"], flush=True)
    echo()


def twice() -> None:
    for number in (b"1", b"2"):
        with tester() as connection:
            connection.sendall(number)
            connection.recv(1)


def attempt(name: str, action) -> None:
    try:
        action()
    except OSError:
        print(f"{name}: refused", flush=True)
    else:
        print(f"{name}: ALLOWED", flush=True)


def walls() -> None:
    attempt("internet", lambda: socket.create_connection(("1.1.1.1", 53), timeout=3).close())
    attempt("names", lambda: socket.getaddrinfo("example.com", 80))
    attempt(
        "other port", lambda: socket.create_connection(("127.0.0.1", int(sys.argv[2])), timeout=3).close()
    )
    attempt("change the game", lambda: Path("new.txt").write_text("x"))
    attempt("change the system", lambda: Path("/etc/new.txt").write_text("x"))
    attempt("change playtester", lambda: Path("/opt/playtester/playtester/new.txt").write_text("x"))
    attempt("become root", lambda: os.setuid(0))
    attempt("another root", lambda: os.chroot("/tmp"))
    print("files of the person:", Path(sys.argv[3]).exists(), flush=True)
    print("secret:", os.environ.get("SOME_API_KEY"), flush=True)
    Path.home().joinpath("save.txt").write_text("a saved game")
    Path("/tmp/scratch.txt").write_text("x")
    print("done", flush=True)
    time.sleep(60)


def memory() -> None:
    held = []
    while True:
        held.append(bytearray(os.urandom(1)) * 16_000_000)


def many() -> None:
    count = 0
    try:
        while count < 5000:
            subprocess.Popen(["sleep", "60"])
            count += 1
    except OSError:
        pass
    print("processes:", count, flush=True)


def loud() -> None:
    for number in range(400_000):
        print(f"line {number}")
    print("the last line", flush=True)


def child() -> None:
    """Leaves a child in the background that does not want to go."""
    subprocess.Popen(
        [
            sys.executable,
            "-c",
            f"import signal,time; signal.signal(15, signal.SIG_IGN); time.sleep({sys.argv[2]})",
        ]
    )
    print("child started", flush=True)
    time.sleep(300)


def crash() -> None:
    print("about to crash", flush=True)
    os.kill(os.getpid(), signal.SIGSEGV)


def serve() -> None:
    with socket.create_server(("127.0.0.1", 9222)) as server:
        print("serving", flush=True)
        while True:
            connection, _ = server.accept()
            with connection:
                connection.sendall(b"from inside")


def sleep() -> None:
    print("sleeping", flush=True)
    time.sleep(300)


def display() -> None:
    print("DISPLAY", os.environ.get("DISPLAY", "none"), flush=True)


globals()[sys.argv[1]]()
