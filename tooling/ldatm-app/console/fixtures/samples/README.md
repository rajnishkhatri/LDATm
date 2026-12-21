# Sample command outputs

Hand-written, for `tests/test_ports_notice.py`. None was copied from a real command on any machine: no test runs
`lsof` or the firewall tool, and the console's tests hand these texts to the reader through a stand-in runner.

- `lsof-*.txt`: what `lsof -nP -iTCP:8100 -iTCP:9100 -sTCP:LISTEN -Fn` prints, in its field form: a `p` line for a
  process, an `f` line for an open file, and an `n` line with the address and port the socket listens on.
- `firewall-*.txt`: what `socketfilterfw --getglobalstate` prints.

Whether the real commands print exactly this on the owner's Mac is not proven here. A text the reader can't read gives
"not known", never a guess.
