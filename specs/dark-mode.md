# Dark mode

## Goal
A dark theme for the main app (Profile / Jobs / Settings) that keeps the
existing claymorphism look, follows the OS setting by default, and can be
overridden with a small sidebar toggle.

## Decisions
- Theme is a three-state cycle: **Auto → Light → Dark**, persisted in
  `localStorage` under `cc-theme`. Auto follows `prefers-color-scheme`.
- An inline script in `index.html` sets `data-theme` on `<html>` before first
  paint, so there is no light flash on dark machines.
- Dark colours are defined as `[data-theme="dark"]` overrides of the existing
  CSS tokens, plus a handful of targeted overrides for clay details that were
  hard-coded light (sidebar/kanban glass, inset shadows, white-on-violet
  badges). The light theme is untouched.
- The violet accent (`--petrol`) brightens in dark mode for text/borders; the
  three white-on-violet badges (`.stage-offer`, `.stage-choice.active`,
  `.setup-step.done .setup-icon`) are re-darkened so their white text keeps
  ≥ 4.5:1 contrast.
- The separate "Apply" helper window (`electron/apply-window.html`) is also
  themed now: it reads the same `cc-theme` key (OS fallback) and has its own
  `[data-theme="dark"]` overrides.
- Fonts: both windows load the same three fonts (Fredoka, Nunito, JetBrains
  Mono); dark mode changes no font tokens, so text renders identically in both
  themes.

## What changed
- `src/styles.css` — `color-scheme: light` on `:root`; dark token overrides and
  targeted dark overrides appended; `.theme-toggle` / `.theme-glyph` styles.
- `index.html` — early inline theme script.
- `src/App.jsx` — theme state, effect, and the sidebar toggle button.

## Test plan
- `npm run build` succeeds.
- Contrast verified with a script (WCAG ratios ≥ 4.5:1 for text in the dark
  palette: ink, muted, petrol-text, white-on-petrol, amber, rose).
- Full Python suite passes (no backend change; regression check).
- Real look, the toggle cycle, and persistence need a real app launch (listed
  as Partial in HONESTY.md).
