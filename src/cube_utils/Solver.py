from collections import defaultdict
from .config_manager import load_config
from .Cube import Cube

config = load_config()

BUFFERS = config['buffers']
SOLVING_ORDER = config['cycle_break_order']
MEMO_SWAP = tuple(config['memo_swap'])
ORDER = config['order']
FLIPS_BREAK = config['flips_break']
TWISTS_BREAK = config['twists_break']

class Solver:
    def __init__(self, cube: Cube):
        self.cube = cube
        self.order = self._get_order()
    
    def _find_unsolved_piece(self, pieces_list: list, buffer: str = "") -> str:
        '''
        Find the first unsolved piece according to the preferred order
        Twisted pieces have lower priority
        Optionally buffer piece can be specified to be ignored in the search
        
        
        pieces_list: list of pieces to check
        buffer(optional): piece to be ignored in the search
        '''
        output = None

        for piece in pieces_list:
            piece_value = self.cube.get_sticker(piece)

            # if unsolved piece is current buffer
            if set(piece_value) == set(buffer):
                continue

            # if piece is not solved
            if not self.cube.compare_two_pieces(piece_value, piece):
                if set(piece) == set(self.cube.get_sticker(piece)):
                    if output is None:
                        output = piece
                else:
                    return piece
    
        return output

    def _can_change_buffer(self, buffer: str, no_swaps: int, buffers_order: list) -> bool:
        '''
        Checks if buffer be be changed at the current state of solving process
        if cycle is even and the buffer is not the last in the list of available buffer 
        return True
        
        buffer: current buffer piece
        no_swaps: number of swaps performed on the cube
        buffers_order: list of available buffers specified in the config
        
        '''
        if no_swaps % 2 == 1:
            return False
        
        if buffer == buffers_order[-1]:
            return False
        
        return True

    def _fix_orientation(self) -> None:
        '''
        Rotate the cube, so center U is on the top and center F is on the front, 
        before the proper solving process starts
        '''
        i = 0
        while self.cube.get_sticker("U") != "U":
            self.cube.execute_algorithm("z")
            i += 1

            if i == 4:
                self.cube.execute_algorithm("x")
        
        while self.cube.get_sticker("F") != "F":
            self.cube.execute_algorithm("y")

    @staticmethod
    def _get_order() -> tuple:
        '''
        Converts order of memorisation/execution from coded format e.g. ECCE to list of pieces type
        '''
        mapping = {
            "E": 'edges',
            "C": 'corners'
        }
        return tuple(mapping[o] for o in ORDER)

    def _solve_helper(self, n: int, memo_swap: bool = False) -> None:
        '''
        Collect the sequence of stickers of given piece type which defines swaps that must be 
        performed to solve the cube
        
        n: 0 or 1 depending on the memorisation stage
        memo_swap: True if theres a parity and mental swap is needed
        '''
        
        # initial values
        no_swaps = 0
        pieces_type = self.order[n]
        self.reconstruction[pieces_type] = defaultdict(list)
        buffer = BUFFERS[pieces_type][0]

        # if memo swap then swap 2 pieces specified in config
        if memo_swap:
            t1, t2 = MEMO_SWAP
            target1 = self.cube.get_position_from_value(t1)
            target2 = self.cube.get_position_from_value(t2)
            self.cube.make_ncycle([target1, target2])

            
        while self._find_unsolved_piece(SOLVING_ORDER[pieces_type]) is not None and no_swaps < 20: # TODO: remove limit in production
            # check what's in the buffer
            piece_value = self.cube.get_sticker(buffer)    
            
            # if buffer is solved, cycle is even and there are buffers left on the list change buffer 
            if piece_value == buffer and self._can_change_buffer(buffer, no_swaps, BUFFERS[pieces_type]):
                tmp_buffer = self._find_unsolved_piece(BUFFERS[pieces_type])  
                if tmp_buffer is not None:
                    buffer = tmp_buffer
                    continue      
            
            # if buffer is flipped, find unsolved edge and pick it as a next target
            if set(piece_value) == set(buffer):
                piece_value = self._find_unsolved_piece(SOLVING_ORDER[pieces_type], buffer = buffer)
            
            # swap buffer and target
            self.cube.make_ncycle([buffer, piece_value])
            
            # save operation to reconstruction dictionary
            self.reconstruction[pieces_type][buffer].append(piece_value)
            
            # increment number of swaps performed
            no_swaps += 1
        
    def solve(self) -> dict:
        '''
        Main solving method which calls other methods as subroutines as following:
        1. Fix the orientation
        2. Solve first type of elements speficied in the order
        3. Check if theres parity
        4. Solve second type of elements (consider parity state)
        5. Return rendered solution
        '''
        self._fix_orientation()
        self.reconstruction = {}
        
        # memo of first elements
        self._solve_helper(0) 

        # check if there's a parity
        no_targets = sum(len(lst) for lst in self.reconstruction[self.order[0]].values())
        memo_swap = no_targets % 2 == 1

        # memo of second elements
        self._solve_helper(1, memo_swap=memo_swap)

        return self._render_solution()

    def _render_solution(self) -> dict:
        '''
        Convert dictionary format of reconstruction to list of cycles represented by tuples of 3 elements (buffer, first_target, second_target)
        Each of 2 lists is stored under the piece type for easier processing
        '''
        cycles = dict()
        for pieces_type in self.order[2:]:
            cycles[pieces_type] = []
            for buffer, targets in self.reconstruction[pieces_type].items(): 
                norm_buffer = self.cube.canonical_representation(buffer)
                for i in range(0, len(targets), 2):
                    norm_target1 = self.cube.canonical_representation(targets[i])
                    try:
                        norm_target2 = self.cube.canonical_representation(targets[i + 1])
                    except IndexError:
                        cycles[pieces_type].append(("-".join(MEMO_SWAP), norm_buffer, norm_target1))
                        continue
                    
                    if set(norm_target1) == set(norm_target2):
                        twist_stickers = {'U', 'D'}
                        if not (twist_stickers & set(norm_target1) or twist_stickers & set(norm_target2)):
                            twist_stickers = {'F', 'B'}
                        while norm_target2[0] not in twist_stickers:
                            norm_target1, norm_target2 = [self.cube.apply_twist(i, 1) for i in (norm_target1, norm_target2)] 
                    cycles[pieces_type].append((norm_buffer, norm_target1, norm_target2))
        return cycles
    
    def print_solution(self, solution: dict) -> None:
        '''
        Unpack and print content of the solution
        '''
        for k, v in solution.items():
            print(f"{k.capitalize()}:")
            for cycle in v:
                print(" ".join(cycle))
