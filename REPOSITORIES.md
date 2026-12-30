# Repository evaluation — pinned P0 review, 2026-12-30

- HyperFrames: https://github.com/heygen-com/hyperframes/tree/e436c62a95511c9364b64ce2d50333019d1adf51 — Apache-2.0 root LICENSE, CLI manifest 0.10.82 (Node >=22.19.0), render.ts inspected. Local rendering uses Producer/browser capture; avoid hosted services. Current Node 22.16.0 is too old. Original static root uses documented data-no-timeline contract. Runtime lint/check/render and dependency/license audit remain gates.
- Explainer Video: https://github.com/doorlessai/explainer-video/tree/be559f988bb6f46134d199ba865d2df65f42a708 — MIT root LICENSE, package 4.0.0, playwright-core and three dependencies; readcheck.mjs inspected for ready-state, sampled bounding boxes and motion QA. Prefer original scenes and isolated renderer adapter. No upstream templates or assets copied. Runtime and dependency/asset audits remain gates.
- FFmpeg: external local executable; tested actual CPU rendering. No binary redistribution.
- Other master-spec candidates remain subject to pinned source, license, dependency, security and hardware evaluation before adoption.
