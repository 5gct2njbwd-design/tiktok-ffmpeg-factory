# Les Marges de l'Histoire — V3
Preserve main and working V2.2. Audit actual workflows and renderers before changing code; README is legacy.
## Phase 1
Single validated episode manifest, reusable renderer, no Codex per episode. Preserve current archives and voice engine; no paid API. French male narration, natural pacing 170–185 words/min, no forced local tempo, subtitles aligned to actual audio without duplicates. 61–75 seconds, 1080x1920 H264 AAC 30fps. Verify facts and archive rights; label reconstructions. Output MP4, JPG, description, sources, QA JSON.
## Covers
Integrate approved template-lmdh-v2/render_cover.py (obtain actual file before claiming exact integration). White distressed italic title, yellow brush, black diffuse shadow, three yellow stripes, brand, date. 9:16 master with all text within central 860x1150; 3:4 profile preview. No description on image.
## Phase 2
Batch matrix capped at 3 initially, unique IDs, retry bounded, no duplicate publication, measure 1/3/5 renders before raising cap. GitHub artifacts fallback. Optional Google Drive via user OAuth/rclone secret, private folder, verify checksum and upload success, never log secrets. No automatic deletion or paid resources. 
## Phase 3
Track per-video metrics at 24h/72h/10d, separate paid/organic, retention, shares, follows; missing values null. Metricool optional pending connection and capability test. No auto publishing until separately approved and tested.
## Acceptance
Run existing tests, render one episode and inspect actual resolution, audio, subtitles, cover crop, sources and timings. Report failures honestly. Keep main unchanged until review. Update README with actual workflow and iPhone instructions.
