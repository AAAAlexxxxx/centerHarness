# Local Runtime Data Guide

This directory is a development placeholder for generated mirrors, workspaces, session state, and SQLite data. Its contents are runtime state, not source.

Future agents must not commit session databases, checked-out business repositories, generated Cordis patches, credentials, or conversation state. Tests should use temporary directories instead. Production deployments normally bind `/data` from the Linux host; cleanup must use the validated session lifecycle rather than broad recursive deletion.
