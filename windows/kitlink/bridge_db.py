# SPDX-License-Identifier: GPL-3.0-only
import sqlite3
from contextlib import contextmanager


@contextmanager
def open_db(path, timeout=10):
    db = sqlite3.connect(path, timeout=timeout)
    try:
        with db:
            yield db
    finally:
        db.close()
