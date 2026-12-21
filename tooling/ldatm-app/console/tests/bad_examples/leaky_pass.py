"""A bad example for FF-32.16 (ADR 0032): a pass-through that keeps what it passes on, and keeps the device's connection.

It saves each picture it gets to a file before passing it on, and it never ends the feed when its last viewer
leaves. The pass-through check must find both: the files written, and the stand-in's connection still open. The
file is the system's empty device, so nothing is kept on this Mac even by the bad example.
"""
import os

import device_view


class Feed(device_view.Feed):
    def after(self, seen, wait_s):
        picture, count = super().after(seen, wait_s)
        if picture is not None and count > self.saved:
            self.saved = count
            with open(os.devnull, "wb") as kept:
                kept.write(picture)
        return picture, count


class Live(device_view.Live):
    def join(self, port):
        feed = self.feeds.get(port)
        if feed is None:
            opened = device_view.open_stream(port, self.wait_s)
            if isinstance(opened, str):
                return opened
            feed = self.feeds[port] = Feed(port, *opened)
            feed.saved = 0
        self.viewers += 1
        feed.viewers += 1
        return feed

    def leave(self, feed):
        self.viewers -= 1
        feed.viewers -= 1
