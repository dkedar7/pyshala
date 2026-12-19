"""PyShala - A self-hosted interactive Python training platform."""

from importlib.metadata import PackageNotFoundError, version

from .app import PyShala, create_app

try:
    __version__ = version("pyshala")
except PackageNotFoundError:  # running from a source tree without install
    __version__ = "0.0.0"

__all__ = ["PyShala", "create_app", "__version__"]
