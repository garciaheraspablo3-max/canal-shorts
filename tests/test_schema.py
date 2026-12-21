import copy

import pytest
from pydantic import ValidationError

from packages.core import REPO_ROOT
from packages.core.drive_bridge.config import DriveConfig
from packages.core.drive_bridge.sync import DriveSync, is_safe_name
from packages.core.schema import Script, load_brand, load_channels, load_json, load_script
from packages.core.scripts.hooks import review_hook
from packages.core.scripts.pacing import pace_warnings, plan_durations

CHANNELS = list(load_channels())


def sample_path(channel_id):
    return REPO_ROOT / "channels" / channel_id / "examples" / "sample_short.json"


@pytest.fixture
def raw():
    return load_json(sample_path("gta6-curiosidades"))


@pytest.mark.parametrize("channel_id", CHANNELS)
def test_samples_are_valid_and_on_pace(channel_id):
    brand = load_brand(channel_id)
    script = load_script(sample_path(channel_id))
    assert script.channel_id == channel_id
    assert pace_warnings(plan_durations(script, brand.pace), brand.pace) == []
    assert review_hook(script.hook, script.segments[0].narration) == []
    for segment in script.segments:
        for name in [segment.illustration, *segment.icons]:
            assert (sample_path(channel_id).parent / name).is_file()


@pytest.mark.parametrize("bad", ["../secreto.png", "/etc/passwd", "C:\\x.png", "a/../../b.png"])
def test_rejects_paths_outside_the_asset_folders(raw, bad):
    raw["segments"][0]["illustration"] = bad
    with pytest.raises(ValidationError):
        Script.model_validate(raw)


@pytest.mark.parametrize(
    "mutate",
    [
        lambda d: d.update(extra="x"),
        lambda d: d.update(sources=[]),
        lambda d: d["segments"][0].update(kind="point"),
        lambda d: d["segments"][1].update(id=d["segments"][0]["id"]),
        lambda d: d["segments"][0].update(word_timings=[{"word": "a", "start": 2, "end": 1}]),
    ],
)
def test_rejects_invalid_scripts(raw, mutate):
    data = copy.deepcopy(raw)
    mutate(data)
    with pytest.raises(ValidationError):
        Script.model_validate(data)


def test_dry_run_push_only_records_actions(tmp_path):
    renders = tmp_path / "gta6-curiosidades" / "renders"
    renders.mkdir(parents=True)
    (renders / "a.mp4").write_bytes(b"x")
    sync = DriveSync.create(True, DriveConfig(workspace_dir=tmp_path))
    assert sync.push("gta6-curiosidades") == 1
    assert any("subir a.mp4" in action for action in sync.backend.actions)


def test_env_folder_id_wins_over_config(monkeypatch):
    monkeypatch.setenv("DRIVE_FOLDER_QUE_PASARIA_SI", "desde-env")
    config = DriveConfig(channel_folder_ids={"que-pasaria-si": "desde-json"})
    assert config.channel_folder_id("que-pasaria-si") == "desde-env"


@pytest.mark.parametrize("name", ["..", ".", "", "a/b", "a\\b"])
def test_unsafe_drive_names(name):
    assert not is_safe_name(name)
