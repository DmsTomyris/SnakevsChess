from flask import Flask, render_template, jsonify, request

app = Flask(__name__)

# --------------------------------------------------
# Board & Snake State
# --------------------------------------------------

current_mode = "local"  # "local" | "vs_snake_ai" | "vs_chess_ai"

last_ai_decision = None


Bfield = [[None for _ in range(8)] for _ in range(8)]

snake = [
    (1, 5),  # Head
    (1, 6),
    (2, 6),
    (2, 5),
    (3, 5),
    (3, 6),
    (4, 6),
    (4, 5),
    (5, 5),
    (5, 6),
    (6, 6),
    (6, 5)
]



PIECE_VALUE = {
    "K": 1000,
    "D": 9,
    "T": 5,
    "L": 3,
    "S": 3,
    "B": 1
}

# --------------------------------------------------
# Directions
# --------------------------------------------------

DIRECTIONS_DIAGONAL = [(1,1), (-1,1), (1,-1), (-1,-1)]
DIRECTIONS_STRAIGHT = [(1,0), (-1,0), (0,1), (0,-1)]


current_turn = "chess"   # oder "snake"

# --------------------------------------------------
# Helper
# --------------------------------------------------

def piece(t):
    return {"type": t}

def in_bounds(x, y):
    return 0 <= x < 8 and 0 <= y < 8

def is_empty(board, x, y):
    return board[y][x] is None

def get_type(cell):
    return cell["type"] if cell else None

# --------------------------------------------------
# Initial Placement
# --------------------------------------------------

def place_figures():
    order = ["T", "S", "L", None, "K", "L", "S", "T"]
    for x, t in enumerate(order):
        if t is None:
            Bfield[0][x] = None
        else:
            Bfield[0][x] = piece(t)

    for x in range(8):
        Bfield[1][x] = piece("B")
    

    # Snake-König
    Bfield[7][3] = piece("X")

