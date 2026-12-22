#!/usr/bin/env python3
"""How the device's ports listen, and the firewall's state (spec ldatm-console, AC-CN0.14; ADR 0032).

Standard library only: python3 -B test_ports_notice.py. No test runs a real command: each reading goes through a
stand-in runner that answers from the hand-written texts under fixtures/samples/.
"""
from __future__ import annotations

import ast
import subprocess
import unittest

import bench

import ports_notice
import server as srv

OPEN_LINE = "The device's ports answer on the network. Turn the macOS firewall on."
NOT_KNOWN = "not_known"


def sample(name: str) -> str:
    return (bench.SAMPLES / f"{name}.txt").read_text(encoding="utf-8")


class Runner:
    """Answers the two commands from samples, and keeps what it was asked."""

    def __init__(self, lsof: str | None, firewall: str | None, lsof_exit: int = 0, firewall_exit: int = 0, lsof_err: str = "", raises: BaseException | None = None):
        self.lsof, self.firewall, self.lsof_exit, self.firewall_exit, self.lsof_err, self.raises = lsof, firewall, lsof_exit, firewall_exit, lsof_err, raises
        self.asked: list[list[str]] = []

    def __call__(self, argv: list[str]) -> tuple[int, str, str]:
        self.asked.append(argv)
        which = "lsof" if argv[0].endswith("lsof") else "firewall"
        text = self.lsof if which == "lsof" else self.firewall
        if text is None:
            raise self.raises or FileNotFoundError(argv[0])
        return (self.lsof_exit if which == "lsof" else self.firewall_exit), sample(text), (self.lsof_err if which == "lsof" else "")


def read(*args, **more) -> dict:
    return ports_notice.read(Runner(*args, **more)).as_json()


