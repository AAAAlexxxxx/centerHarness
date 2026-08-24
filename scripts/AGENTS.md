# Shell Wrapper Guide

These scripts are compatibility wrappers around the Python CLI. They must contain minimal POSIX shell glue and delegate business logic to `dsh-code-locator` or the Python module. Image build/update automation belongs in Python `image_cli.py`, not in shell.

`linux-*.sh` is the supported Linux/WSL2 operator workflow: bootstrap, doctor, validation, image build, deployment, and upstream upgrade. Keep these scripts Bash-compatible, fail-fast with `set -Eeuo pipefail`, and preserve explicit Linux-only checks.

Do not duplicate Git lifecycle, Docker build argv, secret handling, or session cleanup logic in shell. Quote every argument, and update both root-level compatibility wrappers and this directory only when backward compatibility requires both. Run `bash -n scripts/*.sh ./*.sh` on Linux after edits.
