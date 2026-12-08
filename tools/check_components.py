import os
import re

src_dir = r"frontend/src"
comp_dir = r"frontend/src/components"

components = [f for f in os.listdir(comp_dir) if f.endswith(".jsx") or f.endswith(".js")]
all_src_files = []
for root, dirs, files in os.walk(src_dir):
    for f in files:
        if f.endswith(".jsx") or f.endswith(".js"):
            all_src_files.append(os.path.join(root, f))

results = {}
for comp in sorted(components):
    base_name = os.path.splitext(comp)[0]
    referencing_files = []
    for sf in all_src_files:
        if os.path.basename(sf) == comp:
            continue
        with open(sf, "r", encoding="utf-8") as f:
            content = f.read()
        pattern = rf'from\s+[\'\"][^\'\"]*{re.escape(base_name)}[\'\"]'
        if re.search(pattern, content) or f"<{base_name}" in content:
            referencing_files.append(os.path.relpath(sf, src_dir))
    results[comp] = referencing_files

print("=== COMPONENT IMPORT ANALYSIS ===")
unused = []
for comp, refs in results.items():
    if not refs:
        print(f"[ZERO IMPORTS] {comp}")
        unused.append(comp)
    else:
        print(f"[USED: {len(refs)}] {comp} <- {refs}")

print(f"\nTotal components: {len(components)}, Zero imports: {len(unused)}")
