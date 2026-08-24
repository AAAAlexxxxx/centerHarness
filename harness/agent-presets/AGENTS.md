# Agent Preset Collection Guide

Each direct child is one administrator-owned Harness agent preset. A runtime image may expose one or more modes, but every catalog `agent_preset` must correspond to an included preset directory.

Keep preset IDs stable. New modes require a preset, catalog entry, UI coverage, security review, and tests. This platform currently rejects writable modes, so do not add coding/editing presets under a misleading View label.
