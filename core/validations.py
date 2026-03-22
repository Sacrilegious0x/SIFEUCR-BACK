"""Backward-compatible alias for core.permissions.

This module used to hold permission/role helpers. It now re-exports from
`core.permissions` to avoid breaking older imports.
"""

from .permissions import *  # noqa: F403
