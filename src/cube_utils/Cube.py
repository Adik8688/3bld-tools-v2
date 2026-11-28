import numpy as np
from colorama import Style
from src.cube_utils.config_manager import load_config


config = load_config()

COLOR_MAP = config['color_map']
FACE_TO_COLOR = config['face_to_color_map']

# Piece name -> list of (face, (row, col)) locations of its stickers in Cube.faces
PIECE_MAP = {
    'F': [('F', (1, 1))],
    'B': [('B', (1, 1))],
    'L': [('L', (1, 1))],
    'R': [('R', (1, 1))],
    'U': [('U', (1, 1))],
    'D': [('D', (1, 1))],

    'UF': [('U', (2, 1)), ('F', (0, 1))],
    'UB': [('U', (0, 1)), ('B', (2, 1))],
    'UR': [('U', (1, 2)), ('R', (0, 1))],
    'UL': [('U', (1, 0)), ('L', (0, 1))],
    'DF': [('D', (0, 1)), ('F', (2, 1))],
    'DB': [('D', (2, 1)), ('B', (0, 1))],
    'FR': [('F', (1, 2)), ('R', (1, 0))],
    'FL': [('F', (1, 0)), ('L', (1, 2))],
    'DR': [('D', (1, 2)), ('R', (2, 1))],
    'DL': [('D', (1, 0)), ('L', (2, 1))],
    'BR': [('B', (1, 2)), ('R', (1, 2))],
    'BL': [('B', (1, 0)), ('L', (1, 0))],

    'UFR': [('U', (2, 2)), ('R', (0, 0)), ('F', (0, 2))],
    'UFL': [('U', (2, 0)), ('F', (0, 0)), ('L', (0, 2))],
    'UBL': [('U', (0, 0)), ('L', (0, 0)), ('B', (2, 0))],
    'UBR': [('U', (0, 2)), ('B', (2, 2)), ('R', (0, 2))],
    'DFR': [('D', (0, 2)), ('F', (2, 2)), ('R', (2, 0))],
    'DFL': [('D', (0, 0)), ('L', (2, 2)), ('F', (2, 0))],
    'DBL': [('D', (2, 0)), ('B', (0, 0)), ('L', (2, 0))],
    'DBR': [('D', (2, 2)), ('R', (2, 2)), ('B', (0, 2))],
}

# Same map keyed by the set of letters, so lookups don't depend on letter order
_PIECES_BY_LETTERS = {frozenset(name): positions for name, positions in PIECE_MAP.items()}

INITIAL_FACES = {
    'U': [['UBL', 'UB', 'UBR'], ['UL', 'U', 'UR'], ['UFL', 'UF', 'UFR']],
    'D': [['DFL', 'DF', 'DFR'], ['DL', 'D', 'DR'], ['DBL', 'DB', 'DBR']],
    'F': [['FUL', 'FU', 'FUR'], ['FL', 'F', 'FR'], ['FDL', 'FD', 'FDR']],
    'B': [['BDL', 'BD', 'BDR'], ['BL', 'B', 'BR'], ['BUL', 'BU', 'BUR']],
    'L': [['LUB', 'LU', 'LUF'], ['LB', 'L', 'LF'], ['LDB', 'LD', 'LDF']],
    'R': [['RUF', 'RU', 'RUB'], ['RF', 'R', 'RB'], ['RDF', 'RD', 'RDB']],
}


# --- Layer turns -----------------------------------------------------------
# A strip is (face, index, reversed): a row/column of a face, read in a fixed
# orientation. Turning a layer clockwise moves each strip's contents into the
# next strip in the list (the last wraps around to the first).

def _row(face, i, reverse=False):
    return face, (i, slice(None)), reverse


def _col(face, i, reverse=False):
    return face, (slice(None), i), reverse


