from __future__ import annotations

from scripts.build_engine import should_bundle_whisper_model


def test_workbench_model_is_lazy_by_default():
    assert should_bundle_whisper_model("0") is False
    assert should_bundle_whisper_model("") is False
    assert should_bundle_whisper_model(None) is False


def test_offline_build_can_explicitly_bundle_model():
    for value in ("1", "true", "yes", "on"):
        assert should_bundle_whisper_model(value) is True


def test_invalid_model_bundle_setting_is_rejected():
    try:
        should_bundle_whisper_model("sometimes")
    except ValueError:
        pass
    else:
        raise AssertionError("Invalid POKUAI_BUNDLE_WHISPER_MODEL value was accepted")


def test_workbench_workflow_opts_out_of_bundled_model():
    from pathlib import Path
    workflow = Path(".github/workflows/workbench-release.yml").read_text(encoding="utf-8")
    build_step = workflow.split("- name: Build PokuAI engine", 1)[1].split("- name:", 1)[0]
    assert 'POKUAI_BUNDLE_WHISPER_MODEL: "0"' in build_step


def test_gui_falls_back_to_lazy_model_when_bundled_model_is_absent():
    from pathlib import Path
    source = Path("desktop/main.cjs").read_text(encoding="utf-8")
    assert 'models", "faster-whisper-small", "model.bin"' in source
