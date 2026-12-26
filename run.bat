@echo off
set TF_USE_LEGACY_KERAS=1
set KONKUR_STT=vosk
set KONKUR_VOSK_MODEL=C:\models\vosk-model-small-fa-0.42
python -m konkur.web --demo