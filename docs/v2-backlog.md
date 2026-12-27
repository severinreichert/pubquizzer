# v2 backlog

Collected deferrals from steps 1-7. Each entry points at the decision or
section it comes from; nothing here is scheduled, the list only keeps the
agreed scope of v1 honest.

1. **Further question types** (D7, sheet 5.3). The schema stays extensible and
   the creator's per-type editor registry (D22) already falls back to a raw
   JSON editor for unknown types, so new types are additive.
2. **Media editing in the creator** (sheet 3.2 deferral, D3). The `assets/`
   folder, media references and import/export copying work since step 2;
   only the creator's editing UI was deferred.
3. **True single-file export** (Q1, D24). Import/export copy JSON + assets;
   a distribution-only single-file export (and its import counterpart) stays
   for later. The working format remains JSON + `assets/`.
4. **Drag & drop reordering in the creator** (D21). Move logic lives in
   Qt-free, position-indexed core functions; a drag & drop layer can be added
   on top without rework.
5. **More presentation styles** (sheet 6.1, D33). The presenter has classic /
   grid / compact plus a base font size; further layouts (e.g. split-screen,
   answer-sheet styles) are candidates, remembered in the same settings keys.
6. **Windows installer** (D13 follow-up, decision 2026-12-27). Portable
   onedir/onefile binaries ship first; an installer (NSIS or Inno Setup)
   follows only after rigorous user testing of the portable builds.
7. **Console build of the CLI**. Packaged binaries are windowed
   (`console=False`, step 7); the `info`/`types` subcommands stay available
   via `python -m pubquizzer` from source. Decide later whether a separate
   console executable is worth the second artifact.
