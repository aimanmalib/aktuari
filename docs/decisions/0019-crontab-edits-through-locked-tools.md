# 0019 — Crontab edits through the host's locked tools

Status: accepted · 2026-11-27 · amends 0011

## Context

`deploy/cron.sh` replaced its two `# aktuari-cron` lines with `crontab -l | grep -vF "$mark" | crontab -`. That
pattern has two failure modes. If `crontab -l` fails for any reason other than "no crontab", the pipe still ends in
`crontab -` and installs an empty crontab: every scheduled job of the host user is gone. If two scripts edit the
crontab at the same time, each installs its own copy and the other's lines are lost. The host already runs other
projects' jobs from the same crontab, so both are real.

The host provides two small tools that edit the crontab under one shared lock, back up the original before each
write and read it back afterwards:

- `cron-buang-tag <tag>` removes the lines that contain the tag;
- `cron-tambah-baris <tag> <line>…` appends lines (each must contain the tag), and does nothing if the tag is present.

Both exit 0 when the crontab changed, 3 when nothing had to change, 2 when they refused (unreadable crontab, lock held
too long, result not as expected; the crontab is left alone) and 64 on misuse. `CRON_FAIL` points them at a plain file
instead of the crontab; tests use it.

## Decision

- `install` compares the tagged lines in the crontab with `cron.sh show`. Equal: no write at all. Different: `cron-buang-tag`
  then `cron-tambah-baris` with the lines of `show`. It prints the tagged lines afterwards, as before.
- `remove` is `cron-buang-tag`; with no tagged lines it exits 0 (tool exit 3).
- Exit 0 and 3 are success; any other exit code stops the script with that code and a message on stderr. It is never
  silenced. The tools' own messages go to stderr, so `install` still prints only the cron lines on stdout.
- The tools' folder is `AKTUARI_CRON_TOOLS` in `deploy/hos.env`, like every other host value, so the tracked files
  name no host path. Without it `install` and `remove` exit 2 before reading anything; `show` does not need it.
- The cron lines themselves (`entries`) are unchanged character for character, so a host whose crontab already holds
  them sees no write on the next `install`.
- `tests/test_deploy.py` `CronEditTest` runs `install`/`remove` on a fake crontab file with a `crontab` command that
  fails and records its calls. `AKTUARI_TEST_CRON_TOOLS` selects the real tools; without it the test uses small
  stand-ins that follow the same exit-code contract, so it runs anywhere. A guard in `setUp` fails every case while
  `cron.sh` still pipes into `crontab -`, so the old code is never run against a crontab.

## Consequences

- A failed crontab read stops `install` with exit 2 instead of erasing the crontab, and concurrent editors wait on
  the shared lock instead of overwriting each other.
- Every write leaves a copy of the previous crontab in the tools' backup folder.
- A host without the tools cannot run `install`/`remove` until it sets `AKTUARI_CRON_TOOLS`.

## Undo

`git revert` the commit that adds this record: `cron.sh` goes back to the pipe. The `AKTUARI_CRON_TOOLS` line in
`deploy/hos.env` can stay; the old code does not read it.
