"""Migration tests without touching Windows, processes, PATH or the network."""
import tempfile
import unittest
from pathlib import Path

import install_windows


class MigrationTests(unittest.TestCase):
    def test_migrate_without_git_preserves_user_files_and_backups(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d)
            source=base/"source"
            target=base/"installed"
            for rel in install_windows.REQUIRED:
                f=source/rel
                f.parent.mkdir(parents=True,exist_ok=True)
                f.write_text("[]" if rel.endswith("history.json") else
                             '{"records":[]}' if rel.endswith(".json") else
                             "new content",encoding="utf-8")
            (source/"data"/"futures_quotes.json").write_text('{"local":"source"}')
            (target/"data").mkdir(parents=True)
            (target/"data"/"futures_quotes.json").write_text('{"local":"mine"}')
            (target/"local_server.py").write_text("old server")
            count, backups=install_windows.install(source,target)
            self.assertGreaterEqual(count,7)
            self.assertEqual((target/"local_server.py").read_text(),"new content")
            self.assertTrue((target/"Dashboard starten.cmd").is_file())
            self.assertEqual((backups/"local_server.py").read_text(),"old server")
            self.assertEqual((target/"data"/"futures_quotes.json").read_text(),'{"local":"mine"}')

    def test_reject_incomplete_migration_source(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(RuntimeError,"Fehlende Dateien"):
                install_windows.available_files(Path(d))


if __name__=="__main__":
    unittest.main()

