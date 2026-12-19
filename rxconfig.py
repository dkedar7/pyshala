import reflex as rx
from reflex.plugins.sitemap import SitemapPlugin

config = rx.Config(
    app_name="pyshala",
    app_module_import="pyshala.pyshala",
    disable_plugins=[SitemapPlugin],
)
