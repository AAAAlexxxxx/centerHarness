# Harness Distribution Overlay Guide

This directory is the company-owned overlay applied to the pinned upstream DeepSeek Harness distribution. It defines the immutable runtime Profile and the user-visible agent presets. Company Skills are maintained separately under `skills/` and copied into the same Runtime image.

Future agents must keep this layer declarative and small. Do not copy upstream packages here. Profile changes can affect sandboxing, approvals, Web binding, MCP composition, and preset discovery, so validate them with the built `dsh --profile ... config dump` flow and re-run the official Harness build when package compatibility changes.

Security-sensitive rows must be restated completely because Cordis patch operations replace a row's config. Never relax read-only sandbox, approval `never`, or the restricted preset composition without an explicit product decision and corresponding architecture/security documentation.
