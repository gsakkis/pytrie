import importlib.metadata

project = "PyTrie"
author = "George Sakkis"
copyright = "2009-%Y, George Sakkis"
release = importlib.metadata.version("PyTrie")
extensions = ["sphinx.ext.autodoc", "sphinx.ext.intersphinx"]
intersphinx_mapping = {"python": ("https://docs.python.org/3", None)}
html_theme = "nature"
