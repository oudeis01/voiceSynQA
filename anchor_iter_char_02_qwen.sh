# A1. seed 랜덤
python scripts/anchor_qwen3tts.py --persona personas/character_02.yaml \
--temperature 0.7 --top-k 20 --top-p 0.9 --max-new-tokens 4096 \
--out samples/2026-05-21_char02_barkan/anchor_qwen3tts_r2_A.wav
 # A2. seed=42
python scripts/anchor_qwen3tts.py --persona personas/character_02.yaml \
--seed 42 \
--temperature 0.7 --top-k 20 --top-p 0.9 --max-new-tokens 4096 \
--out samples/2026-05-21_char02_barkan/anchor_qwen3tts_r2_A_seed42.wav
 # A3. seed=1234
python scripts/anchor_qwen3tts.py --persona personas/character_02.yaml \
--seed 1234 \
--temperature 0.7 --top-k 20 --top-p 0.9 --max-new-tokens 4096 \
--out samples/2026-05-21_char02_barkan/anchor_qwen3tts_r2_A_seed1234.wav
 # A4. seed=2026
python scripts/anchor_qwen3tts.py --persona personas/character_02.yaml \
--seed 2026 \
--temperature 0.7 --top-k 20 --top-p 0.9 --max-new-tokens 4096 \
--out samples/2026-05-21_char02_barkan/anchor_qwen3tts_r2_A_seed2026.wav


# B1. seed 랜덤
python scripts/anchor_qwen3tts.py --persona personas/character_02.yaml \
--instruct-key anchor_instruct_backgroundinfo \
--temperature 0.7 --top-k 20 --top-p 0.9 --max-new-tokens 4096 \--out samples/2026-05-21_char02_barkan/anchor_qwen3tts_r2_B.wav
 # B2. seed=42
python scripts/anchor_qwen3tts.py --persona personas/character_02.yaml \
--instruct-key anchor_instruct_backgroundinfo --seed 42 \
--temperature 0.7 --top-k 20 --top-p 0.9 --max-new-tokens 4096 \
--out samples/2026-05-21_char02_barkan/anchor_qwen3tts_r2_B_seed42.wav
 # B3. seed=1234
python scripts/anchor_qwen3tts.py --persona personas/character_02.yaml \
--instruct-key anchor_instruct_backgroundinfo --seed 1234 \
--temperature 0.7 --top-k 20 --top-p 0.9 --max-new-tokens 4096 \
--out samples/2026-05-21_char02_barkan/anchor_qwen3tts_r2_B_seed1234.wav
 # B4. seed=2026
python scripts/anchor_qwen3tts.py --persona personas/character_02.yaml \
--instruct-key anchor_instruct_backgroundinfo --seed 2026 \
--temperature 0.7 --top-k 20 --top-p 0.9 --max-new-tokens 4096 \
--out samples/2026-05-21_char02_barkan/anchor_qwen3tts_r2_B_seed2026.wav
