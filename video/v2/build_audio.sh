#!/bin/bash
# voice (only ids in $1, if any) -> timeline, captions, timing, sfx, music. Run from video/. Log: narration/build_audio.log
export PYTHONUTF8=1; K=~/.claude/skills/hackathon-video/scripts; PY=$HOME/venvs/tts/Scripts/python.exe
{ if [ -n "$1" ]; then
  for i in 1 2 3 4 5; do $PY $K/tts_takes.py narration.json --ref refs/narrator_v2.wav --only $1 --seeds 4 > narration/tts.log 2>&1 && break; sleep 8; done
  $PY v2/rescore.py --only $1 --seeds 4 2>/dev/null; fi
python $K/vo_timeline.py narration.json narration/takes --film v2/beats.json --out narration &&
$PY $K/captions.py narration/vo_full.wav narration/script.txt --out film/public/captions 2>&1 | tail -1 &&
python v2/make_timing.py && python v2/retime_audio.py && cp film/public/captions/film.srt deliverables/film.srt &&
python $K/sfx_synth.py track audio/v3/sfx_cues.json audio/v3/sfx_track.wav &&
(cd audio/v3 && python music.py music_plan.json --out music_bed.wav --sections music_sections.json | tail -15); echo "AUDIODONE $?"; } > narration/build_audio.log 2>&1
