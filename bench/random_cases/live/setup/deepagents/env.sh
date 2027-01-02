# every dry run goes through this: the fake server, and no real key (run.sh puts "not-a-key" in)
dry() { LIVE_FAKE=http://127.0.0.1:${PORT:-18437} nice -n 15 "$@"; }
