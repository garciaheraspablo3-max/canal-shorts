import shutil
import subprocess

import pytest
from PIL import Image

from packages.core import REPO_ROOT
from packages.core.animator.easing import ease_out_back
from packages.core.animator.layers import HEIGHT, WIDTH, place, title_sprite
from packages.core.animator.render import MissingAsset, Renderer, resolve_asset
from packages.core.animator.timeline import LayerState, animate, build_timeline
from packages.core.assets_gen.sticker import add_sticker_border
from packages.core.schema import load_brand, load_script
from packages.core.scripts.subtitles import chunk_words, estimate_word_timings

EXAMPLES = REPO_ROOT / "channels" / "gta6-curiosidades" / "examples"


@pytest.fixture(scope="module")
def brand():
    return load_brand("gta6-curiosidades")


@pytest.fixture(scope="module")
def script():
    return load_script(EXAMPLES / "sample_short.json")


def test_ease_out_back_overshoots_and_settles():
    assert ease_out_back(0) == pytest.approx(0)
    assert ease_out_back(1) == pytest.approx(1)
    assert max(ease_out_back(i / 100) for i in range(101)) > 1


def test_layer_enters_and_exits():
    assert animate(0.0, 4.0).alpha == 0
    assert animate(2.0, 4.0).alpha == 1
    assert animate(3.99, 4.0).alpha < 0.2


def test_subtitles_cover_every_word_in_order():
    text = "Primera: Vice City, la capital del neón."
    timings = estimate_word_timings(text, 4.0)
    chunks = chunk_words(timings, 3)
    assert [w.word for c in chunks for w in c.words] == text.split()
    assert all(len(c.words) <= 3 for c in chunks)
    assert timings[-1].end <= 4.0


def test_timeline_is_contiguous_and_counts_points(script, brand):
    timeline = build_timeline(script, brand.pace, brand.subtitle_words)
    for previous, current in zip(timeline.scenes, timeline.scenes[1:], strict=False):
        assert current.start == pytest.approx(previous.end)
    counters = [s.counter for s in timeline.scenes if s.counter]
    assert counters == [(i, 5) for i in range(1, 6)]


def test_voiceover_length_rescales_timeline(script, brand):
    timeline = build_timeline(script, brand.pace, brand.subtitle_words, total_override=33.0)
    assert timeline.duration == pytest.approx(33.0)


def test_sticker_adds_white_border():
    square = Image.new("RGBA", (100, 100), (255, 0, 0, 255))
    sticker = add_sticker_border(square, border=10, shadow_offset=4, shadow_blur=4)
    pad = (sticker.width - 100) // 2
    assert sticker.getpixel((pad - 5, pad + 50)) == (255, 255, 255, 255)
    assert sticker.getpixel((pad + 50, pad + 50)) == (255, 0, 0, 255)


def test_place_centers_sprite():
    frame = Image.new("RGB", (200, 200), "black")
    sprite = Image.new("RGBA", (50, 50), "white")
    place(frame, sprite, (100, 100), LayerState())
    assert frame.getpixel((100, 100)) == (255, 255, 255)
    assert frame.getpixel((60, 100)) == (0, 0, 0)


def test_long_title_shrinks_to_fit(brand):
    sprite = title_sprite("Electroencefalografistas " * 3, brand.palette)
    assert sprite.width <= WIDTH


def test_resolve_asset_stays_inside_folder(tmp_path):
    (tmp_path / "in").mkdir()
    (tmp_path / "out.png").write_bytes(b"x")
    assert resolve_asset("../out.png", [tmp_path / "in"]) is None


def test_frame_is_vertical(script, brand):
    renderer = Renderer(script, brand, [EXAMPLES], strict=True)
    assert renderer.frame(1.0).size == (WIDTH, HEIGHT) == (1080, 1920)


def test_strict_mode_fails_on_missing_asset(script, brand, tmp_path):
    with pytest.raises(MissingAsset):
        Renderer(script, brand, [tmp_path], strict=True)


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="requiere ffmpeg")
def test_render_produces_video(script, brand, tmp_path):
    output = Renderer(script, brand, [EXAMPLES]).render(tmp_path / "t.mp4", max_seconds=0.5)
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries",
         "stream=width,height,r_frame_rate", "-of", "csv=p=0", str(output)],
        check=True, capture_output=True, text=True,
    )  # fmt: skip
    assert probe.stdout.strip() == "1080,1920,30/1"
