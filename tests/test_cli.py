import subprocess
import sys


def test_ingestion_cli_help_runs():
    result = subprocess.run(
        [sys.executable, "-m", "ingestion", "--help"],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    assert "--city" in result.stdout


def test_processing_cli_help_runs():
    result = subprocess.run(
        [sys.executable, "-m", "processing", "--help"],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    assert "--city" in result.stdout
