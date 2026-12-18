#!/usr/bin/env bash
# Resnap v17 asset pool downloader  --  re-runnable, deterministic.
#
# Source: picsum.photos, which serves the Unsplash photo library.
# License: Unsplash License (free for commercial use, no attribution required).
#
# Every URL uses a FIXED picsum id. Random endpoints (/200/300) are never used,
# because a random URL cannot be reproduced in a later build.
#
# Usage:  bash docs/design/v17/assets/download.sh
# Output: docs/design/v17/assets/cand/<id>.jpg   (1400x900 center crop)
#
# After selection, prep.py reads cand/ and writes plate/ blur/ tex/.
# cand/ is a working directory and is pruned once the delivery budget is met;
# re-running this script restores it byte-for-byte (picsum is deterministic
# for a given id/size).

set -u
cd "$(dirname "$0")" || exit 1
mkdir -p cand

# ---------------------------------------------------------------------------
# Candidate ids. 13 landscape/nature + the 1xx range (people, objects, urban,
# interiors, still lifes) so the pool is not all "stock landscape".
# 83 ids listed -> 82 land, 1 is a permanent miss:
#   id 150 returns HTTP 404 at picsum and always will. It is kept in the list
#   on purpose so the count stays reproducible (83 listed / 82 ok / 1 FAIL).
#   The FAIL is harmless: fetch_one deletes the stub, so no broken file can
#   reach the metrics pass.
# ---------------------------------------------------------------------------
IDS="1015 1016 1018 1039 1043 1048 1050 1059 1060 1062 1069 1074 1080 \
110 111 112 113 114 115 116 117 118 119 120 121 122 123 124 125 129 133 134 \
137 139 142 143 144 145 146 147 149 150 152 153 154 155 156 157 158 159 160 \
161 164 165 166 167 169 170 171 172 173 174 175 177 178 180 181 184 185 186 \
188 189 190 191 192 193 194 195 196 197 198 199 200"

W=1400
H=900
MAXTIME=30

fetch_one() {
  id="$1"
  W="$2"; H="$3"; MAXTIME="$4"
  out="cand/${id}.jpg"
  # Skip if already a plausible jpeg (>20KB). Delete the stub on failure so a
  # broken file never reaches the metrics pass.
  if [ -s "$out" ]; then
    sz=$(stat -c %s "$out" 2>/dev/null || echo 0)
    if [ "$sz" -gt 20000 ]; then echo "SKIP $id"; return 0; fi
  fi
  code=$(curl -sL --max-time "$MAXTIME" -o "$out" \
         -w "%{http_code}" "https://picsum.photos/id/${id}/${W}/${H}")
  sz=$(stat -c %s "$out" 2>/dev/null || echo 0)
  if [ "$code" = "200" ] && [ "$sz" -gt 20000 ]; then
    echo "OK   $id ${sz}B"
  else
    echo "FAIL $id http=${code} bytes=${sz}"
    rm -f "$out"
    return 1
  fi
}

export -f fetch_one
export W H MAXTIME

printf '%s\n' $IDS | xargs -P 8 -I{} bash -c 'fetch_one {} "$W" "$H" "$MAXTIME"' \
  > download.log 2>&1

echo "-------------------------------------------"
echo "downloaded: $(ls -1 cand/*.jpg 2>/dev/null | wc -l) files"
echo "failures  : $(grep -c '^FAIL' download.log || true)"
grep '^FAIL' download.log || true
