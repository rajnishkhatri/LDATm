#!/usr/bin/env python3
"""Rules read from the console's source (spec ldatm-console, AC-CN0.13, AC-CN0.16, AC-CN5.34, AC-CN5.36; FF-32.1 of ADR 0032).

Standard library only: python3 -B test_source_rules.py. Each rule is a function that gives a list of problems. It is
run on the console's code, where the list must be empty, and on a committed bad example, where it must not be.
"""
from __future__ import annotations

import ast
import json
import pathlib
import re
import sys
import unittest

import bench

# The fitness functions of ADR 0032 that the waves built so far owe a test. A later wave adds its own.
BUILT = (
    "FF-32.1", "FF-32.2", "FF-32.3", "FF-32.4", "FF-32.5", "FF-32.6", "FF-32.7", "FF-32.8", "FF-32.9", "FF-32.10", "FF-32.11", "FF-32.12", "FF-32.13", "FF-32.16", "FF-32.17",
)
LOOPBACK = "127.0.0.1"
WAVE_3_MODULES = {"guard.py", "limits.py", "ports_notice.py", "project.py", "publish.py", "run_list.py", "screens.py", "server.py", "stage_state.py", "words.py"}
LISTEN_CALLS = {"bind", "listen", "create_server", "start_server", "start_unix_server"}
OUT_CALLS = {"create_connection", "HTTPConnection", "connect", "connect_ex"}
BANNED_CALLS = {"HTTPSConnection", "urlopen", "urlretrieve", "open_connection"}
BANNED_MODULES = {"urllib.request", "ftplib", "smtplib", "poplib", "imaplib", "telnetlib", "nntplib", "xmlrpc", "ssl"}
ADDRESS = re.compile(r"[a-z][a-z0-9+.-]*://(?!(?:127\.0\.0\.1|localhost)(?:[:/]|$))")
PAGE_IMPORT = re.compile(r"""(?:\bfrom\s*|\bimport\s*\(?\s*)(["'])([^"']+)\1""")
PAGE_TITLE = re.compile(r"""\btest\(\s*(["'`])(.+?)\1\s*,""")
VIEWER = "build_viewer"
# FF-32.5: what a call must not be named, in a module of the server. The second set are names a list or a string
# has too, so they count only as a call on `os`.
READ_MODES = {"r", "rb", "rt"}
READ_FLAGS = {"O_RDONLY", "O_NOFOLLOW", "O_CLOEXEC", "O_DIRECTORY"}
WRITE_CALLS = {"write_text", "write_bytes", "mkdir", "makedirs", "touch", "unlink", "rmdir", "removedirs", "rename", "renames", "rmtree", "symlink",
               "symlink_to", "hardlink_to", "chmod", "lchmod", "chown", "utime", "truncate", "ftruncate", "mkstemp", "mkdtemp", "NamedTemporaryFile",
               "TemporaryFile", "TemporaryDirectory"}
WRITE_CALLS_OF_OS = {"remove", "replace", "link"}
WRITE_MODULES = {"shutil", "tempfile", "shelve", "dbm", "sqlite3"}
# The two places a server module may write to: the connection's own file, and the log's line.
WRITE_TO = {("self", "wfile"), ("sys", "stderr")}


def tree_of(path: pathlib.Path) -> ast.Module:
    return ast.parse(path.read_text(encoding="utf-8"))


def call_name(node: ast.Call) -> str:
    return node.func.id if isinstance(node.func, ast.Name) else node.func.attr if isinstance(node.func, ast.Attribute) else ""


def scoped(tree: ast.Module) -> list[tuple[ast.AST, str]]:
    """Every node with the name of the function it is in ("" at module level)."""
    found: list[tuple[ast.AST, str]] = []

    def visit(node: ast.AST, scope: str) -> None:
        found.append((node, scope))
        inner = node.name if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) else scope
        for child in ast.iter_child_nodes(node):
            visit(child, inner)

    visit(tree, "")
    return found


