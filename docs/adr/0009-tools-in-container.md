# 0009: Tools in a container instead of on the host

- Status: accepted
- Date: 2026-12-20

## Context

Work happens on a laptop where nothing should be installed. The tools should be identical for everyone who uses the repo, including CI.

## Options

- Install tools on the host (apt, uv, go install)
- Dev container for an IDE
- A tool image plus a script `tools/wz` that runs every command in a short-lived container

## Decision

Tool image (`tools/container/`) with a pinned base and fixed versions; `tools/wz <command>` builds it when needed and starts the container for that one command. sops and age are built from source, verified via the Go checksum database. For now the age key is a git-ignored file `.secrets/age-key.txt` in the repo folder (owner decision, 2026-12-20), mounted read-only, or passed in as the variable `SOPS_AGE_KEY`. An image never contains it.

`tools/wz` works in the Git repo of the current folder, so the private repo uses the same image and checks.

## Consequences

- The host only needs Docker.
- The first call builds the image (about a minute); after that the container starts in seconds. pre-commit environments live in a Docker volume.
- The ansible-lint hook of the project requires Python 3.14; it therefore runs as a local hook with the version from the image.
- CI can use the same image.