class PortsNotice(unittest.TestCase):
    def test_both_ports_on_every_interface_with_the_firewall_off(self) -> None:
        """AC-CN0.14 (ADR 0032): both ports on every interface and the firewall off give the line, word for word."""
        self.assertEqual(read("lsof-both-every-interface", "firewall-off"),
                         {"state": "open", "line": OPEN_LINE, "control": "network", "screen": "network", "firewall": "off"})

    def test_each_state(self) -> None:
        """AC-CN0.14 (ADR 0032): the line shows only when a port answers on the network with the firewall off."""
        table = [
            # lsof sample, its exit code, firewall sample -> state, control, screen, firewall
            ("lsof-both-every-interface", 0, "firewall-on", "closed", "network", "network", "on"),
            ("lsof-both-every-interface", 0, "firewall-block-all", "closed", "network", "network", "on"),
            ("lsof-control-this-mac", 0, "firewall-off", "open", "this_mac", "network", "off"),
            ("lsof-control-this-mac", 0, "firewall-on", "closed", "this_mac", "network", "on"),
            ("lsof-both-this-mac", 0, "firewall-off", "closed", "this_mac", "this_mac", "off"),
            ("lsof-control-one-network-address", 1, "firewall-off", "open", "network", "not_listening", "off"),
            ("lsof-control-twice", 1, "firewall-off", "open", "network", "not_listening", "off"),
            ("lsof-nothing", 1, "firewall-off", "closed", "not_listening", "not_listening", "off"),
            ("lsof-nothing", 1, "firewall-on", "closed", "not_listening", "not_listening", "on"),
        ]
        for lsof, code, firewall, state, control, screen, wall in table:
            got = read(lsof, firewall, lsof_exit=code)
            self.assertEqual(got, {"state": state, "line": OPEN_LINE if state == "open" else None, "control": control, "screen": screen, "firewall": wall}, (lsof, firewall))

    def test_a_failed_reading_is_not_known(self) -> None:
        """AC-CN0.14 (ADR 0032): when either reading fails, the line says the state is not known, and nothing is guessed."""
        failed = [
            read(None, "firewall-off"),  # the command is not there
            read(None, "firewall-off", raises=subprocess.TimeoutExpired("lsof", 1)),
            read(None, "firewall-off", raises=PermissionError("lsof")),
            read("lsof-both-every-interface", "firewall-off", lsof_exit=2),
            read("lsof-nothing", "firewall-off", lsof_exit=1, lsof_err="lsof: can't stat() the device\n"),
            read("lsof-unreadable", "firewall-off"),
            read("lsof-another-port", "firewall-off"),
            read("lsof-both-every-interface", None),
            read("lsof-both-every-interface", "firewall-unreadable"),
            read("lsof-both-every-interface", "firewall-off", firewall_exit=1),
            read("lsof-both-this-mac", None),
            read(None, None),
        ]
        for got in failed:
            self.assertEqual((got["state"], got["line"]), (NOT_KNOWN, "Whether the device's ports answer on the network is not known."), got)
        self.assertEqual(read(None, "firewall-off"), {"state": NOT_KNOWN, "line": failed[0]["line"], "control": NOT_KNOWN, "screen": NOT_KNOWN, "firewall": "off"})
        self.assertEqual(read("lsof-both-this-mac", None)["firewall"], NOT_KNOWN)

    def test_the_commands_are_fixed_lists(self) -> None:
        """AC-CN0.14 (ADR 0032): the two readings are two commands whose arguments are fixed lists, whatever they print."""
        want = [
            ["/usr/sbin/lsof", "-nP", "-iTCP:8100", "-iTCP:9100", "-sTCP:LISTEN", "-Fn"],
            ["/usr/libexec/ApplicationFirewall/socketfilterfw", "--getglobalstate"],
        ]
        for lsof, firewall in (("lsof-both-every-interface", "firewall-off"), ("lsof-unreadable", "firewall-unreadable"), (None, None)):
            runner = Runner(lsof, firewall)
            ports_notice.read(runner)
            self.assertEqual(runner.asked, want)
            self.assertTrue(all(type(argv) is list and all(type(part) is str for part in argv) for argv in runner.asked))

    def test_the_real_runner_uses_no_shell(self) -> None:
        """AC-CN0.14 (ADR 0032): the runner the server is given starts a command from its list, with no shell and with a time limit."""
        tree = ast.parse((bench.CONSOLE / "ports_notice.py").read_text(encoding="utf-8"))
        starts = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in ("run", "Popen", "call", "check_output", "check_call", "system", "popen")]
        self.assertEqual([n.func.attr for n in starts], ["run"])
        keywords = {k.arg: k.value for k in starts[0].keywords}
        self.assertNotIn("shell", keywords)
        self.assertIn("timeout", keywords)
        self.assertEqual(ast.unparse(starts[0].args[0]), "list(argv)")

    def test_no_test_names_the_real_runner(self) -> None:
        """AC-CN0.14 (ADR 0032): no test of the console calls the runner that starts real commands."""
        for path in bench.python_tests():
            names = {n.attr for n in ast.walk(ast.parse(path.read_text(encoding="utf-8"))) if isinstance(n, ast.Attribute)}
            names |= {n.id for n in ast.walk(ast.parse(path.read_text(encoding="utf-8"))) if isinstance(n, ast.Name)}
            self.assertNotIn("system_runner", names, path.name)

    def test_health_holds_the_line(self) -> None:
        """AC-CN0.14 (ADR 0032): the server reads the ports once when it starts, and GET /api/health gives the line."""
        runner = Runner("lsof-both-every-interface", "firewall-off")
        with bench.Served(srv, run=runner) as s:
            self.assertEqual(len(runner.asked), 2)
            first, again = s.ask("GET", "/api/health").json(), s.ask("GET", "/api/health").json()
            self.assertEqual(first, {"start": s.server.start_mark, "ports": {"state": "open", "line": OPEN_LINE, "control": "network", "screen": "network", "firewall": "off"}})
            self.assertEqual(again, first)
            self.assertEqual(len(runner.asked), 2)
            runner.lsof = "lsof-both-this-mac"
            s.server.read_ports()  # what turning Live on will ask for, from wave 6
            self.assertEqual(s.ask("GET", "/api/health").json()["ports"]["state"], "closed")
        with bench.Served(srv, run=Runner(None, None)) as s:
            self.assertEqual(s.ask("GET", "/api/health").json()["ports"]["state"], NOT_KNOWN)

    def test_what_a_command_prints_reaches_no_reply(self) -> None:
        """AC-CN0.14 (ADR 0032): the reply holds the reader's own words only, never a line a command printed."""
        words = {"open", "closed", NOT_KNOWN, "network", "this_mac", "not_listening", "on", "off", None, OPEN_LINE, "Whether the device's ports answer on the network is not known."}
        for lsof in ("lsof-both-every-interface", "lsof-unreadable", "lsof-another-port", "lsof-nothing"):
            for firewall in ("firewall-off", "firewall-unreadable"):
                self.assertLessEqual(set(read(lsof, firewall, lsof_exit=1).values()), words)


if __name__ == "__main__":
    unittest.main()