def loopback_first(node: ast.Call) -> bool:
    """Whether a call's first argument is this Mac's own address, written out: "127.0.0.1" or a tuple that starts with it."""
    if not node.args:
        return False
    first = node.args[0].elts[0] if isinstance(node.args[0], ast.Tuple) and node.args[0].elts else node.args[0]
    return isinstance(first, ast.Constant) and first.value == LOOPBACK


def listening_problems(files: list[pathlib.Path]) -> list[str]:
    """FF-32.1: the console's code opens one listening socket, the server's, on 127.0.0.1."""
    problems, servers = [], []
    for path in files:
        for node in ast.walk(tree_of(path)):
            if not isinstance(node, ast.Call):
                continue
            name = call_name(node)
            if name in LISTEN_CALLS:
                problems.append(f"{path.name}:{node.lineno} calls {name}")
            elif name.endswith("Server"):
                servers.append(f"{path.name}:{node.lineno}")
                if not loopback_first(node):
                    problems.append(f"{path.name}:{node.lineno} makes a server that is not on {LOOPBACK}")
    if len(servers) != 1 or not servers[0].startswith("server.py:"):
        problems.append(f"the console's code makes a server in {len(servers)} places, not once in server.py: {servers}")
    return sorted(problems)


def outbound_problems(files: list[pathlib.Path]) -> list[str]:
    """AC-CN0.16: no outbound connection but to 127.0.0.1, and no address of another host in any text."""
    problems = []
    for path in files:
        for node in ast.walk(tree_of(path)):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                names = [alias.name for alias in node.names] if isinstance(node, ast.Import) else [node.module or ""]
                problems += [f"{path.name}:{node.lineno} imports {name}" for name in names if any(name == m or name.startswith(m + ".") for m in BANNED_MODULES)]
            elif isinstance(node, ast.Call) and call_name(node) in BANNED_CALLS:
                problems.append(f"{path.name}:{node.lineno} calls {call_name(node)}")
            elif isinstance(node, ast.Call) and call_name(node) in OUT_CALLS and not loopback_first(node):
                problems.append(f"{path.name}:{node.lineno} calls {call_name(node)} on an address that is not written as {LOOPBACK}")
            elif isinstance(node, ast.Constant) and isinstance(node.value, str) and ADDRESS.search(node.value):
                problems.append(f"{path.name}:{node.lineno} holds an address that is not this Mac's")
    return sorted(problems)


def import_problems(files: list[pathlib.Path], own: set[str]) -> list[str]:
    """AC-CN5.36: the server and its tests import the standard library, the console's own modules and the viewer."""
    allowed = set(sys.stdlib_module_names) | own | {VIEWER}
    problems = []
    for path in files:
        for node in ast.walk(tree_of(path)):
            names = [alias.name for alias in node.names] if isinstance(node, ast.Import) else [node.module or ""] if isinstance(node, ast.ImportFrom) and node.level == 0 else []
            problems += [f"{path.name}:{node.lineno} imports {name}" for name in names if name.split(".")[0] not in allowed]
    return sorted(problems)


def page_import_problems(files: list[pathlib.Path], inside: pathlib.Path, node_too: bool) -> list[str]:
    """AC-CN5.36: a page module imports only files of its own folder. A page test may also import Node's own modules."""
    problems = []
    for path in files:
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            for _, name in PAGE_IMPORT.findall(line.split("//", 1)[0] if line.lstrip().startswith("//") else line):
                if node_too and name.startswith("node:"):
                    continue
                target = (path.parent / name).resolve()
                if not name.startswith(("./", "../")) or inside.resolve() not in target.parents or not target.is_file():
                    problems.append(f"{path.name}:{number} imports {name}")
    return problems


