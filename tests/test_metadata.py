"""
Tests for webui/shared/metadata.py — the JSON schema v2.0 builder.

All tests are pure Python (no ML, no CUDA, no file-system writes except
for test_save_and_load which uses a tmp_path fixture).
"""
from pathlib import Path

from webui.shared import metadata as md


# ---------------------------------------------------------------------------
# build_base
# ---------------------------------------------------------------------------

class TestBuildBase:
    def _base(self, **overrides):
        defaults = dict(
            tool="omnivoice",
            mode="voice_design",
            character_id="char01",
            dialogue_key="anchor",
            emotion="none",
            variant="v1",
            instruct="male, low pitch",
            dialogue="살아서 돌아오는 게 일이야.",
            sample_rate=24000,
            audio_duration_seconds=4.44,
            elapsed_seconds=1.24,
            out_wav="/tmp/test.wav",
        )
        defaults.update(overrides)
        return md.build_base(**defaults)

    def test_schema_version(self):
        assert self._base()["schema_version"] == "2.0"

    def test_duration_rounded(self):
        result = self._base(audio_duration_seconds=4.44567)
        assert result["audio_duration_seconds"] == round(4.44567, 3)

    def test_elapsed_rounded(self):
        result = self._base(elapsed_seconds=1.238812)
        assert result["elapsed_seconds"] == round(1.238812, 3)

    def test_extra_gen_params_merged(self):
        result = self._base(extra_gen_params={"seed": 42, "num_step": 100})
        assert result["seed"] == 42
        assert result["num_step"] == 100

    def test_out_wav_stored_as_string(self):
        result = self._base(out_wav=Path("/tmp/test.wav"))
        assert isinstance(result["out_wav"], str)

    def test_default_language(self):
        assert self._base()["language"] == "Korean"


# ---------------------------------------------------------------------------
# add_qa
# ---------------------------------------------------------------------------

class TestAddQa:
    def test_qa_block_attached(self):
        meta = {"tool": "omnivoice"}
        qa_block = {"cer": 0.02, "passed": True, "score": 0.87}
        result = md.add_qa(meta, qa_block=qa_block)
        assert result["qa"] == qa_block

    def test_returns_same_dict(self):
        meta = {"tool": "qwen3tts"}
        result = md.add_qa(meta, qa_block={})
        assert result is meta


# ---------------------------------------------------------------------------
# add_timer
# ---------------------------------------------------------------------------

class TestAddTimer:
    def test_timer_block_structure(self):
        meta = {}
        md.add_timer(
            meta,
            session_id="sess-001",
            attempt_index=3,
            net_elapsed_seconds=120,
            events=[{"type": "start", "ts": 0}, {"type": "stop", "ts": 120}],
        )
        assert meta["timer"]["session_id"] == "sess-001"
        assert meta["timer"]["attempt_index"] == 3
        assert meta["timer"]["net_elapsed_seconds"] == 120
        assert len(meta["timer"]["events"]) == 2


# ---------------------------------------------------------------------------
# save / load round-trip
# ---------------------------------------------------------------------------

class TestSaveLoad:
    def test_roundtrip(self, tmp_path):
        wav = tmp_path / "test.wav"
        wav.write_bytes(b"RIFF")  # dummy bytes
        meta = {"tool": "voxcpm2", "dialogue": "살아서 돌아오는 게 일이야."}

        json_path = md.save(meta, wav)
        assert json_path.exists()
        assert json_path.suffix == ".json"

        loaded = md.load(wav)
        assert loaded == meta

    def test_load_missing_returns_none(self, tmp_path):
        wav = tmp_path / "nonexistent.wav"
        assert md.load(wav) is None

    def test_unicode_preserved(self, tmp_path):
        wav = tmp_path / "u.wav"
        wav.write_bytes(b"RIFF")
        meta = {"dialogue": "살아서 돌아오는 게 일이야.", "instruct": "中老年男声"}
        md.save(meta, wav)
        loaded = md.load(wav)
        assert loaded["dialogue"] == meta["dialogue"]
        assert loaded["instruct"] == meta["instruct"]