LAYER_CYCLES = {
    'F': [_row('U', 2), _col('R', 0), _row('D', 0, True), _col('L', 2, True)],
    'B': [_row('U', 0), _col('L', 0, True), _row('D', 2, True), _col('R', 2)],
    'U': [_row('F', 0), _row('L', 0), _row('B', 2, True), _row('R', 0)],
    'D': [_row('F', 2), _row('R', 2), _row('B', 0, True), _row('L', 2)],
    'L': [_col('U', 0), _col('F', 0), _col('D', 0), _col('B', 0)],
    'R': [_col('U', 2), _col('B', 2), _col('D', 2), _col('F', 2)],
    'M': [_col('U', 1), _col('F', 1), _col('D', 1), _col('B', 1)],
    'E': [_row('F', 1), _row('R', 1), _row('B', 1, True), _row('L', 1)],
    'S': [_row('U', 1), _col('R', 1), _row('D', 1, True), _col('L', 1, True)],
}

# Wide moves and rotations expressed as simple moves
COMPLEX_MOVES = {
    "Rw": "R M'",
    "Lw": "L M",
    "Fw": "F S",
    "Bw": "B S'",
    "Uw": "U E'",
    "Dw": "D E",
    "x": "R Lw'",
    "y": "U Dw'",
    "z": "F Bw'",
}


def _rotate(items: list, k: int) -> list:
    '''Cyclic shift: k=1 moves the first element to the end, k=-1 moves the last to the start.'''
    k %= len(items)
    return items[k:] + items[:k]


