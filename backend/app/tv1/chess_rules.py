"""Chess rules helper for TV1 assessment validation.

Uses ``python-chess`` when installed; otherwise falls back to a complete
pure-Python implementation supporting FEN parsing, legal move generation
(including pins, king safety, castling, en passant, promotions), UCI apply,
check/checkmate detection, and basic SAN formatting.
"""

from __future__ import annotations

from dataclasses import dataclass
import re

try:
    import chess as _pychess  # type: ignore
except ImportError:  # pragma: no cover - exercised when python-chess is absent
    _pychess = None

UCI_RE = re.compile(r"^[a-h][1-8][a-h][1-8][qrbn]?$")

FILES = "abcdefgh"
RANKS = "12345678"

KNIGHT_DELTAS = [(-2, -1), (-2, 1), (-1, -2), (-1, 2), (1, -2), (1, 2), (2, -1), (2, 1)]
KING_DELTAS = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]
BISHOP_DIRS = [(-1, -1), (-1, 1), (1, -1), (1, 1)]
ROOK_DIRS = [(-1, 0), (1, 0), (0, -1), (0, 1)]


def position_group(fen: str) -> str:
    """Return canonical position group (first 4 FEN fields)."""
    parts = fen.strip().split()
    if len(parts) < 4:
        raise ValueError(f"Invalid FEN: {fen!r}")
    return " ".join(parts[:4])


