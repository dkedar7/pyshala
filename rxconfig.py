import os

import reflex as rx
from reflex.plugins.sitemap import SitemapPlugin

config = rx.Config(
    app_name="pyshala",
    app_module_import="pyshala.pyshala",
    disable_plugins=[SitemapPlugin],
    # `pyshala --api-url` sets this so browsers on other machines can reach the backend.
    **({"api_url": os.environ["PYSHALA_API_URL"]} if os.environ.get("PYSHALA_API_URL") else {}),
)