# --------------------------------------------------
# Snake Projection
# --------------------------------------------------
def manhattan(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def update_board_from_snake(board, snake):
    for y in range(8):
        for x in range(8):
            if board[y][x] and board[y][x]["type"] in ("H", "h"):
                board[y][x] = None

    hx, hy = snake[0]
    board[hy][hx] = piece("H")

    for x, y in snake[1:]:
        board[y][x] = piece("h")

# --------------------------------------------------
# Move Logic (Chess)
# --------------------------------------------------
def is_correct_turn(piece_type):
    if current_turn == "snake":
        return piece_type in ("H", "X")
    if current_turn == "chess":
        return piece_type in ("B", "T", "S", "L", "D", "K")
    return False


def pawn_moves(board, x, y):
    moves = []
    attacker = board[y][x]

    # -------------------------
    # Vorwärts ziehen
    # -------------------------

    # ein Feld vor
    if in_bounds(x, y + 1) and board[y + 1][x] is None:
        moves.append((x, y + 1))

        # zwei Felder vom Start
        if y == 1 and board[y + 2][x] is None:
            moves.append((x, y + 2))

    # -------------------------
    # Diagonal schlagen.
    # -------------------------

    for dx in (-1, 1):
        nx, ny = x + dx, y + 1

        if not in_bounds(nx, ny):
            continue

        target = board[ny][nx]

        if target and can_capture(attacker, target):
            moves.append((nx, ny))

    return moves


def bishop_moves(board, x, y):
    moves = []
    attacker = board[y][x]

    for dx, dy in DIRECTIONS_DIAGONAL:
        cx, cy = x + dx, y + dy

        while in_bounds(cx, cy):
            target = board[cy][cx]

            if target is None:
                moves.append((cx, cy))
            elif can_capture(attacker, target):
                moves.append((cx, cy))
                break
            else:
                break

            cx += dx
            cy += dy

    return moves


def rook_moves(board, x, y):
    moves = []
    attacker = board[y][x]

    for dx, dy in DIRECTIONS_STRAIGHT:
        cx, cy = x + dx, y + dy

        while in_bounds(cx, cy):
            target = board[cy][cx]

            if target is None:
                moves.append((cx, cy))
            elif can_capture(attacker, target):
                moves.append((cx, cy))
                break
            else:
                break

            cx += dx
            cy += dy

    return moves


def knight_moves(board, x, y):
    moves = []
    attacker = board[y][x]

    for dx, dy in [
        (1,2),(2,1),(-1,2),(-2,1),
        (1,-2),(2,-1),(-1,-2),(-2,-1)
    ]:
        nx, ny = x + dx, y + dy

        if not in_bounds(nx, ny):
            continue

        target = board[ny][nx]

        if target is None or can_capture(attacker, target):
            moves.append((nx, ny))

    return moves


def king_moves(board, x, y):
    moves = []
    attacker = board[y][x]

    for dx, dy in DIRECTIONS_STRAIGHT + DIRECTIONS_DIAGONAL:
        nx, ny = x + dx, y + dy

        if not in_bounds(nx, ny):
            continue

        target = board[ny][nx]

        if target is None or can_capture(attacker, target):
            moves.append((nx, ny))

    return moves


def queen_moves(board, x, y):
    return rook_moves(board, x, y) + bishop_moves(board, x, y)

# --------------------------------------------------
# Snake Logic
# --------------------------------------------------
def is_square_attacked_by_H(board, snake, x, y):
    if snake and snake[0]:
        hx, hy = snake[0]
        return (x, y) in snake_moves(board, hx, hy)
    return False


def is_square_attacked_by_X(board, x, y):
    x_pos = find_piece(board, "X")
    if x_pos:
        xx, yy = x_pos
        return (x, y) in queen_moves(board, xx, yy)
    return False


def is_square_attacked_by_snake(board, snake, x, y):
    # Für König: BEIDES zählt
    return (
        is_square_attacked_by_H(board, snake, x, y)
        or is_square_attacked_by_X(board, x, y)
    )

def snake_moves(board, x, y):
    moves = []
    attacker = board[y][x]   # Snake-Head ("H")

    for dx, dy in DIRECTIONS_STRAIGHT:
        nx, ny = x + dx, y + dy
        
        if not in_bounds(nx, ny):
            continue

        # darf nicht in den eigenen Körper laufen
        if (nx, ny) in snake:
            continue

        target = board[ny][nx]

        # leeres Feld → erlaubt
        if target is None:
            moves.append((nx, ny))

        # belegtes Feld → nur wenn Capture erlaubt
        elif can_capture(attacker, target):
            moves.append((nx, ny))

    return moves

def move_snake(snake, new_head):
    snake.insert(0, new_head)
    snake.pop()

def grow_snake(snake, new_head):
    snake.insert(0, new_head)

def get_snake_segments(snake):
    segments = []

    for i, (x, y) in enumerate(snake):
        prev_pos = snake[i - 1] if i > 0 else None
        next_pos = snake[i + 1] if i < len(snake) - 1 else None

        entry_dir = direction_from_to((x, y), prev_pos) if prev_pos else None
        exit_dir = direction_from_to((x, y), next_pos) if next_pos else None

        if prev_pos is None:
            role = "head"
        elif next_pos is None:
            role = "tail"
        else:
            role = "body"

        segment_type = snake_segment_type(role, entry_dir, exit_dir)

        segments.append({
            "x": x,
            "y": y,
            "role": role,
            "entry": entry_dir,
            "exit": exit_dir,
            "segment_type": segment_type
        })

    return segments

def snake_segment_type(role, entry, exit):
    print(entry)
    print(exit)
    # ----------------
    # HEAD
    # ----------------
    if role == "head":
        return f"HEAD_{exit}"

    # ----------------
    # TAIL
    # ----------------
    if role == "tail":
        return f"TAIL_{entry}"

    # ----------------
    # BODY
    # ----------------
    if role == "body":
        # Straight
        if entry == "UP" and exit == "DOWN" or entry == "DOWN" and exit == "UP" or entry == "LEFT" and exit == "RIGHT" or entry == "RIGHT" and exit == "LEFT":
            if entry in ("UP", "DOWN"):
                return "BODY_STRAIGHT_VERTICAL"
            if entry in ("LEFT", "RIGHT"):
                return "BODY_STRAIGHT_HORIZONTAL"

        # Curve
        return f"BODY_CURVE_{entry}_{exit}"

    return "UNKNOWN"



def direction_from_to(a, b):
    ax, ay = a
    bx, by = b

    if bx == ax and by == ay - 1:
        return "UP"
    if bx == ax and by == ay + 1:
        return "DOWN"
    if bx == ax - 1 and by == ay:
        return "LEFT"
    if bx == ax + 1 and by == ay:
        return "RIGHT"

    return None


# --------------------------------------------------
# Move Dispatcher
# --------------------------------------------------

def get_moves(board, x, y):
    cell = board[y][x]
    if not cell:
        return []

    t = cell["type"]

    return {
        "B": pawn_moves,
        "L": bishop_moves,
        "T": rook_moves,
        "S": knight_moves,
        "D": queen_moves,
        "K": king_moves,
        "X": queen_moves,
        "H": snake_moves
    }.get(t, lambda *_: [])(board, x, y)


def can_capture(attacker, target):
    if attacker is None or target is None:
        return False

    a = attacker["type"]
    t = target["type"]

    # --------------------------------
    # Snake darf Snake-König NIE schlagen
    # --------------------------------
    if a in ("H", "h") and t == "X":
        return False

    # --------------------------------
    # Weiße Figuren dürfen nur Snake-König schlagen
    # --------------------------------
    if a in ("B", "T", "S", "L", "D", "K"):
        return t == "X"

    # --------------------------------
    # Snake-König darf weiße Figuren schlagen
    # --------------------------------
    if a == "X":
        return t in ("B", "T", "S", "L", "D", "K")

    # --------------------------------
    # Snake-Head frisst alles andere
    # --------------------------------
    if a == "H":
        return True

    return False


def reset_game():
    global Bfield, snake

    Bfield = [[None for _ in range(8)] for _ in range(8)]
    snake = [
    (1, 5),  # Head
    (1, 6),
    (2, 6),
    (2, 5),
    (3, 5),
    (3, 6),
    (4, 6),
    (4, 5),
    (5, 5),
    (5, 6),
    (6, 6),
    (6, 5)
]

    place_figures()
    update_board_from_snake(Bfield, snake)
    global current_turn
    current_turn = "chess"

    print("GAME RESET")


def needs_promotion(cell, y):
    return cell["type"] == "B" and y == 7





##Snake-KI##

def snake_ai_surrender(reason="unknown"):
    global current_turn
    print(f"SNAKE AI SURRENDER – reason: {reason}")
    current_turn = None
    global last_ai_decision

    last_ai_decision = {
        "surrender": True,
        "message": "I surrender. I saw no way out."
    }
    return {
        "surrender": True,
        "message": "I surrender. I saw no way out."}

def is_square_attacked_by_chess(board, x, y):
    for yy in range(8):
        for xx in range(8):
            cell = board[yy][xx]
            if not cell:
                continue
            if cell["type"] not in ("B", "T", "S", "L", "D", "K"):
                continue
            if (x, y) in get_moves(board, xx, yy):
                return True
    return False

def simulate_snake_move(board, snake, new_head):
    # Deep copy board WITHOUT snake
    new_board = [[cell for cell in row] for row in board]

    # Remove all snake parts explicitly
    for y in range(8):
        for x in range(8):
            if new_board[y][x] and new_board[y][x]["type"] in ("H", "h"):
                new_board[y][x] = None

    new_snake = snake[:]

    hx, hy = new_head
    target = new_board[hy][hx]

    if target:
        new_snake.insert(0, new_head)   # grow
    else:
        new_snake.insert(0, new_head)
        new_snake.pop()                 # tail moves!

    # Rebuild snake fully
    new_board[hy][hx] = {"type": "H"}
    for x, y in new_snake[1:]:
        new_board[y][x] = {"type": "h"}

    return new_board, new_snake


def simulate_x_move(board, fx, fy, tx, ty):
    new_board = [row[:] for row in board]

    cell = new_board[fy][fx]
    new_board[fy][fx] = None
    new_board[ty][tx] = cell

    return new_board

def choose_snake_ai_move(board, snake):
    try:
        if not snake or not snake[0]:
            return None
        hx, hy = snake[0]

        # ==================================================
        # 1. Sofort: König schlagen?
        # ==================================================
        for nx, ny in snake_moves(board, hx, hy):
            target = board[ny][nx]
            if target and target["type"] == "K":
                return {"piece": "H", "from": (hx, hy), "to": (nx, ny)}

        # ==================================================
        # 2. X in Gefahr? → X retten
        # ==================================================
        # Position von X finden
        x_pos = None
        for y in range(8):
            for x in range(8):
                if board[y][x] and board[y][x]["type"] == "X":
                    x_pos = (x, y)
                    break
            if x_pos:
                break

        if x_pos:
            x, y = x_pos
            if is_square_attacked_by_chess(board, x, y):
                safe_moves = []
                for tx, ty in queen_moves(board, x, y):
                    test_board = simulate_x_move(board, x, y, tx, ty)
                    if not is_square_attacked_by_chess(test_board, tx, ty):
                        safe_moves.append((tx, ty))

                if safe_moves:
                    return {"piece": "X", "from": (x, y), "to": safe_moves[0]}

        # ==================================================
        # 3. Snake nur bewegen, wenn danach:
        #    - Snake weiter Züge hat
        #    - UND X NICHT angreifbar wird (sofern vermeidbar)
        # ==================================================
        valid_snake_moves = []

        # Position von X im aktuellen Board bestimmen
        x_pos = None
        for yy in range(8):
            for xx in range(8):
                if board[yy][xx] and board[yy][xx]["type"] == "X":
                    x_pos = (xx, yy)
                    break
            if x_pos:
                break

        for nx, ny in snake_moves(board, hx, hy):
            sim_board, sim_snake = simulate_snake_move(board, snake, (nx, ny))

            # 3a) Snake muss danach noch Bewegungen haben
            shx, shy = sim_snake[0]
            if not snake_moves(sim_board, shx, shy):
                continue

            # 3b) Snake-Zug darf X nicht exponieren
            if x_pos:
                sx, sy = x_pos
                if is_square_attacked_by_chess(sim_board, sx, sy):
                    # Dieser Snake-Zug öffnet eine Angriffslinie auf X → VERBOTEN
                    continue

            valid_snake_moves.append((nx, ny))

        # ==================================================
        # 4. Schlagen mit Priorität
        # ==================================================
        capture_candidates = []

        # Snake captures
        for nx, ny in valid_snake_moves:
            target = board[ny][nx]
            if target and target["type"] in PIECE_VALUE:
                capture_candidates.append((
                    PIECE_VALUE[target["type"]],
                    "H",
                    (hx, hy),
                    (nx, ny)
                ))

        # X captures
        if x_pos:
            x, y = x_pos
            for tx, ty in queen_moves(board, x, y):
                target = board[ty][tx]
                if target and target["type"] in PIECE_VALUE:
                    test_board = simulate_x_move(board, x, y, tx, ty)
                    if not is_square_attacked_by_chess(test_board, tx, ty):
                        capture_candidates.append((
                            PIECE_VALUE[target["type"]],
                            "X",
                            (x, y),
                            (tx, ty)
                        ))

        if capture_candidates:
            capture_candidates.sort(reverse=True, key=lambda x: x[0])
            _, piece, frm, to = capture_candidates[0]
            return {"piece": piece, "from": frm, "to": to}

        # ==================================================
        # 5. Bewegung Richtung Gegner
        # ==================================================
        if valid_snake_moves:
            king_pos = None
            other_targets = []

            for yy in range(8):
                for xx in range(8):
                    cell = board[yy][xx]
                    if not cell:
                        continue
                    t = cell["type"]
                    if t == "K":
                        king_pos = (xx, yy)
                    elif t in PIECE_VALUE:
                        other_targets.append((xx, yy))

            def dist(a, b):
                return abs(a[0]-b[0]) + abs(a[1]-b[1])

            # 5a) Primär: auf König zu
            if king_pos:
                best_move = min(valid_snake_moves, key=lambda m: dist(m, king_pos))
                return {"piece": "H", "from": (hx, hy), "to": best_move}

            # 5b) Sekundär: auf nächste Figur zu
            if other_targets:
                best_move = min(
                    valid_snake_moves,
                    key=lambda m: min(dist(m, t) for t in other_targets)
                )
                return {"piece": "H", "from": (hx, hy), "to": best_move}

            # 5c) Letzter Fallback: irgendein gültiger Move
            return {"piece": "H", "from": (hx, hy), "to": valid_snake_moves[0]}

        # Kein valid_snake_moves → ggf. trotzdem irgendein legaler Snake-Move
        legal = snake_moves(board, hx, hy)
        if legal:
            return {"piece": "H", "from": (hx, hy), "to": legal[0]}

        return None
    
    except Exception as e:
        print("SNAKE AI DECISION ERROR:", e)
        return None


def execute_snake_ai_move():
    global current_turn, Bfield, snake

    try:
        decision = choose_snake_ai_move(Bfield, snake)

        # -----------------------------
        # VALIDATION
        # -----------------------------
        if not isinstance(decision, dict):
            snake_ai_surrender("decision not dict")
            return

        if not all(k in decision for k in ("piece", "from", "to")):
            snake_ai_surrender("decision missing keys")
            return

        piece = decision["piece"]
        fx, fy = decision["from"]
        tx, ty = decision["to"]

        if piece not in ("H", "X"):
            snake_ai_surrender(f"invalid piece {piece}")
            return

        if not (0 <= fx < 8 and 0 <= fy < 8 and 0 <= tx < 8 and 0 <= ty < 8):
            snake_ai_surrender("coordinates out of bounds")
            return

        print(f"SNAKE AI MOVE EXECUTE: {piece} {fx,fy} -> {tx,ty}")

        # -------------------------------------------------
        # Snake Head Move
        # -------------------------------------------------
        if piece == "H":
            target = Bfield[ty][tx]

            if target and target["type"] == "K":
                grow_snake(snake, (tx, ty))
                update_board_from_snake(Bfield, snake)
                current_turn = None
                print("GAME OVER – Snake AI wins")
                return

            if target:
                grow_snake(snake, (tx, ty))
            else:
                move_snake(snake, (tx, ty))

            update_board_from_snake(Bfield, snake)
            switch_turn()
            return

        # -------------------------------------------------
        # Snake King Move (X)
        # -------------------------------------------------
        if piece == "X":
            cell = Bfield[fy][fx]
            if not cell or cell["type"] != "X":
                snake_ai_surrender("X not at from-position")
                return

            target = Bfield[ty][tx]

            if target and target["type"] == "K":
                Bfield[ty][tx] = cell
                Bfield[fy][fx] = None
                current_turn = None
                print("GAME OVER – Snake AI wins")
                return

            Bfield[ty][tx] = cell
            Bfield[fy][fx] = None
            switch_turn()
            return

        # SHOULD NEVER REACH HERE
        snake_ai_surrender("fell through execute")

    except Exception as e:
        snake_ai_surrender(f"exception: {e}")


##Chess KI
def find_piece(board, t):
    for y in range(8):
        for x in range(8):
            if board[y][x] and board[y][x]["type"] == t:
                return (x, y)
    return None


def deep_copy_board(board):
    # Zellen sind dicts; wir kopieren flach (typ reicht), da wir nie nested mutieren.
    return [[(cell.copy() if isinstance(cell, dict) else None) for cell in row] for row in board]


def is_square_attacked_by_snake(board, snake, x, y):
    # 1) Snake Head attack: kann H nächstes ziehen/capturen?
    if snake and snake[0]:
        hx, hy = snake[0]
        if (x, y) in snake_moves(board, hx, hy):
            return True

    # 2) Snake King X attack: kann X dorthin ziehen (queen-like)?
    x_pos = find_piece(board, "X")
    if x_pos:
        xx, yy = x_pos
        if (x, y) in queen_moves(board, xx, yy):
            return True

    return False


def is_orth_adjacent(a, b):
    ax, ay = a
    bx, by = b
    return abs(ax - bx) + abs(ay - by) == 1


def simulate_chess_move(board, fx, fy, tx, ty):
    nb = deep_copy_board(board)
    piece = nb[fy][fx]
    nb[fy][fx] = None
    nb[ty][tx] = piece

    # Auto-Promotion in Simulation: Pawn reaching last rank -> Queen ("D")
    if piece and piece["type"] == "B" and ty == 7:
        nb[ty][tx] = {"type": "D"}

    return nb


def chess_can_recapture_x_on_square(board_after_x_capture, x_square, exclude_pos=None):
    """
    board_after_x_capture: Board-Zustand, in dem X auf x_square steht (weil X dort 'captured' hat).
    Wir prüfen, ob irgendeine WEISSE Figur (außer exclude_pos) X schlagen kann.
    Das passt zu deinem can_capture(): Chess kann nur X schlagen. :contentReference[oaicite:2]{index=2}
    """
    tx, ty = x_square

    for y in range(8):
        for x in range(8):
            if exclude_pos and (x, y) == exclude_pos:
                continue
            cell = board_after_x_capture[y][x]
            if not cell:
                continue
            if cell["type"] not in ("B", "T", "S", "L", "D", "K"):
                continue

            if (tx, ty) in get_moves(board_after_x_capture, x, y):
                return True

    return False



def king_has_safe_escape(board, snake):
    k_pos = find_piece(board, "K")
    if not k_pos:
        return False

    kx, ky = k_pos

    for tx, ty in get_moves(board, kx, ky):
        # König zieht testweise
        nb = simulate_chess_move(board, kx, ky, tx, ty)

        # Nach dem Zug darf das Zielfeld nicht von Snake angreifbar sein
        if not is_square_attacked_by_snake(nb, snake, tx, ty):
            return True

    return False


def king_escape_possible(board, snake, depth):
    """
    Existenzprüfung:
    Gibt es einen Pfad (Chess K-Zug ↔ Snake Antwort),
    so dass der König bis depth >= 0 NIE angegriffen wird?
    """

    if depth == 0:
        return True

    k_pos = find_piece(board, "K")
    if not k_pos:
        return False

    kx, ky = k_pos

    # König darf aktuell nicht angegriffen sein
    if is_square_attacked_by_snake(board, snake, kx, ky):
        return False

    # Alle möglichen Königszüge
    for tx, ty in get_moves(board, kx, ky):
        # König zieht
        board_after_king = simulate_chess_move(board, kx, ky, tx, ty)

        # Zielfeld muss sicher sein
        if is_square_attacked_by_snake(board_after_king, snake, tx, ty):
            continue

        # Snake antwortet
        snake_decision = choose_snake_ai_move(board_after_king, snake)

        if snake_decision:
            sb, ss = board_after_king, snake

            if snake_decision["piece"] == "H":
                sb, ss = simulate_snake_move(sb, ss, snake_decision["to"])
            elif snake_decision["piece"] == "X":
                fx, fy = snake_decision["from"]
                tx2, ty2 = snake_decision["to"]
                sb = simulate_x_move(sb, fx, fy, tx2, ty2)
        else:
            sb, ss = board_after_king, snake

        # Rekursiv tiefer prüfen
        if king_escape_possible(sb, ss, depth - 1):
            return True

    return False


def chess_can_capture_x(board):
    x_pos = find_piece(board, "X")
    if not x_pos:
        return False
    tx, ty = x_pos

    for y in range(8):
        for x in range(8):
            cell = board[y][x]
            if not cell:
                continue
            if cell["type"] not in ("B", "T", "S", "L", "D", "K"):
                continue
            if (tx, ty) in get_moves(board, x, y):
                return True
    return False

def simulate_best_snake_reply(board_after_chess, snake):
    """
    Nutzt deine Snake-KI als Antwortmodell und simuliert genau 1 Snake-Zug.
    Return: (sb, ss, snake_decision)
    """
    snake_decision = choose_snake_ai_move(board_after_chess, snake)

    if not snake_decision:
        return board_after_chess, snake, None

    sb = board_after_chess
    ss = snake

    if snake_decision["piece"] == "H":
        sb, ss = simulate_snake_move(sb, ss, snake_decision["to"])
    elif snake_decision["piece"] == "X":
        fx, fy = snake_decision["from"]
        tx2, ty2 = snake_decision["to"]
        sb = simulate_x_move(sb, fx, fy, tx2, ty2)

    return sb, ss, snake_decision



def evaluate_chess_position(board, snake):
    # Terminal
    if not find_piece(board, "X"):
        return 100_000

    score = 0

    # Königssicherheit (weich, hart kommt vorher!)
    k_pos = find_piece(board, "K")
    if not k_pos:
        return -100_000

    kx, ky = k_pos
    if is_square_attacked_by_snake(board, snake, kx, ky):
        score -= 50_000

    # Figuren nicht verschenken (H frisst alles)
    if snake and snake[0]:
        hx, hy = snake[0]
        for ax, ay in snake_moves(board, hx, hy):
            cell = board[ay][ax]
            if cell and cell["type"] in ("B", "T", "S", "L", "D"):
                score -= 3_000

    # Druck auf X
    if chess_can_capture_x(board):
        score += 20_000

    x_pos = find_piece(board, "X")
    if x_pos:
        xx, yy = x_pos
        for y in range(8):
            for x in range(8):
                cell = board[y][x]
                if cell and cell["type"] in ("B", "T", "S", "L", "D"):
                    score -= (abs(x - xx) + abs(y - yy)) * 10

    return score


def king_survives_rounds(board, snake, rounds):
    if rounds == 0:
        return True

    k_pos = find_piece(board, "K")
    if not k_pos:
        return False

    kx, ky = k_pos

    # König darf JETZT nicht von H oder X bedroht sein
    if is_square_attacked_by_snake(board, snake, kx, ky):
        return False

    for tx, ty in get_moves(board, kx, ky):
        board_after_k = simulate_chess_move(board, kx, ky, tx, ty)

        # Zielfeld darf NICHT von H oder X bedroht sein
        if is_square_attacked_by_snake(board_after_k, snake, tx, ty):
            continue

        snake_decision = choose_snake_ai_move(board_after_k, snake)

        sb, ss = board_after_k, snake
        if snake_decision:
            if snake_decision["piece"] == "H":
                sb, ss = simulate_snake_move(sb, ss, snake_decision["to"])
            elif snake_decision["piece"] == "X":
                fx, fy = snake_decision["from"]
                tx2, ty2 = snake_decision["to"]
                sb = simulate_x_move(sb, fx, fy, tx2, ty2)

        if king_survives_rounds(sb, ss, rounds - 1):
            return True

    return False


def chess_ai_surrender(reason="no way out"):
    global current_turn
    current_turn = None
    global last_ai_decision

    last_ai_decision = {
        "surrender": True,
        "message": "I surrender. I saw no way out."
    }
    return {
        "surrender": True,
        "message": "I surrender. I saw no way out."
    }
def choose_chess_ai_move(board, snake):
    candidates = []

    for y in range(8):
        for x in range(8):
            cell = board[y][x]
            if not cell or cell["type"] not in ("B","T","S","L","D","K"):
                continue

            for tx, ty in get_moves(board, x, y):
                # 1) Chess-Zug simulieren
                board_after = simulate_chess_move(board, x, y, tx, ty)

                # Sofortiger Sieg
                if not find_piece(board_after, "X"):
                    return {"from": (x, y), "to": (tx, ty)}

                # 2) Snake antwortet
                sb, ss, _ = simulate_best_snake_reply(board_after, snake)
                if ss and ss[0]:
                    hx, hy = ss[0]
                    h_reach = set(snake_moves(sb, hx, hy))

                    illegal = False
                    for (ax, ay) in h_reach:
                        cell = sb[ay][ax]
                        if cell and cell["type"] in ("B", "T", "S", "L", "D"):
                            illegal = True
                            break

                    if illegal:
                        continue
                # 3) K muss existieren & jetzt sicher sein
                k_pos = find_piece(sb, "K")
                if not k_pos:
                    continue
                kx, ky = k_pos
                if is_square_attacked_by_snake(sb, ss, kx, ky):
                    continue

                # 4) 🔴 ZENTRALE REGEL:
                # König muss mindestens 5 Runden überleben
                if not king_survives_rounds(sb, ss, rounds=5):
                    continue

                # 5) Bewertung
                score = evaluate_chess_position(sb, ss)
                candidates.append((score, (x, y), (tx, ty)))

    if not candidates:
        return {"surrender": True, "reason": "king cannot survive 5 rounds"}

    candidates.sort(reverse=True, key=lambda c: c[0])
    _, frm, to = candidates[0]
    return {"from": frm, "to": to}


def king_distance(a, b):
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def execute_chess_ai_move():
    global current_turn, Bfield, snake

    try:
        decision = choose_chess_ai_move(Bfield, snake)

        if not isinstance(decision, dict):
            chess_ai_surrender("decision not dict")
            return

        if decision.get("surrender"):
            chess_ai_surrender(decision.get("reason", "surrender"))
            return

        if "from" not in decision or "to" not in decision:
            chess_ai_surrender("missing from/to")
            return

        fx, fy = decision["from"]
        tx, ty = decision["to"]

        if not (0 <= fx < 8 and 0 <= fy < 8 and 0 <= tx < 8 and 0 <= ty < 8):
            chess_ai_surrender("coords out of bounds")
            return

        cell = Bfield[fy][fx]
        if not cell or cell["type"] not in ("B", "T", "S", "L", "D", "K"):
            chess_ai_surrender("no chess piece at from")
            return

        if (tx, ty) not in get_moves(Bfield, fx, fy):
            chess_ai_surrender("illegal move selected")
            return

        target = Bfield[ty][tx]

        # capturing X wins for chess
        if target and target["type"] == "X":
            Bfield[ty][tx] = cell
            Bfield[fy][fx] = None
            current_turn = None
            return

        # normal move
        Bfield[ty][tx] = cell
        Bfield[fy][fx] = None

        # autopromotion for AI (optional, consistent with your sim)
        if cell["type"] == "B" and ty == 7:
            Bfield[ty][tx] = {"type": "D"}
        k_pos = find_piece(Bfield, "K")
        h_pos = find_piece(Bfield, "H")
        if k_pos and h_pos:
            dist = king_distance(k_pos, h_pos)
            print(
                f"[CHESS AI] H ist auf Feld {h_pos}, "
                f"K ist auf Feld {k_pos}, "
                f"H ist noch {dist} Züge von K entfernt."
            )
        switch_turn()

    except Exception as e:
        chess_ai_surrender(f"exception: {e}")








def switch_turn():
    global current_turn
    print("mulm")
    if current_turn not in ("snake", "chess"):
        return  # Game Over oder ungültiger Zustand
    
    current_turn = "snake" if current_turn == "chess" else "chess"
    
    if current_mode == "vs_snake_ai" and current_turn == "snake":
        print("mulm")
        print("SNAKE AI MOVE:", choose_snake_ai_move(Bfield, snake))
        execute_snake_ai_move()
        
    if current_mode == "vs_chess_ai" and current_turn =="chess":
        execute_chess_ai_move()


# --------------------------------------------------
# Init
# --------------------------------------------------

place_figures()
update_board_from_snake(Bfield, snake)

# --------------------------------------------------
# Routes
# --------------------------------------------------

@app.route("/api/restart", methods=["POST"])
def restart():
    global current_mode, current_turn

    

    
    
    reset_game()
    global last_ai_decision
    last_ai_decision = None
    
    if current_mode == "vs_chess_ai":
        current_turn = "snake"
    return jsonify({
        "board": Bfield,
        "snake": get_snake_segments(snake),
        "game_over": False,
        "turn": current_turn
    })

@app.route("/api/promote", methods=["POST"])
def promote():
    global current_turn
    data = request.json
    x, y = data["x"], data["y"]
    choice = data["type"]

    cell = Bfield[y][x]

    print("PROMOTE DEBUG")
    print("x,y:", x, y)
    print("cell:", cell)
    print("row content:", Bfield[6])
    
    if not cell or cell["type"] != "B":
        return jsonify({"error": "No pawn to promote"}), 400

    if choice not in ("D", "T", "L", "S"):
        return jsonify({"error": "Invalid promotion"}), 400

    Bfield[y][x] = { "type": choice }
    
    switch_turn()

    print(f"PAWN PROMOTED to {choice} at ({x},{y})")

    
    if cell["type"] != "B" or y != 7:
        return jsonify({"error": "Invalid promotion square"}), 400

    return jsonify({
        "board": Bfield,
        "snake": get_snake_segments(snake),
        "turn": current_turn
    })
    




@app.route("/")
def index():
    return render_template("index.html")



@app.route("/api/start", methods=["POST"])
def start_game():
    global current_mode, current_turn

    data = request.json
    current_mode = data.get("mode", "local")
    
    global last_ai_decision
    last_ai_decision = None
    reset_game()

    print("GAME MODE:", current_mode)
    if current_mode == "vs_chess_ai":
        current_turn = "snake"
    return jsonify({
        "board": Bfield,
        "snake": get_snake_segments(snake),
        "turn": current_turn,
        "mode": current_mode
    })


@app.route("/api/board")
def get_board():
    global last_ai_decision
    payload = {
        "board": Bfield,
        "turn": current_turn,
        "snake": get_snake_segments(snake)
    }

    if last_ai_decision and last_ai_decision.get("surrender"):
        payload["surrender"] = True
        payload["message"] = last_ai_decision.get("message", "I surrender. I saw no way out.")

    return jsonify(payload)


@app.route("/api/select", methods=["POST"])
def select():
    data = request.json
    x, y = data["x"], data["y"]
    return jsonify({
        "piece": Bfield[y][x],
        "moves": get_moves(Bfield, x, y)
    })

@app.route("/api/move", methods=["POST"])
def move():
    global current_turn
    global last_ai_decision

    # ---------------------------------------------
    # KI hat bereits surrendered → sofort melden
    # ---------------------------------------------
    if last_ai_decision and last_ai_decision.get("surrender"):
        return jsonify({
            "surrender": True,
            "message": last_ai_decision.get(
                "message", "I surrender. I saw no way out."
            ),
            "board": Bfield,
            "snake": get_snake_segments(snake)
        })

    data = request.json
    fx, fy = data["from"]["x"], data["from"]["y"]
    tx, ty = data["to"]["x"], data["to"]["y"]

    cell = Bfield[fy][fx]
    if not cell:
        return jsonify({"board": None})

    t = cell["type"]

    
    
    # Bauer zieht auf die letzte Reihe
    if cell["type"] == "B" and ty == 7:
        Bfield[ty][tx] = cell
        Bfield[fy][fx] = None

        print("PAWN PROMOTION REQUIRED")

        return jsonify({
            "board": Bfield,
            "snake": get_snake_segments(snake),
            "promotion": {
                "x": tx,
                "y": ty,
                "options": ["D", "T", "L", "S"]
            },
            "turn": current_turn
        })


    if not is_correct_turn(t):
        return jsonify({"board": None})
    # -------------------------------------------------
    # SNAKE MOVE
    # -------------------------------------------------
    if t == "H":
        if (tx, ty) not in snake_moves(Bfield, fx, fy):
            return jsonify({"board": None})

        target = Bfield[ty][tx]
        capture = target is not None

        # Snake frisst weißen König → Game Over
        if target and target["type"] == "K":
            grow_snake(snake, (tx, ty))
            update_board_from_snake(Bfield, snake)

            return jsonify({
                "board": Bfield,
                "snake": get_snake_segments(snake),
                "game_over": True,
                "winner": "snake",
                "capture": capture
            })

        # normales Fressen
        if target:
            grow_snake(snake, (tx, ty))
        else:
            move_snake(snake, (tx, ty))

        update_board_from_snake(Bfield, snake)
        print(f"MOVE: {cell['type']} von ({fx},{fy}) nach ({tx},{ty})")

        switch_turn()

        # KI kann während switch_turn() surrendered haben
        if last_ai_decision and last_ai_decision.get("surrender"):
            return jsonify({
                "surrender": True,
                "message": last_ai_decision.get("message", "I surrender. I saw no way out."),
                "board": Bfield,
                "snake": get_snake_segments(snake),
                "turn": current_turn
            })

        return jsonify({
            "board": Bfield,
            "snake": get_snake_segments(snake),
            "game_over": False,
            "turn": current_turn,
            "capture": capture
        })

        
    # -------------------------------------------------
    # CHESS / SNAKE-KING MOVE
    # -------------------------------------------------
    if (tx, ty) not in get_moves(Bfield, fx, fy):
        return jsonify({"board": None})

    target = Bfield[ty][tx]
    capture = target is not None

    # Weiß schlägt Snake-König → Game Over (Chess gewinnt)
    if target and target["type"] == "X":
        Bfield[ty][tx] = cell
        Bfield[fy][fx] = None
        print("GAME OVER – Chess schlägt Snake-König (X)")

        return jsonify({
            "board": Bfield,
            "snake": get_snake_segments(snake),
            "game_over": True,
            "winner": "chess",
            "capture": capture
        })
        
    if target and target["type"] == "K":
        Bfield[ty][tx] = cell
        Bfield[fy][fx] = None
        print("GAME OVER – Snake schlägt König (K)")

        return jsonify({
            "board": Bfield,
            "snake": get_snake_segments(snake),
            "game_over": True,
            "winner": "snake",
            "capture": capture
        })    
    
    # normales Ziehen (oder erlaubtes Nicht-Capture)
    Bfield[ty][tx] = cell
    Bfield[fy][fx] = None
    print(f"MOVE: {cell['type']} von ({fx},{fy}) nach ({tx},{ty})")
    
    switch_turn()

    if last_ai_decision and last_ai_decision.get("surrender"):
        return jsonify({
            "surrender": True,
            "message": last_ai_decision.get("message", "I surrender. I saw no way out."),
            "board": Bfield,
            "snake": get_snake_segments(snake),
            "turn": current_turn
        })

    return jsonify({
        "board": Bfield,
        "snake": get_snake_segments(snake),
        "game_over": False,
        "turn": current_turn,
        "capture": capture
    })



# --------------------------------------------------

if __name__ == "__main__":
    app.run(debug=True)
