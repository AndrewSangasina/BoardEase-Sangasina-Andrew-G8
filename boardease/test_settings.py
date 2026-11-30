import os

from .settings import *

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": os.environ.get("BOARDEASE_TEST_DATABASE", ":memory:"),
    }
}
