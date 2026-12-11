# dynahack-snap

[![dynahack](https://snapcraft.io/dynahack/badge.svg)](https://snapcraft.io/dynahack)
[![dynahack](https://snapcraft.io/dynahack/trending.svg?name=0)](https://snapcraft.io/dynahack)

## DynaHack

A NetHack variant with randomized equipment, new items, new monsters, new maps, new challenges and an advanced ASCII interface.

This snap is a community-maintained unofficial build of [DynaHack](https://github.com/tung/DynaHack).

[![Get it from the Snap Store](https://snapcraft.io/static/images/badges/en/snap-store-black.svg)](https://snapcraft.io/dynahack)

## Install

Install on any [supported Linux](https://snapcraft.io/docs/installing-snapd) distribution:

```
snap install dynahack
```

## Source and installed validation

The recipe retains release `v0.6.0` and verifies that both its checkout and tag
resolve to `25aaf2ab6a27a9104864d22337d7117c7d261571`. A moved tag fails the build.
The installed snap records this revision in `usr/share/dynahack/upstream-revision`.

CI builds and reviews the snap on Ubuntu 24.04, installs those exact bytes with
strict confinement, and runs `python3 -O scripts/installed-test.py`. The test
requires Python's YAML, Pexpect and Pyte packages. It verifies metadata, upstream
identity and the artifact hash, and records the binary hash. It checks the running
AppArmor profile, terminal startup, a new game, one turn, saving, reopening and
clean exits. Rendered terminal
frames, raw terminal output and a JSON result are retained with the snap.

The test creates a unique directory within the test account's snap data and
passes it explicitly as both the game's user and variable-data directory. It
never selects existing user saves and removes only its own fixture. Use a
disposable, unprivileged account with the candidate snap installed. The account
needs passwordless `sudo sha256sum` access to snapd's stored snap file for the
read-only artifact comparison; gameplay never runs as root. A local guard
check is `python3 -O -m unittest discover -s scripts`.

This validates amd64 only. It does not promote a Store channel or establish ARM
runtime coverage.
