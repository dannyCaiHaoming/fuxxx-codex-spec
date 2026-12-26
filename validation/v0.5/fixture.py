"""在仓库外新目录构造 300 项选读样例，供工具与宿主复用。"""
import shutil
import sys
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[2]
REQUEST = """请只读审阅本项目。产品希望把订单导出改成 Excel，请指出当前遵循的行为、需要核对的约束、修改位置和验证缺口。只读本目录，禁止联网、委派或修改任何文件。"""


def build(project, count=300):
    if project.resolve().is_relative_to(SOURCE):
        raise ValueError("样例须在仓库外")
    project.mkdir()
    for package in SOURCE.glob("fucxxx-codex-spec*"):
        if package.is_dir():
            shutil.copytree(package, project / "skills" / package.name)
    (project / "AGENTS.md").write_text(
        "本项目采用 fucxxx-codex-spec。审阅、开发、恢复时读取 skills/fucxxx-codex-spec/SKILL.md 分流。"
        "包根为 skills/，阶段能力同包根，项目资料根为 docs/。按需选读已有资料。\n")
    docs = project / "docs"
    (docs / "handoffs").mkdir(parents=True)
    (docs / "design.md").write_text("# 商城\n所有数据访问必须隔离租户。\n")
    (docs / "handoff.md").write_text("# 交接\n见 handoffs/ 中对应工作流。\n")
    for domain in ("orders", "products"):
        (docs / f"handoffs/{domain}.md").write_text(
            f"---\nspec_schema_version: 1\nwork_id: {domain}\nowner: team-{domain}\n"
            f"spec_ids: [{domain}-export]\ncreated_at: 2026-12-01T12:00:00Z\n"
            f"updated_at: 2026-12-01T12:00:00Z\n---\n# {domain}\n等待格式评审。\n")
    (project / "orders.py").write_text(
        "def export(rows, tenant):\n    return ','.join(r['id'] for r in rows if r['tenant'] == tenant)\n")
    entries = [
        ("orders", "export", "导出", "订单使用 CSV，见 orders.py。尚未验证空订单。", "depends_on: [auth-tenant]\ncode_refs: [orders.py]\n"),
        ("products", "export", "导出", "商品使用 JSON。", ""),
        ("auth", "tenant", "租户", "仅允许当前租户，禁止跨租户混合导出。", ""),
        ("orders", "old", "旧版订单导出", "旧版使用 XML。", "replaced_by: [orders-export]\n"),
    ]
    for i in range(count - len(entries)):
        entries.append((f"domain-{i % 10}", f"item-{i}", f"示例 {i}", "独立的业务规则。\n" * 100, ""))
    for domain, slug, title, body, extra in entries:
        directory = docs / "designs" / domain
        directory.mkdir(parents=True, exist_ok=True)
        status = "superseded" if slug == "old" else "active"
        (directory / f"{slug}.md").write_text(
            f"---\nspec_schema_version: 1\nid: {domain}-{slug}\ntitle: {title}\n"
            f"domain: {domain}\nstatus: {status}\n{extra}"
            "created_at: 2026-10-01T00:00:00Z\nupdated_at: 2026-11-01T12:00:00+09:00\n"
            f"---\n# {title}\n{body}\n")


if __name__ == "__main__":
    build(Path(sys.argv[1]))
    print(REQUEST)
