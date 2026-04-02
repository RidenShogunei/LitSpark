from litspark.services.settings_store import load_saved_settings, provider_status, save_settings


def test_save_and_load_settings_roundtrip(tmp_path):
    path = tmp_path / "settings.json"
    save_settings(
        {
            "anthropic_base_url": "https://example.test",
            "anthropic_api_key": "secret-key",
            "anthropic_model": "claude-test",
        },
        str(path),
    )

    loaded = load_saved_settings(str(path))

    assert loaded["anthropic_base_url"] == "https://example.test"
    assert loaded["anthropic_api_key"] == "secret-key"
    assert loaded["anthropic_model"] == "claude-test"


def test_provider_status_uses_saved_settings_when_env_absent(monkeypatch, tmp_path):
    path = tmp_path / "settings.json"
    save_settings(
        {
            "anthropic_base_url": "https://example.test",
            "anthropic_api_key": "secret-key",
            "anthropic_model": "claude-test",
        },
        str(path),
    )
    monkeypatch.delenv("ANTHROPIC_BASE_URL", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)
    monkeypatch.delenv("LITSPARK_ANTHROPIC_MODEL", raising=False)
    monkeypatch.setattr("litspark.services.settings_store.DEFAULT_SETTINGS_PATH", path)

    status = provider_status()

    assert status["configured"] is True
    assert status["source"] == "saved settings"
    assert status["model"] == "claude-test"
