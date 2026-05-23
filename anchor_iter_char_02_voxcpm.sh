
# A. seed 랜덤
python scripts/anchor_voxcpm2.py --persona personas/character_02.yaml \
--cfg 3.0 --timesteps 100 \
--out samples/2026-05-21_char02_barkan/anchor_voxcpm2_v1.wav
 # B. seed=42
python scripts/anchor_voxcpm2.py --persona personas/character_02.yaml \
--seed 42 --cfg 3.0 --timesteps 100 \
--out samples/2026-05-21_char02_barkan/anchor_voxcpm2_v1_seed42.wav
 # C. seed=1234
python scripts/anchor_voxcpm2.py --persona personas/character_02.yaml \
--seed 1234 --cfg 3.0 --timesteps 100 \
--out samples/2026-05-21_char02_barkan/anchor_voxcpm2_v1_seed1234.wav
 # D. seed=2026
python scripts/anchor_voxcpm2.py --persona personas/character_02.yaml \
--seed 2026 --cfg 3.0 --timesteps 100 \
--out samples/2026-05-21_char02_barkan/anchor_voxcpm2_v1_seed2026.wav