def guard_first_problems(files: list[pathlib.Path]) -> list[str]:
    """FF-32.1: no route is answered before the guard. One function asks `admit`, then calls the route; one function writes a reply.

    A stream's frames are written by `_stream`, which only `_send` calls, after it wrote the status and the guard's headers.
    """
    problems, admits, handlers = [], [], []
    for path in files:
        for node, scope in scoped(tree_of(path)):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("do_"):
                problems.append(f"{path.name}:{node.lineno} defines {node.name}, a way to answer that is not the one behind the guard")
            if isinstance(node, ast.Attribute) and node.attr == "wfile" and scope not in ("_send", "_stream"):
                problems.append(f"{path.name}:{node.lineno} writes to the connection outside _send and _stream")
            if not isinstance(node, ast.Call):
                continue
            name = call_name(node)
            if name == "admit":
                admits.append((path.name, node.lineno, scope))
            elif name == "handler":
                handlers.append((path.name, node.lineno, scope))
            elif name in ("send_response", "send_response_only", "end_headers") and scope != "_send":
                problems.append(f"{path.name}:{node.lineno} writes a reply outside _send")
            elif name == "_stream" and scope != "_send":
                problems.append(f"{path.name}:{node.lineno} streams from {scope or 'module level'}, before the status and the guard's headers are written")
            elif name == "_send" and scope not in ("_serve", "send_error"):
                problems.append(f"{path.name}:{node.lineno} answers from {scope or 'module level'}, outside the guarded function")
    if len(admits) != 1 or admits[0][2] != "_serve":
        problems.append(f"admit is asked in {len(admits)} places, not once in _serve")
    for name, line, scope in handlers:
        if scope != "_serve" or not admits or line <= admits[0][1]:
            problems.append(f"{name}:{line} calls a route before the guard is asked")
    if not handlers:
        problems.append("no route is called")
    return sorted(problems)


def log_problems(files: list[pathlib.Path]) -> list[str]:
    """AC-CN0.13: the server writes its lines in one place, and nothing prints what a request or a run said."""
    problems = []
    for path in files:
        tree = tree_of(path)
        for node, scope in scoped(tree):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                names = [alias.name for alias in node.names] if isinstance(node, ast.Import) else [node.module or ""]
                problems += [f"{path.name}:{node.lineno} imports {name}" for name in names if name.split(".")[0] in ("logging", "traceback", "warnings", "pprint")]
            elif isinstance(node, ast.Call) and call_name(node) == "print" and scope != "main":
                problems.append(f"{path.name}:{node.lineno} prints outside main")
            elif isinstance(node, ast.Attribute) and node.attr in ("stderr", "stdout") and isinstance(node.value, ast.Name) and node.value.id == "sys" and scope not in ("main", "to_stderr"):
                problems.append(f"{path.name}:{node.lineno} writes to {node.attr} outside main and to_stderr")
        if path.name == "server.py":
            defined = {node.name for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)}
            problems += [f"server.py leaves {name} to the standard library, whose line holds a request's text" for name in ("log_message", "handle_error", "send_error") if name not in defined]
    return sorted(problems)


def open_problem(node: ast.Call) -> str | None:
    """What is wrong with one call that opens a file: a mode or a flag that is not for reading, or one not written out."""
    by_name = {keyword.arg: keyword.value for keyword in node.keywords}
    of_os = isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name) and node.func.value.id == "os"
    if of_os and call_name(node) == "open":
        flags = node.args[1] if len(node.args) > 1 else by_name.get("flags")
        names = {part.attr for part in ast.walk(flags) if isinstance(part, ast.Attribute)} if flags is not None else set()
        return None if names and names <= READ_FLAGS else "opens a file with flags that are not for reading only"
    # `open(path, mode)` and `os.fdopen(fd, mode)` take the mode second; `path.open(mode)` takes it first.
    at = 1 if isinstance(node.func, ast.Name) or of_os else 0
    mode = node.args[at] if len(node.args) > at else by_name.get("mode")
    if mode is None:
        return None
    if not isinstance(mode, ast.Constant):
        return "opens a file with a mode that is not written out"
    return None if mode.value in READ_MODES else f"opens a file with the mode {mode.value!r}"


