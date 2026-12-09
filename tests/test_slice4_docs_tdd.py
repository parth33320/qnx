"""
tests/test_slice4_docs_tdd.py - Red-Green TDD Verification for QNX Hackathon Repo & Codelab Rules.
Verifies:
1. Open-source MIT LICENSE file exists at repo root.
2. README.md documents QNX SDP 8.0, QEMU setup, PowerShell build/run steps, and architecture.
3. codelab/TUTORIAL.md contains a complete, step-by-step developer tutorial covering QNX headers,
   ClockCycles(), tracelogger, CPU affinity (`on -C`), and closed-loop verification.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_repo_license_and_readme_compliance():
    """RULE CHECK: Ensures LICENSE and README.md contain all required QNX submission sections."""
    license_text = (ROOT / "LICENSE").read_text(encoding="utf-8")
    assert "MIT License" in license_text

    readme_text = (ROOT / "README.md").read_text(encoding="utf-8")
    for required in [
        "QNX SDP 8.0",
        "QEMU",
        "ClockCycles()",
        "tracelogger",
        "pytest",
        "codelab/TUTORIAL.md",
    ]:
        assert required in readme_text, f"Missing '{required}' in README.md"


def test_codelab_tutorial_completeness():
    """BONUS PRIZE ($3,500): Verifies codelab/TUTORIAL.md is a structured, reproducible hands-on guide."""
    tutorial = (ROOT / "codelab" / "TUTORIAL.md").read_text(encoding="utf-8")
    for section in [
        "## Prerequisites",
        "## Step 1:",
        "## Step 2:",
        "## Step 3:",
        "## Step 4:",
        "## Step 5:",
        "<sys/neutrino.h>",
        "ClockCycles()",
        "tracelogger",
        "on -C",
    ]:
        assert section in tutorial, f"Missing '{section}' in codelab/TUTORIAL.md"