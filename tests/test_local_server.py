import os
from pathlib import Path
import socket
import tempfile
import unittest
from unittest.mock import patch

import app


class LocalServerTests(unittest.TestCase):
    @unittest.skipUnless(os.name == "nt", "Windows socket reuse regression")
    def test_another_server_cannot_share_relays_port(self):
        with tempfile.TemporaryDirectory() as data:
            with patch.object(app, "DATA", Path(data)), patch.object(app, "discover_local_model"):
                with app.create_server(0) as server, socket.socket() as other:
                    other.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                    with self.assertRaises(OSError):
                        other.bind(("127.0.0.1", server.server_port))


if __name__ == "__main__":
    unittest.main()
