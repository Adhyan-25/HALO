import gc
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import app


def open_connections():
    count = 0
    for obj in gc.get_objects():
        if isinstance(obj, sqlite3.Connection):
            try:
                obj.execute("SELECT 1")
                count += 1
            except sqlite3.ProgrammingError:  # closed; Python 3.11+ may not have freed the object yet
                pass
    return count


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.data = patch.object(app, "DATA", Path(self.folder.name))
        self.data.start()
        gc.collect()
        gc.disable()  # Python 3.11+ only frees unclosed connections in the cyclic GC; keep it from hiding a leak.

    def tearDown(self):
        gc.enable()
        self.data.stop()
        self.folder.cleanup()

    def test_connections_are_closed_after_each_use_and_writes_are_saved(self):
        before = open_connections()
        with app.database() as db:
            db.execute("CREATE TABLE runs(seq INTEGER PRIMARY KEY, payload TEXT NOT NULL)")
            db.execute("INSERT INTO runs(payload) VALUES (?)", ('{"id": "a"}',))
        self.assertEqual(app.recent(), [{"id": "a"}])
        self.assertEqual(open_connections(), before)


if __name__ == "__main__":
    unittest.main()
