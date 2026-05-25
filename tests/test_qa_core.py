"""
Tests for the QA server's pure-Python core functions.

These tests intentionally avoid importing any ML model — they exercise
only the text-processing and Levenshtein DP helpers in qa_server.py.
Fast, deterministic, zero VRAM required.
"""
import importlib.util
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# Import the private helpers without triggering FastAPI / torch startup.
# We load the module source and import only the named symbols.
# ---------------------------------------------------------------------------
_qa_path = Path(__file__).parent.parent / "webui" / "servers" / "qa_server.py"
_spec = importlib.util.spec_from_file_location("qa_server_src", _qa_path)
_mod = importlib.util.module_from_spec(_spec)

# ---------------------------------------------------------------------------
# Stub out all heavy imports so the module loads without CUDA / models.
# ---------------------------------------------------------------------------
import types as _types


def _make_stub(name: str) -> _types.ModuleType:
    m = _types.ModuleType(name)
    sys.modules[name] = m
    return m


# numpy is available in the test environment; others need stubs.
for _sname in ("whisper", "pyloudnorm", "soundfile"):
    sys.modules.setdefault(_sname, _make_stub(_sname))

# torch stubs
_torch = _make_stub("torch")
_torch.Tensor = object           # type: ignore[attr-defined]
_torch.device = lambda *a: None  # type: ignore[attr-defined]
_torch.cuda = _make_stub("torch.cuda")
_torch.cuda.is_available = lambda: False  # type: ignore[attr-defined]

# torchaudio stubs
_ta = _make_stub("torchaudio")
_ta_func = _make_stub("torchaudio.functional")
_torch.functional = _ta_func  # alias for `import torchaudio.functional as TAF`

# speechbrain stubs (must stub the full import path)
_sb            = _make_stub("speechbrain")
_sb_inf        = _make_stub("speechbrain.inference")
_sb_inf_spk    = _make_stub("speechbrain.inference.speaker")
class _FakeEncoderClassifier:  # noqa: E302
    @staticmethod
    def from_hparams(**_kw):
        return _FakeEncoderClassifier()
_sb_inf_spk.EncoderClassifier = _FakeEncoderClassifier  # type: ignore[attr-defined]

# FastAPI stub: must support @app.get / @app.post / @app.on_event decorators.
class _FakeApp:  # noqa: E302
    def get(self, *_a, **_kw):   return lambda f: f
    def post(self, *_a, **_kw):  return lambda f: f
    def on_event(self, *_a, **_kw): return lambda f: f

_fastapi_stub = _make_stub("fastapi")
_fastapi_stub.FastAPI = lambda **_kw: _FakeApp()  # type: ignore[attr-defined]
_fastapi_stub.HTTPException = Exception            # type: ignore[attr-defined]

# pydantic stub
_pydantic_stub = _make_stub("pydantic")
_pydantic_stub.BaseModel = object           # type: ignore[attr-defined]

_spec.loader.exec_module(_mod)  # type: ignore[union-attr]

_strip_nonverbal_tags = _mod._strip_nonverbal_tags
_normalize_for_cer    = _mod._normalize_for_cer
_compute_cer          = _mod._compute_cer


# ---------------------------------------------------------------------------
# _strip_nonverbal_tags
# ---------------------------------------------------------------------------

class TestStripNonverbalTags:
    def test_removes_single_tag(self):
        assert _strip_nonverbal_tags("[sigh]안녕") == "안녕"

    def test_removes_hyphenated_tag(self):
        assert _strip_nonverbal_tags("[question-oh]네") == "네"

    def test_removes_multiple_tags(self):
        result = _strip_nonverbal_tags("[sigh]반갑습니다.[laugh]")
        assert result == "반갑습니다."

    def test_no_tags_unchanged(self):
        s = "살아서 돌아오는 게 일이야."
        assert _strip_nonverbal_tags(s) == s

    def test_strips_surrounding_whitespace(self):
        # Leading/trailing whitespace after tag removal is stripped.
        result = _strip_nonverbal_tags("[sigh] 좋아요")
        assert result == "좋아요"


# ---------------------------------------------------------------------------
# _normalize_for_cer
# ---------------------------------------------------------------------------

class TestNormalizeForCer:
    def test_removes_punctuation(self):
        assert _normalize_for_cer("안녕!") == "안녕"

    def test_removes_whitespace(self):
        assert _normalize_for_cer("안녕 하세요") == "안녕하세요"

    def test_lowercases_ascii(self):
        assert _normalize_for_cer("Hello") == "hello"

    def test_preserves_korean_syllables(self):
        assert _normalize_for_cer("살아서돌아온다") == "살아서돌아온다"

    def test_removes_ellipsis(self):
        result = _normalize_for_cer("음...그래요")
        assert "." not in result


# ---------------------------------------------------------------------------
# _compute_cer
# ---------------------------------------------------------------------------

class TestComputeCer:
    def test_identical_strings_zero(self):
        assert _compute_cer("안녕하세요", "안녕하세요") == 0.0

    def test_completely_different_returns_one(self):
        # Every character in reference must be substituted/deleted.
        cer = _compute_cer("abc", "xyz")
        assert cer == 1.0

    def test_single_substitution(self):
        # "abc" vs "axc" → 1 substitution, ref len 3 → CER = 1/3 ≈ 0.3333
        cer = _compute_cer("abc", "axc")
        assert abs(cer - round(1 / 3, 4)) < 1e-4

    def test_empty_reference_empty_hypothesis(self):
        assert _compute_cer("", "") == 0.0

    def test_empty_reference_nonempty_hypothesis(self):
        # Reference is empty but hypothesis is not → CER = 1.0
        assert _compute_cer("", "abc") == 1.0

    def test_korean_partial_match(self):
        ref = "살아서돌아온다"  # 7 syllables
        hyp = "살아서돌아온가"  # last syllable differs
        cer = _compute_cer(ref, hyp)
        assert abs(cer - round(1 / 7, 4)) < 1e-4

    def test_punctuation_stripped_before_cer(self):
        # Punctuation should not inflate CER since _compute_cer calls _normalize_for_cer.
        cer_plain  = _compute_cer("안녕하세요", "안녕하세요")
        cer_punct  = _compute_cer("안녕하세요!", "안녕하세요?")
        assert cer_plain == cer_punct == 0.0
