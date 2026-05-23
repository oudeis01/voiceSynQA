conda activate omnivoice

# E1. elderly, seed 랜덤
python scripts/anchor_omnivoice.py --persona personas/character_02.yaml \
--num-step 100 \
--out samples/2026-05-21_char02_barkan/anchor_omnivoice_elderly.wav
 # E2. elderly, seed=42
python scripts/anchor_omnivoice.py --persona personas/character_02.yaml \
--seed 42 --num-step 100 \
--out samples/2026-05-21_char02_barkan/anchor_omnivoice_elderly_seed42.wav
 # M1. middle-aged, seed 랜덤
python scripts/anchor_omnivoice.py --persona personas/character_02.yaml \
--instruct "male, middle-aged, very low pitch" --num-step 100 \
--out samples/2026-05-21_char02_barkan/anchor_omnivoice_middleaged.wav
 # M2. middle-aged, seed=42
python scripts/anchor_omnivoice.py --persona personas/character_02.yaml \
--instruct "male, middle-aged, very low pitch" --seed 42 --num-step 100 \
--out samples/2026-05-21_char02_barkan/anchor_omnivoice_middleaged_seed42.wav
