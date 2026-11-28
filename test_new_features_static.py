import json
from pathlib import Path

ROOT = Path(__file__).parent

def test_all_language_files_exist_and_have_required_keys():
    keys = {"language", "selected", "timers", "language_button", "timer_title",
            "no_timers", "refresh", "back", "force_join", "join_confirm", "cancel"}
    for code in ("en", "hi", "ru", "bn", "ur"):
        data = json.loads((ROOT / "translations" / f"{code}.json").read_text(encoding="utf-8"))
        assert keys <= set(data)

def test_menu_buttons_precede_my_packs():
    source = (ROOT / "session_core.py").read_text(encoding="utf-8")
    timer = source.index('InlineKeyboardButton("⏱️ 2FA Timers"')
    packs = source.index('InlineKeyboardButton("📦 My Packs"')
    assert timer < packs

def test_reset_and_timer_callbacks_are_wired():
    source = (ROOT / "handlers.py").read_text(encoding="utf-8")
    assert 'if action == "reset":' in source
    assert 'filters.regex(r"^twofa_timers$")' in source
    assert 'filters.regex(r"^language_set:(en|hi|ru|bn|ur)$")' in source

def test_database_environment_variables_are_documented():
    env = (ROOT / ".env.example").read_text(encoding="utf-8")
    assert "MONGODB_URI=" in env
    assert "MONGODB_DATABASE=" in env
