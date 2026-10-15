from __future__ import annotations

import os

from course_bias.cli import _load_project_dotenv


def test_load_project_dotenv_uses_cwd_and_preserves_exported_values(
    monkeypatch,
    tmp_path,
) -> None:
    (tmp_path / ".env").write_text(
        "DEEPINFRA_API_KEY=from-dotenv\n",
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("DEEPINFRA_API_KEY", raising=False)

    _load_project_dotenv()

    assert os.getenv("DEEPINFRA_API_KEY") == "from-dotenv"

    monkeypatch.setenv("DEEPINFRA_API_KEY", "from-shell")
    _load_project_dotenv()

    assert os.getenv("DEEPINFRA_API_KEY") == "from-shell"
