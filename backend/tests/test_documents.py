import tempfile
import unittest
from pathlib import Path

from app.documents import LocalMarkdownProvider


class LocalMarkdownProviderTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.provider = LocalMarkdownProvider(self.root)

    def tearDown(self):
        self.temp.cleanup()

    def test_create_list_search_and_read(self):
        created = self.provider.create_document("notes/hello.md", "# Hello\nAgent memory")
        self.assertEqual(created["content"], "# Hello\nAgent memory")
        self.assertEqual(self.provider.read_document("notes/hello.md")["content"], created["content"])
        self.assertEqual(self.provider.list_documents()[0]["path"], "notes/hello.md")
        self.assertEqual(self.provider.search_documents("memory")[0]["path"], "notes/hello.md")

    def test_refuses_overwrite(self):
        self.provider.create_document("same.md", "first")
        with self.assertRaises(FileExistsError):
            self.provider.create_document("same.md", "second")
        self.assertEqual(self.provider.read_document("same.md")["content"], "first")

    def test_rejects_traversal_and_non_markdown(self):
        for path in ("../outside.md", "/tmp/outside.md", "notes\\escape.md", "secret.txt"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.provider.create_document(path, "nope")

    def test_rejects_symlink_escape(self):
        outside = self.root.parent / (self.root.name + "-outside")
        outside.mkdir(exist_ok=True)
        link = self.root / "escape"
        try:
            link.symlink_to(outside, target_is_directory=True)
            with self.assertRaises(ValueError):
                self.provider.create_document("escape/pwned.md", "nope")
        finally:
            link.unlink(missing_ok=True)
            outside.rmdir()


if __name__ == "__main__":
    unittest.main()
