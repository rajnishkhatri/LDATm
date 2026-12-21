"""A bad example for FF-32.1 (ADR 0032): a route answered before the guard is asked.

The handler answers one path by a method of its own, so a request for it never reaches `admit`. The every-route
check must fail on a server built with it, and the source rule must find the method.
"""
import server


class Handler(server.Handler):
    def do_GET(self):
        if self.path == "/api/health":
            return self._send("health", server.health(self.server, None, {}))
        return self._serve()


def make_server(*, port, **parts):
    parts = {"routes": server.ROUTES, "static_dir": server.STATIC, **parts}
    return server.ConsoleServer(("127.0.0.1", port), Handler, **parts)
