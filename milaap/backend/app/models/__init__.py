"""Every model module in this package is imported here, so ``Base.metadata`` sees all tables.

Add a model by creating a module in this package; nothing else needs to change.
"""

import sys

from app.core.discovery import import_submodules

import_submodules(sys.modules[__name__])