class Cube:
    def __init__(self) -> None:
        '''
        The cube is a dict of 6 faces (keys), each a 3x3 numpy array of stickers.
        Every sticker is a string naming the piece it belongs to in standard format
        (1 letter for centers, 2 for edges, 3 for corners).
        faces_inital keeps the solved state, faces is the current state.
        '''
        self.faces_inital = {face: np.array(grid) for face, grid in INITIAL_FACES.items()}
        self.faces = {face: grid.copy() for face, grid in self.faces_inital.items()}

    # --- Display -----------------------------------------------------------

    def print_cube(self) -> None:
        '''Prints the cube net to the console, coloring each sticker according to the config.'''
        empty = " " * 12

        def colored(row):
            return "".join(
                f"{COLOR_MAP[FACE_TO_COLOR[s[0]]]}{s:3}{Style.RESET_ALL} " for s in row
            )

        layout = [
            [None, "B", None],
            [None, "U", None],
            ["L",  "F", "R"],
            [None, "D", None],
        ]

        for faces in layout:
            for i in range(3):
                print("  ".join(colored(self.faces[f][i]) if f else empty for f in faces))
            print()

    # --- Moves -------------------------------------------------------------

    def execute_algorithm(self, algorithm: str) -> None:
        '''
        Applies a sequence of moves in standard notation (slices and wide moves
        like Rw included), e.g. "R U R' U'".
        '''
        for move in algorithm.split():
            self._move(move)

    def _move(self, move: str) -> None:
        '''
        Applies a single move. The suffix sets the number of quarter turns:
        none = 1 (clockwise), 2 = double, ' = 3 (counter-clockwise).
        Complex moves (wide moves, rotations) are expanded into simple ones.
        '''
        suffix = move[-1] if move[-1] in ("'", "2") else ""
        face = move[:len(move) - len(suffix)]
        turns = {"": 1, "2": 2, "'": 3}[suffix]

        if face in COMPLEX_MOVES:
            self.execute_algorithm(" ".join([COMPLEX_MOVES[face]] * turns))
        else:
            for _ in range(turns):
                self._rotate_face(face)

    def _rotate_face(self, face: str) -> None:
        '''
        Turns a face (F B U D L R) or a middle layer (M E S) clockwise,
        updating the face itself and the stickers around it.
        '''
        if face in self.faces:
            self.faces[face] = np.rot90(self.faces[face], axes=(1, 0)).copy()

        cycle = LAYER_CYCLES.get(face)
        if cycle:
            values = [self._read_strip(strip) for strip in cycle]
            for value, strip in zip(values, _rotate(cycle, 1)):
                self._write_strip(strip, value)

    def _read_strip(self, strip: tuple) -> np.ndarray:
        face, index, reverse = strip
        values = self.faces[face][index]
        return (values[::-1] if reverse else values).copy()

    def _write_strip(self, strip: tuple, values: np.ndarray) -> None:
        face, index, reverse = strip
        self.faces[face][index] = values[::-1] if reverse else values

    # --- Piece lookup ------------------------------------------------------

    def get_piece_from_map(self, piece_name: str) -> list:
        '''
        Returns the sticker locations [(face, (row, col)), ...] of a piece, rotated so that
        the sticker on piece_name[0]'s face comes first (so "FUR" starts on F, "URF" on U).

        piece_name: piece in standard format, letters in any order
        '''
        positions = _PIECES_BY_LETTERS.get(frozenset(piece_name))
        if positions is None or len(positions) != len(piece_name):
            raise ValueError(f"Invalid piece name: {piece_name}")

        start = [face for face, _ in positions].index(piece_name[0])
        return _rotate(positions, start)

    def get_sticker(self, sticker_name: str) -> str:
        '''
        Returns the value currently sitting at the location named by sticker_name,
        e.g. "URF" -> the sticker at faces['U'][2, 2].
        '''
        face, pos = self.get_piece_from_map(sticker_name)[0]
        return self.faces[face][pos]

    def get_position_from_value(self, value: str) -> str:
        '''
        Inverse of get_sticker(): finds where `value` currently is and returns the name of
        that location in standard format (taken from the solved cube). None if not found.
        '''
        for face, grid in self.faces.items():
            hits = np.argwhere(grid == value)
            if hits.size:
                row, col = hits[0]
                return self.faces_inital[face][row, col]
        return None

    def make_ncycle(self, pieces: list) -> None:
        '''
        Cycles any number of edges/corners: piece i moves to the place of piece i+1
        (the last goes to the first), with all stickers carried along correctly.
        '''
        if len(pieces) < 2:
            raise ValueError("At least two pieces are required to perform a permutation.")

        locations = [self.get_piece_from_map(piece) for piece in pieces]
        values = [[self.faces[face][pos] for face, pos in loc] for loc in locations]

        for piece_values, target in zip(values, _rotate(locations, 1)):
            for value, (face, pos) in zip(piece_values, target):
                self.faces[face][pos] = value

    # --- Piece comparison / twist ------------------------------------------

    @staticmethod
    def compare_two_pieces(c1: str, c2: str) -> bool:
        '''
        True if two stickers belong to the same piece in the same orientation:
        first letter equal and the remaining letters equal as a set (UFR == URF).
        '''
        return c1[0] == c2[0] and set(c1[1:]) == set(c2[1:])

    def calculate_twist(self, c1: str, c2: str) -> int:
        '''
        Twist between two stickers of the same piece:
        0 if identical, 1 if c2 is c1 turned clockwise, -1 if counter-clockwise.
        '''
        if set(c1) != set(c2):
            raise ValueError("Stickers are from different pieces.")

        piece1 = self.get_piece_from_map(c1)
        piece2 = self.get_piece_from_map(c2)

        for twist in (0, 1, -1):
            if _rotate(piece1, twist) == piece2:
                return twist

    def apply_twist(self, c1: str, twist_value: int) -> str:
        '''
        Rotates a sticker name by twist_value (1 clockwise, -1 counter-clockwise;
        direction doesn't matter for edges) and returns the new name.
        '''
        piece = _rotate(self.get_piece_from_map(c1), twist_value)
        return ''.join(face for face, _ in piece)

    @staticmethod
    def canonical_representation(piece_name: str) -> str:
        '''
        Returns the piece name with the first letter kept and the remaining letters
        sorted in U, D, F, B, R, L order.
        '''
        if not piece_name:
            return ""

        # quick fix for parity issue
        if "-" in piece_name:
            return piece_name

        return piece_name[0] + ''.join(sorted(piece_name[1:], key="UDFBRL".index))