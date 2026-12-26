"""从仓库外的临时项目调用公开命令，验证索引、迁移和引用检查。"""
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest

import yaml

FIXTURE = runpy.run_path(str(Path(__file__).with_name("fixture.py")))
SOURCE = FIXTURE["SOURCE"]


class SpecTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.project = Path(temp.name) / "shop"
        FIXTURE["build"](self.project, 6)
        self.root = self.project / "docs"
        self.order = self.root / "designs/orders/export.md"

    def cli(self, *args, code=0):
        result = subprocess.run(
            [sys.executable, "-I", str(SOURCE / "tools/spec.py"), "--root", "docs", *args],
            cwd=self.project, text=True, capture_output=True)
        self.assertEqual(result.returncode, code, result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        return result.stdout + result.stderr

    def test_growth(self):
        self.project = self.project.with_name("large")
        FIXTURE["build"](self.project, 500)
        self.root = self.project / "docs"
        self.order = self.root / "designs/orders/export.md"
        self.cli("index")
        pages = self.root / "catalog"
        untouched = pages / "domain-products.md"
        stamp = untouched.stat().st_mtime_ns
        self.assertIn("变化 0 页", self.cli("index"))
        original = self.order.read_text()
        for n in range(20):
            self.order.write_text(original.replace("title: 导出", f"title: 导出更新 {n}"))
            if n == 0:
                self.cli("check", code=1)
            self.cli("index")
        self.assertEqual(stamp, untouched.stat().st_mtime_ns)
        self.assertIn("导出更新 19", (pages / "domain-orders.md").read_text())
        self.assertIn("500 份规格", self.cli("check", "--require-index"))
        self.assertEqual(len(self.cli("list", "--status", "all").splitlines()), 500)
        self.assertNotIn("orders-old", self.cli("list", "--domain", "orders"))
        self.assertIn("历史 1 份", self.cli("status"))
        self.assertIn("orders-export", self.cli("stale", "--verified"))

    def test_dependencies(self):
        usage = self.root / "designs/orders/report.md"
        usage.write_text(self.order.read_text().replace("orders-export", "orders-report")
                         .replace("auth-tenant", "orders-export").replace("code_refs: [orders.py]", ""))
        result = self.cli("impact", "auth-tenant")
        self.assertIn("orders-report", result)
        self.assertIn("handoffs/orders.md", result)
        self.assertNotIn("products-export", result)
        self.assertIn("orders-report", self.cli("impact", "--file", "orders.py"))
        self.assertIn("orders-report 关联路径变更", self.cli("check", "--changed", "orders.py"))
        self.order.write_text(self.order.read_text().replace("auth-tenant", "orders-old"))
        self.assertIn("依赖已退出", self.cli("check", code=1))

    def test_invalid(self):
        original = self.order.read_text()
        for old, new, hint in [
            ("orders-export", "products-export", "重复 ID"),
            ("auth-tenant", "missing", "无效 depends_on"),
            ("status: active", "status: superseded\nreplaced_by: [orders-old]", "循环"),
            ("status: active", "status: active\nstatus: draft", "重复键"),
            ("orders.py]", "../other]", "路径越界"),
            ("+09:00", "", "时区"),
            ("orders-export", "../outside", "无效 id"),
        ]:
            with self.subTest(new=new):
                self.order.write_text(original.replace(old, new))
                self.assertIn(hint, self.cli("check", code=1))
        self.order.write_text(original)
        plans = self.root / "plans"
        plans.mkdir()
        (plans / "export.md").write_text("---\nspec_ids: [orders-old]\n---\n")
        self.assertIn("已退出", self.cli("index", code=1))
        self.assertFalse((self.root / "catalog").exists())

    def test_legacy_and_manual(self):
        old = self.root / "designs/旧资料 file.md"
        old.write_text("# 原文\n")
        self.cli("check", "--require-index", code=1)
        self.cli("index")
        self.assertEqual(old.read_text(), "# 原文\n")
        self.assertIn("%20", (self.root / "catalog/domain-unclassified.md").read_text())
        self.assertIn("旧格式", self.cli("check", "--strict", code=1))
        old.unlink()
        self.cli("index")
        self.assertFalse((self.root / "catalog/domain-unclassified.md").exists())
        manual = self.root / "catalog/index.md"
        manual.write_text("# 手写索引")
        self.cli("index", code=1)
        self.assertEqual(manual.read_text(), "# 手写索引")

    def test_workflow_and_paths(self):
        other = self.root / "handoffs/products.md"
        original = other.read_text()
        other.write_text(original.replace("work_id: products", "work_id: orders"))
        self.assertIn("重复 work_id", self.cli("check", code=1))
        other.write_text(original)
        (self.root / "designs/link").symlink_to(self.project, target_is_directory=True)
        self.cli("index", code=1)
        self.assertFalse((self.root / "catalog").exists())

    def test_template_headers(self):
        for path in (self.project / "skills").glob("*/assets/*.template.md"):
            meta = yaml.safe_load(path.read_text().split("---", 2)[1])
            self.assertEqual(meta["spec_schema_version"], 1)
            self.assertTrue(meta["created_at"] and meta["updated_at"])
        for path in (self.project / "skills").glob("*/SKILL.md"):
            self.assertEqual(yaml.safe_load(path.read_text().split("---", 2)[1])["name"], path.parent.name)


if __name__ == "__main__":
    unittest.main()