@dataclass
class _BoardState:
    board: list[list[str | None]]  # [rank 0..7 (1..8)][file 0..7 (a..h)]
    turn: str  # 'w' or 'b'
    castling: str  # subset of 'KQkq' or '-'
    ep: str  # e.g. 'e3' or '-'
    halfmove: int
    fullmove: int

    @classmethod
    def from_fen(cls, fen: str) -> "_BoardState":
        parts = fen.strip().split()
        if len(parts) != 6:
            raise ValueError(f"FEN must have 6 fields, got {len(parts)}: {fen!r}")
        rows = parts[0].split("/")
        if len(rows) != 8:
            raise ValueError(f"FEN board must have 8 ranks: {fen!r}")
        board: list[list[str | None]] = [[None] * 8 for _ in range(8)]
        for r_idx, row_str in enumerate(rows):
            rank = 7 - r_idx
            file_i = 0
            for ch in row_str:
                if ch.isdigit():
                    file_i += int(ch)
                elif ch in "PNBRQKpnbrqk":
                    if file_i >= 8:
                        raise ValueError(f"FEN rank overflow: {row_str!r}")
                    board[rank][file_i] = ch
                    file_i += 1
                else:
                    raise ValueError(f"Invalid FEN piece char: {ch!r}")
            if file_i != 8:
                raise ValueError(f"FEN rank incomplete: {row_str!r}")
        turn = parts[1]
        if turn not in ("w", "b"):
            raise ValueError(f"Invalid active color: {turn!r}")
        castling = parts[2]
        if castling != "-" and any(c not in "KQkq" for c in castling):
            raise ValueError(f"Invalid castling rights: {castling!r}")
        ep = parts[3]
        if ep != "-" and (len(ep) != 2 or ep[0] not in FILES or ep[1] not in ("3", "6")):
            raise ValueError(f"Invalid en passant square: {ep!r}")
        try:
            halfmove = int(parts[4])
            fullmove = int(parts[5])
        except ValueError as exc:
            raise ValueError(f"Invalid move clock in FEN: {fen!r}") from exc
        if halfmove < 0 or fullmove < 1:
            raise ValueError(f"Invalid clock values in FEN: {fen!r}")
        return cls(board=board, turn=turn, castling=castling, ep=ep, halfmove=halfmove, fullmove=fullmove)

    def to_fen(self) -> str:
        ranks: list[str] = []
        for rank in range(7, -1, -1):
            empty = 0
            row_parts: list[str] = []
            for file_i in range(8):
                piece = self.board[rank][file_i]
                if piece is None:
                    empty += 1
                else:
                    if empty:
                        row_parts.append(str(empty))
                        empty = 0
                    row_parts.append(piece)
            if empty:
                row_parts.append(str(empty))
            ranks.append("".join(row_parts))
        castling = self.castling if self.castling else "-"
        return f"{'/'.join(ranks)} {self.turn} {castling} {self.ep} {self.halfmove} {self.fullmove}"

    def copy(self) -> "_BoardState":
        return _BoardState(
            board=[row[:] for row in self.board],
            turn=self.turn,
            castling=self.castling,
            ep=self.ep,
            halfmove=self.halfmove,
            fullmove=self.fullmove,
        )

    def find_king(self, color: str) -> tuple[int, int]:
        target = "K" if color == "w" else "k"
        for r in range(8):
            for f in range(8):
                if self.board[r][f] == target:
                    return r, f
        raise ValueError(f"Missing king for color {color}")

    def is_square_attacked(self, tr: int, tf: int, by_color: str) -> bool:
        # Pawn attacks
        if by_color == "w":
            for df in (-1, 1):
                sr, sf = tr - 1, tf + df
                if 0 <= sr < 8 and 0 <= sf < 8 and self.board[sr][sf] == "P":
                    return True
        else:
            for df in (-1, 1):
                sr, sf = tr + 1, tf + df
                if 0 <= sr < 8 and 0 <= sf < 8 and self.board[sr][sf] == "p":
                    return True

        # Knight attacks
        knight = "N" if by_color == "w" else "n"
        for dr, df in KNIGHT_DELTAS:
            sr, sf = tr + dr, tf + df
            if 0 <= sr < 8 and 0 <= sf < 8 and self.board[sr][sf] == knight:
                return True

        # King attacks
        king = "K" if by_color == "w" else "k"
        for dr, df in KING_DELTAS:
            sr, sf = tr + dr, tf + df
            if 0 <= sr < 8 and 0 <= sf < 8 and self.board[sr][sf] == king:
                return True

        # Bishop / Queen diagonal attacks
        bishop = "B" if by_color == "w" else "b"
        queen = "Q" if by_color == "w" else "q"
        for dr, df in BISHOP_DIRS:
            sr, sf = tr + dr, tf + df
            while 0 <= sr < 8 and 0 <= sf < 8:
                piece = self.board[sr][sf]
                if piece is not None:
                    if piece in (bishop, queen):
                        return True
                    break
                sr += dr
                sf += df

        # Rook / Queen orthogonal attacks
        rook = "R" if by_color == "w" else "r"
        for dr, df in ROOK_DIRS:
            sr, sf = tr + dr, tf + df
            while 0 <= sr < 8 and 0 <= sf < 8:
                piece = self.board[sr][sf]
                if piece is not None:
                    if piece in (rook, queen):
                        return True
                    break
                sr += dr
                sf += df

        return False

    def in_check(self, color: str) -> bool:
        kr, kf = self.find_king(color)
        enemy = "b" if color == "w" else "w"
        return self.is_square_attacked(kr, kf, enemy)

    @staticmethod
    def _is_own(piece: str | None, color: str) -> bool:
        if piece is None:
            return False
        return piece.isupper() if color == "w" else piece.islower()

    @staticmethod
    def _is_enemy(piece: str | None, color: str) -> bool:
        if piece is None:
            return False
        return piece.islower() if color == "w" else piece.isupper()

    def _pseudo_legal_moves(self) -> list[tuple[int, int, int, int, str]]:
        moves: list[tuple[int, int, int, int, str]] = []
        color = self.turn
        enemy = "b" if color == "w" else "w"
        ep_sq = (RANKS.index(self.ep[1]), FILES.index(self.ep[0])) if self.ep != "-" else None

        for r in range(8):
            for f in range(8):
                piece = self.board[r][f]
                if not self._is_own(piece, color):
                    continue
                kind = piece.lower()  # type: ignore[union-attr]
                if kind == "p":
                    direction = 1 if color == "w" else -1
                    start_rank = 1 if color == "w" else 6
                    promo_rank = 7 if color == "w" else 0
                    nr = r + direction
                    if 0 <= nr < 8 and self.board[nr][f] is None:
                        if nr == promo_rank:
                            for p in "qrbn":
                                moves.append((r, f, nr, f, p))
                        else:
                            moves.append((r, f, nr, f, ""))
                            if r == start_rank and self.board[r + 2 * direction][f] is None:
                                moves.append((r, f, r + 2 * direction, f, ""))
                    for df in (-1, 1):
                        nf = f + df
                        if 0 <= nr < 8 and 0 <= nf < 8:
                            target = self.board[nr][nf]
                            if self._is_enemy(target, color):
                                if nr == promo_rank:
                                    for p in "qrbn":
                                        moves.append((r, f, nr, nf, p))
                                else:
                                    moves.append((r, f, nr, nf, ""))
                            elif ep_sq == (nr, nf):
                                moves.append((r, f, nr, nf, ""))
                elif kind == "n":
                    for dr, df in KNIGHT_DELTAS:
                        nr, nf = r + dr, f + df
                        if 0 <= nr < 8 and 0 <= nf < 8 and not self._is_own(self.board[nr][nf], color):
                            moves.append((r, f, nr, nf, ""))
                elif kind in ("b", "r", "q"):
                    dirs = (
                        BISHOP_DIRS
                        if kind == "b"
                        else ROOK_DIRS
                        if kind == "r"
                        else BISHOP_DIRS + ROOK_DIRS
                    )
                    for dr, df in dirs:
                        nr, nf = r + dr, f + df
                        while 0 <= nr < 8 and 0 <= nf < 8:
                            target = self.board[nr][nf]
                            if self._is_own(target, color):
                                break
                            moves.append((r, f, nr, nf, ""))
                            if self._is_enemy(target, color):
                                break
                            nr += dr
                            nf += df
                elif kind == "k":
                    for dr, df in KING_DELTAS:
                        nr, nf = r + dr, f + df
                        if 0 <= nr < 8 and 0 <= nf < 8 and not self._is_own(self.board[nr][nf], color):
                            moves.append((r, f, nr, nf, ""))
                    # Castling
                    home_rank = 0 if color == "w" else 7
                    if r == home_rank and f == 4 and not self.in_check(color):
                        ks = "K" if color == "w" else "k"
                        qs = "Q" if color == "w" else "q"
                        if (
                            ks in self.castling
                            and self.board[home_rank][5] is None
                            and self.board[home_rank][6] is None
                            and self.board[home_rank][7] == ("R" if color == "w" else "r")
                            and not self.is_square_attacked(home_rank, 5, enemy)
                            and not self.is_square_attacked(home_rank, 6, enemy)
                        ):
                            moves.append((home_rank, 4, home_rank, 6, ""))
                        if (
                            qs in self.castling
                            and self.board[home_rank][3] is None
                            and self.board[home_rank][2] is None
                            and self.board[home_rank][1] is None
                            and self.board[home_rank][0] == ("R" if color == "w" else "r")
                            and not self.is_square_attacked(home_rank, 3, enemy)
                            and not self.is_square_attacked(home_rank, 2, enemy)
                        ):
                            moves.append((home_rank, 4, home_rank, 2, ""))
        return moves

    def apply_move(self, sr: int, sf: int, tr: int, tf: int, promo: str) -> "_BoardState":
        nxt = self.copy()
        piece = nxt.board[sr][sf]
        if piece is None:
            raise ValueError("No piece on origin square")
        color = nxt.turn
        kind = piece.lower()
        captured = nxt.board[tr][tf]

        # En passant capture
        is_ep = kind == "p" and nxt.ep != "-" and f"{FILES[tf]}{RANKS[tr]}" == nxt.ep and captured is None
        if is_ep:
            cap_rank = tr - 1 if color == "w" else tr + 1
            nxt.board[cap_rank][tf] = None
            captured = "p" if color == "w" else "P"

        # Move piece
        nxt.board[sr][sf] = None
        if promo:
            nxt.board[tr][tf] = promo.upper() if color == "w" else promo.lower()
        else:
            nxt.board[tr][tf] = piece

        # Castling rook movement
        if kind == "k" and abs(tf - sf) == 2:
            if tf == 6:
                nxt.board[tr][5] = nxt.board[tr][7]
                nxt.board[tr][7] = None
            elif tf == 2:
                nxt.board[tr][3] = nxt.board[tr][0]
                nxt.board[tr][0] = None

        # Update castling rights
        rights = set(nxt.castling) if nxt.castling != "-" else set()
        if piece == "K":
            rights.discard("K")
            rights.discard("Q")
        elif piece == "k":
            rights.discard("k")
            rights.discard("q")
        for (rr, rf), flag in (
            ((0, 0), "Q"),
            ((0, 7), "K"),
            ((7, 0), "q"),
            ((7, 7), "k"),
        ):
            if (sr, sf) == (rr, rf) or (tr, tf) == (rr, rf):
                rights.discard(flag)
        nxt.castling = "".join(c for c in "KQkq" if c in rights) or "-"

        # Update en passant square
        if kind == "p" and abs(tr - sr) == 2:
            ep_r = (sr + tr) // 2
            nxt.ep = f"{FILES[sf]}{RANKS[ep_r]}"
        else:
            nxt.ep = "-"

        # Update clocks and turn
        if kind == "p" or captured is not None:
            nxt.halfmove = 0
        else:
            nxt.halfmove += 1
        if color == "b":
            nxt.fullmove += 1
        nxt.turn = "b" if color == "w" else "w"
        return nxt

    def legal_moves(self) -> list[tuple[int, int, int, int, str]]:
        legal: list[tuple[int, int, int, int, str]] = []
        color = self.turn
        for mv in self._pseudo_legal_moves():
            nxt = self.apply_move(*mv)
            if not nxt.in_check(color):
                legal.append(mv)
        return legal

    def format_san(self, mv: tuple[int, int, int, int, str], all_legal: list[tuple[int, int, int, int, str]], nxt: "_BoardState") -> str:
        sr, sf, tr, tf, promo = mv
        piece = self.board[sr][sf]
        assert piece is not None
        kind = piece.lower()
        dest_sq = f"{FILES[tf]}{RANKS[tr]}"
        is_cap = self.board[tr][tf] is not None or (kind == "p" and self.ep == dest_sq)

        if kind == "k" and abs(tf - sf) == 2:
            base = "O-O" if tf == 6 else "O-O-O"
        elif kind == "p":
            base = f"{FILES[sf]}x{dest_sq}" if is_cap else dest_sq
            if promo:
                base += f"={promo.upper()}"
        else:
            disamb = ""
            others = [
                om
                for om in all_legal
                if om != mv and self.board[om[0]][om[1]] == piece and om[2] == tr and om[3] == tf
            ]
            if others:
                if all(om[1] != sf for om in others):
                    disamb = FILES[sf]
                elif all(om[0] != sr for om in others):
                    disamb = RANKS[sr]
                else:
                    disamb = f"{FILES[sf]}{RANKS[sr]}"
            base = f"{kind.upper()}{disamb}{'x' if is_cap else ''}{dest_sq}"

        if nxt.in_check(nxt.turn):
            base += "#" if not nxt.legal_moves() else "+"
        return base


