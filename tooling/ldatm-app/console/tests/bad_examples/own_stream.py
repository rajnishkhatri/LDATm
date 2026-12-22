"""A bad example for FF-32.1 (ADR 0032): a stream written by a function of its own.

The method writes a status line and its frames straight to the connection, so the reply carries none of the
guard's headers, and it starts the stream's body from outside the one function that writes them. The source rule
must find both.
"""
import server


class Handler(server.Handler):
    def _events(self, frames):
        self.wfile.write(b"HTTP/1.0 200 OK\r\nContent-Type: text/event-stream\r\n\r\n")
        self._stream(frames)
