// ==================================================
// Piece Rendering (zentral & austauschbar)
// ==================================================

let gameOver = false;
let pendingPromotion = null;
let currentMode = null;

let boardFlipped = true;


const PIECE_RENDERERS = {
  "K": () => "K",
  "D": () => "D",
  "T": () => "T",
  "L": () => "L",
  "S": () => "S",
  "B": () => "B",
  "H": () => "H",     // Snake-Head
  "h": () => "●",     // Snake-Body
  "X": () => "D"      // Snake-König
};

const sounds = {
    move: new Audio("/static/sounds/move.mp3"),
    capture: new Audio("/static/sounds/capture.mp3"),
    victory: new Audio("/static/sounds/victory.mp3")
  };
  
  // bessere Reaktionszeit
  Object.values(sounds).forEach(s => {
    s.preload = "auto";
    s.volume = 0.6;
  });
  
  function playSound(name) {
    const s = sounds[name];
    if (!s) return;
  
    s.currentTime = 0;
    s.play().catch(() => {});
  }
  




function renderPiece(cell) {
  if (!cell) return "";
  return PIECE_RENDERERS[cell.type]?.() ?? "?";
}


// ==================================================
// UI-State (rein visuell, KEIN Spielzustand)
// ==================================================

let selectedField = null;
let moveHighlights = [];


// ==================================================
// Hilfsfunktionen
// ==================================================

function clearMoveHighlights() {
  moveHighlights.forEach(el => el.remove());
  moveHighlights = [];
}

function isSelectable(cell, turn) {
  if (!cell) return false;

  if (turn === "snake") {
    return cell.type === "H" || cell.type === "X";
  }

  if (turn === "chess") {
    return ["B", "T", "S", "L", "D", "K"].includes(cell.type);
  }

  return false;
}

function showGameOver(winner) {
    // vorhandenes Overlay entfernen (Sicherheit)
    const old = document.getElementById("gameOverOverlay");
    if (old) old.remove();
  
    const overlay = document.createElement("div");
    overlay.id = "gameOverOverlay";
  
    const box = document.createElement("div");
    box.id = "gameOverBox";
  
    const title = document.createElement("div");
    title.id = "gameOverTitle";
    title.textContent = "Game Over";
  
    const text = document.createElement("div");
    text.id = "gameOverWinner";
    text.textContent =
      winner === "chess"
        ? "Chess wins"
        : "The Snake wins";
  
    const replay = document.createElement("button");
    replay.id = "replayBtn";
    replay.textContent = "Replay";
  
    replay.onclick = () => {
      overlay.remove();
      fetch("/api/restart", { method: "POST" })
        .then(res => res.json())
        .then(data => {
          gameOver = false;
          pendingPromotion = null;
          updateFromServer(data);
        });
    };
  
    box.appendChild(title);
    box.appendChild(text);
    box.appendChild(replay);
  
    overlay.appendChild(box);
    document.body.appendChild(overlay);
  }
  


// ==================================================
// Promotion Overlay
// ==================================================

function showPromotionOverlay(promo, turn) {
  pendingPromotion = promo;

  const overlay = document.createElement("div");
  overlay.id = "promotionOverlay";

  overlay.style.position = "fixed";
  overlay.style.top = "0";
  overlay.style.left = "0";
  overlay.style.width = "100vw";
  overlay.style.height = "100vh";
  overlay.style.background = "rgba(0,0,0,0.6)";
  overlay.style.display = "flex";
  overlay.style.alignItems = "center";
  overlay.style.justifyContent = "center";
  overlay.style.zIndex = "999";

  const box = document.createElement("div");
  box.style.background = "#fff";
  box.style.padding = "20px";
  box.style.borderRadius = "8px";
  box.style.display = "flex";
  box.style.gap = "12px";

  promo.options.forEach(type => {
    const btn = document.createElement("button");
    btn.style.fontSize = "20px";
    btn.style.padding = "10px 14px";
    btn.innerHTML = PIECE_RENDERERS[type]?.() ?? type;

    btn.onclick = () => {
      sendPromotion(promo.x, promo.y, type, turn);
    };

    box.appendChild(btn);
  });

  overlay.appendChild(box);
  document.body.appendChild(overlay);
}

function sendPromotion(x, y, type, turn) {
  fetch("/api/promote", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ x, y, type })
  })
    .then(res => res.json())
    .then(data => {
      pendingPromotion = null;

      const overlay = document.getElementById("promotionOverlay");
      if (overlay) overlay.remove();

      updateFromServer(data);

    });
}


// ==================================================
// Move-Highlight
// ==================================================

function createMoveHighlight(field, fromX, fromY, turn) {
  const circle = document.createElement("div");

  circle.style.width = "60%";
  circle.style.height = "60%";
  circle.style.borderRadius = "50%";
  circle.style.background = "rgba(60,60,60,0.45)";
  circle.style.position = "absolute";
  circle.style.cursor = "pointer";

  field.style.position = "relative";
  field.appendChild(circle);

  circle.addEventListener("click", (e) => {
    e.stopPropagation();

    fetch("/api/move", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        from: { x: fromX, y: fromY },
        to: {
          x: parseInt(field.dataset.x),
          y: parseInt(field.dataset.y)
        }
      })
    })
      .then(res => res.json())
      .then(data => {
        clearMoveHighlights();
        selectedField = null;

        if (data.board === null) return;

        // 🟡 Promotion erforderlich
        if (data.promotion) {
            playSound("move");
            updateFromServer(data);
          showPromotionOverlay(data.promotion, data.turn);
          return;
        }


        if (data.game_over) {
            playSound("victory");
          gameOver = true;
          showGameOver(data.winner);
        }

        if (data.capture) {
            playSound("capture");
          } else {
            playSound("move");
          }
        updateFromServer(data);


        
      });
  });

  moveHighlights.push(circle);
}

