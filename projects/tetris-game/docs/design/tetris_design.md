# Tetris Game Architecture Design

## 1. Interface
- Pure Frontend architecture: No API required. 
- Serves via static HTML.

## 2. Internal Implementation (Whitebox)
- **Data Structures**:
  - `playfield`: 2D array [20][10] storing colors/zeros.
  - `tetromino`: Object containing shape matrix (2D array) and (row, col) position.
  - `tetrominoes`: Dictionary mapping piece name to its matrix and color.
- **Core Loop**:
  - `requestAnimationFrame` driving `loop()`.
  - Frame counter to manage gravity fall every X frames.
- **State Management**:
  - `gameOver`: boolean.
  - `score`: integer.
- **Rendering**:
  - HTML5 Canvas `ctx.fillStyle` and `ctx.fillRect()`.
  
## 3. Dependencies
- None. Vanilla JavaScript ES6.