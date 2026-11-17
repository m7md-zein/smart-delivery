import sys

if sys.version_info < (3, 9):          # المشروع متوصّى بـ Python 3.10+
    raise RuntimeError(
        "Smart Delivery needs Python 3.10 or newer (found %d.%d). "
        "Install a newer Python from https://www.python.org/downloads/" % sys.version_info[:2]
    )
