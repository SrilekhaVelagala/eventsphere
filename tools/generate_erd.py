"""Generate docs/DATABASE_SCHEMA.md directly from SQLAlchemy models."""
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
BACKEND_DIR = os.path.join(ROOT, "backend")
sys.path.insert(0, BACKEND_DIR)

# Import models using an in-memory/temp DB path so normal eventsphere.db is never touched
import tempfile
os.environ.setdefault("EVENTSPHERE_DB", os.path.join(tempfile.gettempdir(), "erd_inspect.db"))

from database import Base  # noqa: E402
import models  # noqa: E402, F401


def _clean_type(col) -> str:
    return str(col.type).split("(")[0].upper()


def _clean_full_type(col) -> str:
    return str(col.type)


def generate_schema_doc(output_path: str) -> None:
    tables = Base.metadata.sorted_tables
    lines = [
        "# EventSphere Database Schema",
        "",
        f"Auto-generated from SQLAlchemy metadata in [backend/models.py](file:///c:/Users/Srilekha%20Reddy/Desktop/eventsphere/backend/models.py) via `tools/generate_erd.py`.",
        "",
        f"**Total Tables:** {len(tables)}",
        "",
        "## Entity-Relationship Diagram",
        "",
        "```mermaid",
        "erDiagram",
    ]

    rel_lines = []
    for table in tables:
        lines.append(f"    {table.name} {{")
        for col in table.columns:
            markers = []
            if col.primary_key:
                markers.append("PK")
            if col.foreign_keys:
                markers.append("FK")
            elif col.unique:
                markers.append("UK")
            marker_str = f" {','.join(markers)}" if markers else ""
            lines.append(f"        {_clean_type(col)} {col.name}{marker_str}")
            for fk in col.foreign_keys:
                parent = fk.column.table.name
                rel_sym = "|o--o{" if col.nullable else "||--o{"
                rel_lines.append(f'    {parent} {rel_sym} {table.name} : "{col.name}"')
        lines.append("    }")

    for rl in sorted(set(rel_lines)):
        lines.append(rl)

    lines.extend([
        "```",
        "",
        "## Table Dictionary",
        "",
    ])

    for table in tables:
        lines.append(f"### `{table.name}`")
        lines.append("")
        lines.append("| Column | Type | Nullable | Default | Constraints / References |")
        lines.append("| :--- | :--- | :--- | :--- | :--- |")
        for col in table.columns:
            cons = []
            if col.primary_key:
                cons.append("PRIMARY KEY")
            if col.unique:
                cons.append("UNIQUE")
            if col.index:
                cons.append("INDEX")
            for fk in col.foreign_keys:
                cons.append(f"FK -> `{fk.target_fullname}`")
            default_val = ""
            if col.default is not None:
                arg = getattr(col.default, "arg", None)
                if callable(arg):
                    default_val = "`<callable>`"
                elif arg is not None:
                    default_val = f"`{arg}`"
            nullable = "YES" if col.nullable else "NO"
            cons_str = ", ".join(cons) if cons else "-"
            lines.append(f"| `{col.name}` | `{_clean_full_type(col)}` | {nullable} | {default_val or '-'} | {cons_str} |")
        if table.indexes:
            idx_desc = ", ".join(
                f"`{idx.name}` ({', '.join(c.name for c in idx.columns)})"
                for idx in sorted(table.indexes, key=lambda i: i.name or "")
            )
            lines.append(f"\n**Indexes:** {idx_desc}")
        lines.append("")

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines).rstrip() + "\n")
    print(f"Generated {output_path} ({len(tables)} tables).")


if __name__ == "__main__":
    generate_schema_doc(os.path.join(ROOT, "docs", "DATABASE_SCHEMA.md"))
