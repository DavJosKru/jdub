"""The standards pages: the apps table and the FedRAMP page, written from the data files in docs/data.

One source feeds the guides and the site. `data` loads the files, `check` finds what is wrong in them, `render_apps` and `render_standards` write
the two pages, and `pages` says whether the pages in docs are what the data makes. Standard library only, like the rest of JDUB.
"""
