# Bundled Skill Examples Guide

This directory contains reviewed company Skills copied into `/opt/session-skills` when the immutable Runtime image is built. Each direct child must have a valid `SKILL.md` and should contain only information and supporting files that are safe to expose read-only in every Mode that enables it.

Treat Skills as instructions, not a permission system. A Skill must not ask the agent to bypass View restrictions, reveal secrets, execute arbitrary commands, perform writes, or contact unapproved systems. Register new Skills in an administrator-owned Mode Bundle, rebuild the Runtime image, and publish a new immutable tag before it becomes available.