def write_problems(files: list[pathlib.Path]) -> list[str]:
    """FF-32.5: a module of the server holds no call that makes, changes, moves or deletes a file.

    The rule reads names, so it is wider than "under the runs root": it allows no such call at all. The server
    writes to a connection and to its log's line, and to nothing else.
    """
    problems = []
    for path in files:
        for node in ast.walk(tree_of(path)):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                names = [alias.name for alias in node.names] if isinstance(node, ast.Import) else [node.module or ""]
                problems += [f"{path.name}:{node.lineno} imports {name}" for name in names if name.split(".")[0] in WRITE_MODULES]
            if not isinstance(node, ast.Call):
                continue
            name = call_name(node)
            on = node.func.value if isinstance(node.func, ast.Attribute) else None
            if name in ("open", "fdopen"):
                problem = open_problem(node)
                problems += [f"{path.name}:{node.lineno} {problem}"] if problem else []
            elif name in WRITE_CALLS or (name in WRITE_CALLS_OF_OS and isinstance(on, ast.Name) and on.id == "os"):
                problems.append(f"{path.name}:{node.lineno} calls {name}")
            elif name in ("write", "writelines"):
                to = (on.value.id, on.attr) if isinstance(on, ast.Attribute) and isinstance(on.value, ast.Name) else None
                if to not in WRITE_TO:
                    problems.append(f"{path.name}:{node.lineno} calls {name} on what is neither the connection nor the log's line")
    return sorted(problems)


def python_titles() -> list[str]:
    def each(suite: unittest.TestSuite):
        for item in suite:
            if isinstance(item, unittest.TestSuite):
                yield from each(item)
            else:
                yield item

    suite = unittest.TestLoader().discover(str(bench.TESTS), pattern="test_*.py", top_level_dir=str(bench.TESTS))
    return [test.shortDescription() or test.id() for test in each(suite)]


def page_titles() -> list[str]:
    return [title for path in bench.page_tests() for _, title in PAGE_TITLE.findall(path.read_text(encoding="utf-8"))]


def title_problems(titles: list[str], built: tuple[str, ...]) -> list[str]:
    """AC-CN5.34: a fitness function's test names its id and ADR 0032, and each one has a test on a bad example."""
    problems = [f"{title!r} names a fitness function and not {bench.ADR}" for title in titles if "FF-32." in title and bench.ADR not in title]
    for ff in built:
        mine = [title for title in titles if re.search(rf"{re.escape(ff)}(?!\d)", title)]
        if not mine:
            problems.append(f"{ff} has no test")
        elif not any("bad example" in title for title in mine):
            problems.append(f"{ff} has no test on a bad example")
    return problems


def own_modules() -> set[str]:
    return {p.stem for p in bench.console_code()} | {p.stem for p in bench.python_tests()}


