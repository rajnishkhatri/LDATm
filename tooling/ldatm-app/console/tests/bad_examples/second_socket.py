"""A bad example for FF-32.1 (ADR 0032): a second listening socket, and one open to every interface."""
import http.server
import socket


def serve_everyone(handler):
    return http.server.HTTPServer(("0.0.0.0", 8080), handler)


def listen_by_hand(port):
    sock = socket.socket()
    sock.bind(("127.0.0.1", port))
    sock.listen()
    return sock
