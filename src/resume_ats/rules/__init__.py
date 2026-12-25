"""The rule catalogue (spec §7). Importing this package registers every rule in catalogue order."""
from .base import RULES, Ctx, Result, run_rules  # noqa: F401
from . import parseability, quality, jdrules  # noqa: F401,E402