class SourceRules(unittest.TestCase):
    def test_one_listening_socket(self) -> None:
        """FF-32.1 (ADR 0032): the console's code opens one listening socket, in server.py, on 127.0.0.1 (AC-CN0.9, AC-CN0.16)."""
        self.assertEqual(listening_problems(bench.console_code()), [])

    def test_one_listening_socket_bad_example(self) -> None:
        """FF-32.1 (ADR 0032): the socket rule fails on its bad example, a second socket and one on every interface."""
        self.assertEqual(listening_problems([bench.CONSOLE / "server.py", bench.BAD / "second_socket.py"]), [
            "second_socket.py:12 calls bind",
            "second_socket.py:13 calls listen",
            "second_socket.py:7 makes a server that is not on 127.0.0.1",
            "the console's code makes a server in 2 places, not once in server.py: ['server.py:%d', 'second_socket.py:7']" % self.server_line(),
        ])

    def server_line(self) -> int:
        return next(n.lineno for n in ast.walk(tree_of(bench.CONSOLE / "server.py")) if isinstance(n, ast.Call) and call_name(n).endswith("Server"))

    def test_every_route_after_the_guard(self) -> None:
        """FF-32.1 (ADR 0032): in the server's source, one function asks the guard and then calls the route, and no other answers."""
        self.assertEqual(guard_first_problems(bench.server_code()), [])

    def test_every_route_after_the_guard_bad_example(self) -> None:
        """FF-32.1 (ADR 0032): the guard-first rule fails on its bad example, a handler with a method of its own."""
        self.assertEqual(guard_first_problems([bench.CONSOLE / "server.py", bench.BAD / "bypass_server.py"]), [
            "bypass_server.py:10 defines do_GET, a way to answer that is not the one behind the guard",
            "bypass_server.py:12 answers from do_GET, outside the guarded function",
        ])

    def test_the_stream_writer_bad_example(self) -> None:
        """FF-32.1 (ADR 0032): the guard-first rule fails on its bad example of a stream, one written by a function of its own."""
        self.assertEqual(guard_first_problems([bench.CONSOLE / "server.py", bench.BAD / "own_stream.py"]), [
            "own_stream.py:12 writes to the connection outside _send and _stream",
            "own_stream.py:13 streams from _events, before the status and the guard's headers are written",
        ])

    def test_no_outbound_address(self) -> None:
        """AC-CN0.16 (ADR 0032): the console's code connects to 127.0.0.1 only and holds no other host's address."""
        self.assertEqual(outbound_problems(bench.console_code()), [])

    def test_no_outbound_address_bad_example(self) -> None:
        """AC-CN0.16 (ADR 0032): the outbound rule fails on its bad example."""
        self.assertEqual(outbound_problems([bench.BAD / "outbound.py"]), [
            "outbound.py:10 calls urlopen",
            "outbound.py:14 calls HTTPConnection on an address that is not written as 127.0.0.1",
            "outbound.py:14 calls create_connection on an address that is not written as 127.0.0.1",
            "outbound.py:4 imports urllib.request",
            "outbound.py:6 holds an address that is not this Mac's",
        ])

    def test_imports(self) -> None:
        """AC-CN5.36 (ADR 0032): the server and its tests import the standard library, their own modules and the viewer only."""
        self.assertEqual(import_problems(bench.console_code() + bench.python_tests(), own_modules()), [])

    def test_imports_bad_example(self) -> None:
        """AC-CN5.36 (ADR 0032): the import rule fails on its bad example: two packages and a helper not yet allowed."""
        self.assertEqual(import_problems([bench.BAD / "outside_import.py"], own_modules()), [
            "outside_import.py:4 imports requests", "outside_import.py:5 imports yaml", "outside_import.py:7 imports author_forms",
        ])

    def test_page_imports(self) -> None:
        """AC-CN5.36 (ADR 0032): the page's modules import nothing from outside their own folder."""
        self.assertEqual(page_import_problems(bench.page_code(), bench.STATIC, node_too=False), [])
        self.assertEqual(page_import_problems(bench.page_tests(), bench.CONSOLE, node_too=True), [])

    def test_page_imports_bad_example(self) -> None:
        """AC-CN5.36 (ADR 0032): the page import rule fails on its bad example: an outside address, a package, the app's source, a file that isn't there."""
        self.assertEqual(page_import_problems([bench.BAD / "outside_import.mjs"], bench.BAD, node_too=False), [
            "outside_import.mjs:2 imports https://cdn.example.com/preact.mjs", "outside_import.mjs:3 imports htm",
            "outside_import.mjs:4 imports ../../src/wire/events.js", "outside_import.mjs:5 imports ./limits.mjs", "outside_import.mjs:7 imports ./no-such-module.mjs",
        ])

    def test_no_write_call(self) -> None:
        """FF-32.5 (ADR 0032): the server's modules hold no call that opens a file for writing, and none that makes, moves, changes or deletes one (AC-CN1.4, AC-CN5.29)."""
        # The modules read are the server's ten of wave 3, or more. The count was held against BUILT's length, which wave 4's seven ids outgrew.
        self.assertGreaterEqual(len(bench.server_code()), len(WAVE_3_MODULES))
        self.assertLessEqual(WAVE_3_MODULES, {path.name for path in bench.server_code()})
        self.assertEqual(write_problems(bench.server_code()), [])

    def test_no_write_call_bad_example(self) -> None:
        """FF-32.5 (ADR 0032): the write rule fails on its bad example, and lets that file's reads through."""
        self.assertEqual(write_problems([bench.BAD / "writes.py"]), [
            "writes.py:10 calls write on what is neither the connection nor the log's line",
            "writes.py:11 opens a file with a mode that is not written out",
            "writes.py:12 calls writelines on what is neither the connection nor the log's line",
            "writes.py:13 calls touch",
            "writes.py:14 calls mkdir",
            "writes.py:15 calls write_text",
            "writes.py:16 opens a file with flags that are not for reading only",
            "writes.py:18 calls replace",
            "writes.py:19 calls remove",
            "writes.py:20 calls unlink",
            "writes.py:21 calls rmtree",
            "writes.py:22 opens a file with the mode 'a'",
            "writes.py:23 calls write on what is neither the connection nor the log's line",
            "writes.py:24 calls NamedTemporaryFile",
            "writes.py:25 calls write on what is neither the connection nor the log's line",
            "writes.py:26 calls utime",
            "writes.py:4 imports shutil",
            "writes.py:5 imports tempfile",
            "writes.py:9 opens a file with the mode 'w'",
        ])

    def test_log_lines(self) -> None:
        """AC-CN0.13 (ADR 0032): the server's modules write their lines in one place and print nothing a request or a run said."""
        self.assertEqual(log_problems(bench.server_code()), [])

    def test_log_lines_bad_example(self) -> None:
        """AC-CN0.13 (ADR 0032): the log rule fails on its bad example."""
        self.assertEqual(log_problems([bench.BAD / "chatty.py"]), [
            "chatty.py:14 writes to stderr outside main and to_stderr", "chatty.py:2 imports logging", "chatty.py:4 imports traceback", "chatty.py:8 prints outside main",
        ])

    def test_titles(self) -> None:
        """AC-CN5.34 (ADR 0032): every fitness function's test names its id and ADR 0032, and each built one has a test on a bad example."""
        titles = python_titles() + page_titles()
        self.assertGreater(len(titles), len(BUILT))
        self.assertEqual(title_problems(titles, BUILT), [])

    def test_titles_bad_example(self) -> None:
        """AC-CN5.34 (ADR 0032): the title rule fails on its bad example."""
        titles = json.loads((bench.BAD / "titles.json").read_text(encoding="utf-8"))["titles"]
        # The bad example was written for the four functions wave 1 built; a later wave's additions to BUILT don't change it.
        self.assertEqual(title_problems(titles, ("FF-32.1", "FF-32.2", "FF-32.3", "FF-32.17")), [
            "'FF-32.1: every route answers 403 to a foreign Host name' names a fitness function and not ADR 0032",
            "FF-32.2 has no test on a bad example",
            "FF-32.3 has no test",
        ])

    def test_every_bad_example_is_used(self) -> None:
        """AC-CN5.34 (ADR 0032): each committed bad example is named by a test, so none is left unchecked."""
        tests = " ".join(path.read_text(encoding="utf-8") for path in bench.python_tests())
        for path in sorted(bench.BAD.iterdir()):
            self.assertIn(path.stem, tests, path.name)


if __name__ == "__main__":
    unittest.main()
