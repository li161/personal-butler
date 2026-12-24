import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import store
from app.memory import MemoryService


class MemoryServiceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.db_path = root / "test.db"
        self.memory_path = root / "memory"
        self.db_patch = patch("app.store.DB_PATH", self.db_path)
        self.db_patch.start()
        store.init_db()
        self.service = MemoryService()
        self.service.root = self.memory_path
        self.memory_path.mkdir()

    def tearDown(self):
        self.db_patch.stop()
        self.temp.cleanup()

    def test_create_persists_markdown_and_sqlite_index(self):
        item = self.service.create(
            "偏好", "回答尽量简洁，优先给出可执行步骤。",
            category="preference", scope="global"
        )
        self.assertTrue((self.memory_path / "global" / "preference" / f"{item['id']}.md").is_file())
        self.assertEqual(self.service.list()[0]["title"], "偏好")

    def test_relevant_returns_matching_global_memory(self):
        self.service.create("回答风格", "用户偏好简洁、直接的技术解释。")
        results = self.service.relevant("请简洁解释技术架构")
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["title"], "回答风格")

    def test_invalid_path_components_are_rejected(self):
        with self.assertRaises(ValueError):
            self.service.create("bad", "content", category="../escape")


if __name__ == "__main__":
    unittest.main()
