from jobber.cli import main


def test_cli_stub_runs():
    assert main(["tailor"]) == 0


def test_env_loaded_from_repo():
    import os
    import jobber
    if (jobber.REPO_ROOT / ".env").exists():
        assert os.environ.get("PLAYWRIGHT_BROWSERS_PATH")