def _uci_to_tuple(uci: str) -> tuple[int, int, int, int, str]:
    if not UCI_RE.match(uci):
        raise ValueError(f"Invalid UCI syntax: {uci!r}")
    sf = FILES.index(uci[0])
    sr = RANKS.index(uci[1])
    tf = FILES.index(uci[2])
    tr = RANKS.index(uci[3])
    promo = uci[4] if len(uci) == 5 else ""
    return sr, sf, tr, tf, promo


def validate_and_apply_uci(fen: str, uci: str) -> tuple[str, str]:
    """Validate ``uci`` on ``fen`` and return ``(new_fen, san)``; raise ValueError if illegal."""
    if not UCI_RE.match(uci):
        raise ValueError(f"Invalid UCI syntax: {uci!r}")
    if _pychess is not None:
        board = _pychess.Board(fen)
        move = board.parse_uci(uci)
        san = board.san(move)
        board.push(move)
        return board.fen(), san

    state = _BoardState.from_fen(fen)
    mv = _uci_to_tuple(uci)
    legal = state.legal_moves()
    if mv not in legal:
        raise ValueError(f"Illegal move {uci!r} for position {fen!r}")
    nxt = state.apply_move(*mv)
    san = state.format_san(mv, legal, nxt)
    return nxt.to_fen(), san


def is_checkmate(fen: str) -> bool:
    """Return True if side to move in ``fen`` is checkmated."""
    if _pychess is not None:
        return _pychess.Board(fen).is_checkmate()
    state = _BoardState.from_fen(fen)
    return state.in_check(state.turn) and len(state.legal_moves()) == 0


def is_valid_fen(fen: str) -> bool:
    """Return True if ``fen`` is syntactically valid and contains both kings."""
    try:
        if _pychess is not None:
            b = _pychess.Board(fen)
            return b.is_valid()
        state = _BoardState.from_fen(fen)
        state.find_king("w")
        state.find_king("b")
        enemy = "w" if state.turn == "b" else "b"
        # Side NOT to move must not already be in check
        if state.in_check(enemy):
            return False
        return True
    except ValueError:
        return False
