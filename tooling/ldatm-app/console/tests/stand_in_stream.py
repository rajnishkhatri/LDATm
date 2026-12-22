"""A stand-in for a device's screen stream, for the console's tests: a small server on 127.0.0.1 written here.

Standard library only. It is no device and starts none. It listens on a free port of this Mac, keeps every byte
each connection sent it, and answers a request the way the screen stream of a device's driver does: a head with a
`Server` line, then pictures as parts, each with its length. A test sends the pictures by hand, so nothing waits
on a clock.

The pictures are a few bytes that start and end as a JPEG file does. They are no real screen.
"""
from __future__ import annotations

import socket
import threading

NAME = "WDA MJPEG Server"
BOUND_S = 5  # how long a wait may hang before it gives up; nothing waits this long when the code is right
HEAD = (
    "HTTP/1.0 200 OK\r\nServer: {name}\r\nConnection: close\r\nMax-Age: 0\r\nExpires: 0\r\nCache-Control: no-cache, private\r\n"
    "Pragma: no-cache\r\nContent-Type: multipart/x-mixed-replace; boundary=--BoundaryString\r\n\r\n"
)


def picture(number: int, size: int = 64) -> bytes:
    """A stand-in picture: the first and last bytes of a JPEG file, and its number between them."""
    return b"\xff\xd8\xff\xe0" + f"picture-{number}".encode("ascii").ljust(size, b".") + b"\xff\xd9"


def part(body: bytes, kind: str = "image/jpeg", length: str | None = None) -> bytes:
    """One part of the stream, as the driver writes it."""
    return f"--BoundaryString\r\nContent-type: {kind}\r\nContent-Length: {len(body) if length is None else length}\r\n\r\n".encode("ascii") + body + b"\r\n\r\n"


class Stream:
    """`with Stream() as device:` then `device.port`, `device.send(picture(1))`, `device.open`, `device.received`."""

    def __init__(self, name: str | None = NAME, head: str | None = None, silent: bool = False):
        self.head = None if silent else (head if head is not None else HEAD.format(name=name)).encode("latin-1")
        self.state = threading.Condition()
        self.open: list[socket.socket] = []  # the connections that are open now, each after its request was answered
        self.received: list[bytearray] = []  # what each connection sent, for every connection there ever was
        self.accepted = 0

    def __enter__(self) -> "Stream":
        self.listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.listener.bind(("127.0.0.1", 0))
        self.listener.listen()
        self.port = self.listener.getsockname()[1]
        self.thread = threading.Thread(target=self.accept, daemon=True)
        self.thread.start()
        return self

    def __exit__(self, *exc: object) -> None:
        self.listener.close()
        with self.state:
            held = list(self.open)
        for conn in held:
            self.drop(conn)
        self.thread.join(BOUND_S)

    def accept(self) -> None:
        while True:
            try:
                conn, _ = self.listener.accept()
            except OSError:
                return  # the test is over
            with self.state:
                self.accepted += 1
                self.received.append(bytearray())
                kept = self.received[-1]
            threading.Thread(target=self.serve, args=(conn, kept), daemon=True).start()

    def serve(self, conn: socket.socket, kept: bytearray) -> None:
        """One connection: its request is read and answered, and whatever else it sends is kept until it closes."""
        answered = False
        try:
            while True:
                chunk = conn.recv(65536)
                if not chunk:
                    return
                with self.state:
                    kept.extend(chunk)
                if not answered and b"\r\n\r\n" in kept:
                    answered = True
                    if self.head is not None:
                        conn.sendall(self.head)
                    with self.state:
                        self.open.append(conn)
                        self.state.notify_all()
        except OSError:
            return
        finally:
            with self.state:
                if conn in self.open:
                    self.open.remove(conn)
                self.state.notify_all()
            conn.close()

    def drop(self, conn: socket.socket) -> None:
        try:
            conn.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass  # it was closed from the other end already

    def send(self, data: bytes) -> int:
        """Send these bytes to every open connection. Says to how many."""
        with self.state:
            held = list(self.open)
        sent = 0
        for conn in held:
            try:
                conn.sendall(data)
                sent += 1
            except OSError:
                pass  # that connection went: the count says so
        return sent

    def show(self, number: int) -> bytes:
        """Send one picture as a part, and give the picture's bytes."""
        body = picture(number)
        self.send(part(body))
        return body

    def hang_up(self) -> None:
        """End the stream from the device's side."""
        with self.state:
            held = list(self.open)
        for conn in held:
            self.drop(conn)

    def wait_for(self, connections: int, accepted: int | None = None) -> bool:
        """Wait until this many connections are open, and this many were ever accepted. Nothing here sleeps."""
        with self.state:
            return self.state.wait_for(lambda: len(self.open) == connections and (accepted is None or self.accepted >= accepted), timeout=BOUND_S)
