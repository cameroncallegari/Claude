# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

This repository contains a single-file browser game: a neon-styled Snake clone implemented entirely in `index.html` with no build tools, dependencies, or external assets.

## Running the Game

Open `index.html` directly in any modern browser — no server or build step required.

## Architecture

Everything lives in `index.html` as a self-contained file with three sections:

- **CSS** (inline `<style>`): Neon/retro visual theme using glow effects via `text-shadow`, `box-shadow`, and `ctx.shadowBlur`. Scanline overlay is a CSS `repeating-linear-gradient` pseudo-element.
- **HTML**: A `<canvas id="game">` (400×400px, 20×20 grid of 20px tiles) plus three overlay `<div>` elements for start/pause/game-over screens.
- **JavaScript** (inline `<script>`): All game logic in a single flat script using `setInterval` for the game loop.

### Key game variables

| Variable | Purpose |
|---|---|
| `snake` | Array of `{x, y}` grid coordinates, head at index 0 |
| `direction` / `nextDirection` | Current and queued movement vector; `nextDirection` buffers one input per tick to prevent reversing |
| `gameState` | `'start'` / `'playing'` / `'paused'` / `'gameover'` |
| `gameSpeed` | `setInterval` delay in ms, starts at 150, decreases by 3 per food eaten (floor: 60) |
| `gameLoop` | The interval handle; cleared on pause/game-over |

### Game loop flow

`setInterval(gameStep, gameSpeed)` → `gameStep()` calls `update()` then `draw()` each tick.

- `update()`: commits `nextDirection`, moves head, checks wall/self collision, handles food collection (score, speed increase, `placeFood()`), grows or trims tail.
- `draw()`: clears canvas, draws grid lines, renders each snake segment with a radial gradient and glow (intensity fades toward tail), renders pulsing food circle using `foodPulse` accumulator.

High score is persisted via `localStorage` key `snakeHighScore`.
