"""A bad example for AC-CN0.16 (ADR 0032): connections to addresses that are not this Mac's own."""
import http.client
import socket
import urllib.request

FEED = "https://updates.example.com/console.json"


def fetch():
    return urllib.request.urlopen(FEED).read()


def device(host):
    return http.client.HTTPConnection("192.168.1.20", 8100), socket.create_connection((host, 9100))
