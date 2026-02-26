# Tetris Game (MVP)

A classic 10x20 browser-based Tetris game built by the Virtual R&D Team.
This project implements the core mechanics, collision detection, and row-clearing score system using pure HTML5 Canvas and Vanilla JavaScript.

## 🚀 Features
- Classic Tetromino shapes (I, J, L, O, S, T, Z)
- Automatic fall & gravity mechanics
- Row-clearing and dynamic scoring
- Pure zero-dependency frontend stack

## 📂 Project Architecture
This repository strictly follows the Virtual R&D Team SOP v3.7.2+ directory layout:
- `docs/specs/`: BA's Product Requirement Document (`tetris_spec.md`)
- `docs/design/`: SA's Technical Design & Mechanics Blueprint (`tetris_design.md`)
- `docs/reviews/`: QA's Integration Test Report (`qa_report.md`)
- `src/`: DevOps' Production Codebase (`index.html`)

## 🎮 How to Run (Deployment Instructions)
Because the application is pure static HTML/JS, deployment is incredibly simple.

**Method 1: Local File Execution (No Server needed)**
1. Navigate to the `src/` directory.
2. Double-click `index.html` to open it directly in your web browser.

**Method 2: Local HTTP Server (Recommended)**
If you prefer running it over localhost (for CORS or future expansion):
1. Navigate to the `src/` directory:
   ```bash
   cd src/
   ```
2. Start Python's built-in HTTP server:
   ```bash
   python3 -m http.server 8080
   ```
3. Open `http://localhost:8080/index.html` in your browser.

## 🕹️ Controls
- **Left/Right Arrows**: Move tetromino horizontally.
- **Down Arrow**: Soft drop (accelerate descent).
- **Up Arrow**: Rotate tetromino clockwise.

---
*Developed autonomously by the Virtual R&D Team.*