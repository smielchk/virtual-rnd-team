# Tetris Game PRD (俄罗斯方块产品需求文档)

## 1. User Story
As a player, I want to play a classic Tetris game in my browser so that I can enjoy a retro gaming experience.

## 2. Acceptance Criteria (AC)
- **Grid Size**: 10 columns by 20 rows.
- **Tetrominoes**: All 7 classic shapes (I, J, L, O, S, T, Z) with distinct colors.
- **Controls**: 
  - Left Arrow: Move left
  - Right Arrow: Move right
  - Down Arrow: Soft drop
  - Up Arrow: Rotate clockwise
- **Game Mechanics**: 
  - Pieces fall automatically at a set speed.
  - Filled rows are cleared, and the score increases.
  - Game over when pieces stack up to the top row.
- **UI Elements**: Score display, next piece preview, start/restart button.

## 3. Scope constraints
- MVP runs purely in the browser (HTML5 Canvas + JS + CSS). No backend database.