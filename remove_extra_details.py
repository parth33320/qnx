import re
from pathlib import Path

html_path = Path("host_dashboard/client/index.html")
text = html_path.read_text(encoding="utf-8")

# Remove any <details> block whose <summary> is just "Details"
cleaned, count = re.subn(
    r"<details[^>]*>\s*<summary[^>]*>\s*Details\s*</summary>.*?</details>",
    "",
    text,
    flags=re.DOTALL | re.IGNORECASE,
)

if count > 0:
    html_path.write_text(cleaned, encoding="utf-8")
    print(f"[OK] Removed {count} redundant 'Details' accordion from index.html.")
else:
    print("[INFO] No standalone 'Details' block matched; check if it was injected dynamically in JS.")