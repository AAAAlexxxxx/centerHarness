# Python Source Tree Guide

This is a standard `src`-layout Python package. Only importable application code belongs here. Packaging is controlled by root `pyproject.toml`.

Do not edit generated `dsh_code_locator.egg-info`; reinstalling the editable package regenerates it. Keep browser assets inside the package so both runtime and platform images receive them through normal Python packaging. New top-level packages require an explicit architectural reason and updated package/test documentation.