let currentBoard = null;
let currentSnake = null;


// ==================================================
//  Rendering functions
// ==================================================
function clearSnakeDebug() {
  document.querySelectorAll(".snake-debug").forEach(el => el.remove());
}

function renderSnakeSegments(snake) {
    if (!snake) return;
  
    clearSnakeSegments();
  
    snake.forEach(seg => {
      const field = document.querySelector(
        `.cell[data-x="${seg.x}"][data-y="${seg.y}"]`
      );
      if (!field) return;
  
      const el = document.createElement("div");
      el.classList.add("snake-segment");
      el.classList.add(seg.segment_type); // ← WICHTIG
  
      field.appendChild(el);
    });
  }


function showSurrenderOverlay(message) {
  const overlay = document.getElementById("surrenderOverlay");
  overlay.classList.remove("hidden");

  if (message) {
    overlay.querySelector("p").innerText = message;
  }
}


function updateFromServer(data) {
    if (!data || !data.board) return;
    if (data.surrender) {
      showSurrenderOverlay(data.message);
      return;
    }
    currentBoard = data.board;
    currentSnake = data.snake ?? null;
  
    renderBoard(currentBoard, data.turn);
    updateTurnIndicator(data.turn);

  }
  


function renderBoard(board, turn) {
  const container = document.getElementById("board");

  container.innerHTML = "";
  selectedField = null;
  clearMoveHighlights();

  container.style.display = "grid";
  container.style.gridTemplateColumns = "repeat(8, 1fr)";


  const rows = boardFlipped ? [...board].reverse() : board;

rows.forEach((row, ry) => {
  const y = boardFlipped ? 7 - ry : ry;

  const cols = boardFlipped ? [...row].reverse() : row;

  cols.forEach((cell, rx) => {
    const x = boardFlipped ? 7 - rx : rx;

      const field = document.createElement("div");
      field.classList.add("cell");
      const baseColor = (x + y) % 2 === 0 ? "#eeeed2" : "#769656";


      field.style.display = "flex";
      field.style.alignItems = "center";
      field.style.justifyContent = "center";
      field.style.fontSize = "24px";
      field.style.background = baseColor;
      field.style.userSelect = "none";

      if (cell) {
  const piece = document.createElement("div");
  piece.classList.add("piece", cell.type);
  field.appendChild(piece);
}

      field.dataset.x = x;
      field.dataset.y = y;
      field.dataset.baseColor = baseColor;

      field.addEventListener("click", () => {
        console.log("CELL CLICK");

        if (gameOver) return;
        if (pendingPromotion) return;
        if (!isSelectable(cell, turn)) return;

        clearMoveHighlights();

        if (selectedField === field) {
          field.style.background = baseColor;
          selectedField = null;
          return;
        }

        if (selectedField) {
          selectedField.style.background =
            selectedField.dataset.baseColor;
        }

        field.style.background = "#f6f669";
        selectedField = field;

        fetch("/api/select", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ x, y })
        })
          .then(res => res.json())
          .then(data => {
            data.moves.forEach(([mx, my]) => {
              const targetField = document.querySelector(
                `[data-x="${mx}"][data-y="${my}"]`
              );
              if (targetField) {
                createMoveHighlight(targetField, x, y, turn);
              }
            });
          });
      });

      container.appendChild(field);

    });

  });
  renderSnakeSegments(currentSnake);
}


function clearSnakeSegments() {
    document.querySelectorAll(".snake-segment").forEach(el => el.remove());
  }
  

  

// ==================================================
// Initial Load
// ==================================================

fetch("/api/board")
  .then(res => res.json())
  .then(data => {
    updateFromServer(data);

  });


// ==================================================
// Restart
// ==================================================

document.getElementById("restartBtn").addEventListener("click", () => {
  document.getElementById("startMenu").style.display = "flex";
});


// ==================================================
// START MENU HANDLING
// ==================================================

document.querySelectorAll(".menuBtn").forEach(btn => {
  btn.addEventListener("click", () => {
    const mode = btn.dataset.mode;
    startGame(mode);
  });
});

function startGame(mode) {
  currentMode = mode;
  

  fetch("/api/start", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ mode })
  })
  .then(res => res.json())
  .then(data => {
    document.getElementById("startMenu").style.display = "none";
    console.log("START GAME", currentMode);
    updateFromServer(data);
  });
}


function updateTurnIndicator(turn) {
  const el = document.getElementById("turnPlayer");

  if (!turn) {
    el.textContent = "Game Over";
    el.className = "";
    return;
  }

  if (turn === "chess") {
    el.textContent = "Chess";
    el.className = "turn-chess";
  } else if (turn === "snake") {
    el.textContent = "Snake";
    el.className = "turn-snake";
  }
}


document.getElementById("overlayRestartBtn").addEventListener("click", () => {
  fetch("/api/restart", { method: "POST" })
    .then(res => res.json())
    .then(data => {
      document.getElementById("surrenderOverlay").classList.add("hidden");
      updateFromServer(data);
    });
});
