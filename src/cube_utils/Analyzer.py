import pandas as pd
from pathlib import Path
from .config_manager import load_config
from .Cube import Cube


config = load_config()

ORDER = config['order']
FLIPS_BREAK = config['flips_break']
TWISTS_BREAK = config['twists_break']
PARITY_SHIFT = config['parity_shift']

class Analyzer():
    XLSX_PATH = Path(__file__).parent.parent / 'xlsx' / "export_stats.xlsx"
    _alg_base = None
    def __init__(self, reconstruction: dict):
        '''
        Constructor takes reconstruction to analyze and creates new Cube model, which helps in
        implementing optimizations to the solution
        '''
        self.reconstruction = reconstruction
        self.cube = Cube()

        # alg base is loaded once to improve performance
        if Analyzer._alg_base is None:
            raw_alg_base = pd.read_excel(Analyzer.XLSX_PATH, sheet_name=None)
            Analyzer._alg_base = {}
            for sheet, df in raw_alg_base.items():
                df["key"] = df["Buffer"].astype(str) + ";" + df["1st target"].astype(str) + ";" + df["2nd target"].astype(str)
                df.set_index("key", inplace=True)
                Analyzer._alg_base[sheet] = df

    def basic_properties(self) -> dict:
        '''
        Returns dict of basic properties of the solution such as alg count or parity state
        '''
        properties = {
            "twists": 0,
            "flips": 0,
            "parity": 0
        }

        buffers = set()
        for piece_type, cycles in self.reconstruction.items():
            for cycle in cycles:
                if self._is_twist(cycle):            
                    if piece_type == "corners":
                        properties["twists"] += 1
                    else:
                        properties["flips"] += 1
                    continue
                
                elif self._is_parity(cycle):
                    properties["parity"] = 1
                    continue

                buffers.add(cycle[0])
        
        properties["corners"] = len(self.reconstruction['corners'])
        properties["edges"] = len(self.reconstruction['edges'])
        properties["total_algs"] = properties["corners"] + properties["edges"]
        properties["buffers"] = len(buffers)
        properties["algs"] = properties["total_algs"] + properties["buffers"] - 2
        properties["solution"] = self.serialized_solution()
        
        
        # calculate 2twist
        last_cycles = self.reconstruction['corners'][-2:]
        if all([self._is_twist(i) for i in last_cycles]):
            twist_value = sum([self.cube.calculate_twist(c[1], c[2]) for c in last_cycles])
            
            if not twist_value:
                properties['algs'] -= 1
                properties['total_algs'] -= 1
                properties['corners'] -= 1
                
        properties["difficulty"] = (properties["corners"] + 
                                    properties["edges"] + 
                                    properties.get("parity", 0) * 0.25 + 
                                    (0.25 if properties.get("twists", 0) else 0) + 
                                    (0.25 if properties.get("flips", 0) else 0))

        return properties

    @staticmethod
    def _is_twist(cycle: tuple) -> bool:
        '''
        Returns True is 2 stickers are part of the same corner
        '''
        if not cycle[2]:
            return False

        return set(cycle[1]) == set(cycle[2])
    
    @staticmethod
    def _is_parity(cycle: tuple) -> bool:
        '''
        Return true if buffer contains "-", which means its a parity
        '''
        return "-" in cycle[0]

    def _get_record(self, piece_type: str, buffer: str, first_target: str, second_target: str) -> dict:
        '''
        Get record from the alg base based on piece type and cycle elements
        '''
        sheetname = f"{piece_type}_{buffer}"
        try:
            key = f"{buffer};{first_target};{second_target}"
            record = Analyzer._alg_base[sheetname].loc[key]
            return record
        except KeyError:
            return None

    def _get_better_cycle(self, piece_type: str,  c1: tuple, c2: tuple, attribute: str = 'Mean') -> tuple:
        '''
        Return best of 2 provided cycles based on the given attribute
        '''
        def normalize(x):
            if x is None or x == "" or pd.isna(x):
                return float('inf')
            return x
        
        r1, r2 = [self._get_record(piece_type, *c) for c in (c1, c2)]
        
        if r1 is None:
            return c2
        
        if r2 is None:
            return c1

        if normalize(r1[attribute]) < normalize(r2[attribute]):
            return c1
        return c2

    def render_detailed_reconstruction(self) -> None:
        '''
        Renders detailed reconstruction which contains not only list of cycles but also properties
        of each cycle such us average execution time, used algorithm or move count
        '''
        self.detailed_reconstruction = {}
        for piece_type, cycles in self.reconstruction.items():
            for cycle in cycles:
                if self._is_parity(cycle):
                    r = self._get_record("parity", *cycle)
                
                elif self._is_twist(cycle):
                    if piece_type == "corners":
                        r = self._get_record("twist", *cycle)
                    else:
                        r = self._get_record("flip", *cycle)
                else:
                    r = self._get_record(piece_type, *cycle)
                
                if r is None:
                    r = {'alg': "Missing alg"}

                self.detailed_reconstruction[" ".join(cycle)] = r

    
    def detailed_properties(self):
        '''
        Returns dict of advanced properties of the solution
        '''
        properties = {
            "move_count": 0,
            "exec_time": 0,
            }

        execution = {
            "time": 0,
            "algs": 0,
            "missing_algs": 0,
        }
        
        for _, attributes in self.detailed_reconstruction.items():
            time = attributes.get('Mean', 0)
            if time and not pd.isna(time):
                execution["time"] += time
                execution["algs"] += 1
            else:
                execution["missing_algs"] += 1
                
            properties["move_count"] += attributes.get('Move count', 9)
            
        # estimate exec time if there are any missing algs
        properties["exec_time"] = round((execution["time"] / execution["algs"]) * (execution["algs"] + execution["missing_algs"]), 2)
        properties['tps'] = round(properties["move_count"] / properties["exec_time"], 2)

        return properties
    
    def optimize_solution(self):
        '''
        Apply advanced techniques (is enabled in the config) to optimize final solution
        '''
        order_map = {
            'E': 'edges',
            'C': 'corners'
        }

        if FLIPS_BREAK:
            if [False, True] == [self._is_twist(i) for i in self.reconstruction['edges'][-2:]]:
                self.reconstruction["edges"][-2:] = list(self._smart_flip_twist(*self.reconstruction["edges"][-2:]))

        if TWISTS_BREAK:
            if [False, True] == [self._is_twist(i) for i in self.reconstruction['corners'][-2:]]:
                self.reconstruction["corners"][-2:] = list(self._smart_flip_twist(*self.reconstruction["corners"][-2:]))


        if PARITY_SHIFT:
            piece_type = order_map[ORDER[-1]]
            if self._is_parity(self.reconstruction[piece_type][-1]):
                self.reconstruction[piece_type][-2:] = list(self._parity_shift(*self.reconstruction[piece_type][-2:]))

        # normalize piece names
        for piece_type, targets in self.reconstruction.items():
            self.reconstruction[piece_type] = [(self.cube.canonical_representation(b), self.cube.canonical_representation(t1), self.cube.canonical_representation(t2)) for b, t1, t2 in targets]


    def _smart_flip_twist(self, c1: tuple, c2: tuple) -> tuple:
        '''
        Implementation of breaking into twisted corners/flipped edges
        '''
        b, t1, t2 = c1
        _, t3, t4 = c2

        twist = self.cube.calculate_twist(t3, t4)
        new_t2 = self.cube.apply_twist(t2, twist)

        return (b, t1, t3), (b, t4, new_t2)
    
    def _parity_shift(self, c1: tuple, c2: tuple) -> tuple:
        '''
        Implementation of parity shift
        If parity algorithm for 3rd target from the end is better than
        parity algorithm on the last target do the shift
        '''
        b1, t1, t2 = c1
        p, b2, t3 = c2

        new_c1 = (p, b1, t1)
        new_c2 = (b1, t2, t3)

        if self._get_better_cycle('parity', c2, new_c1) == c2 or b1 != b2:
            return c1, c2

        return new_c1, new_c2
    
    def serialized_solution(self, cycle_connector: str = ".", cycle_separator: str = " ") -> str:    
        '''
        Serializer for solution
        Converts dict of tuples into single string
        '''    
        output = ""
        for _, cycles in self.reconstruction.items():
            for c in cycles:
                output += cycle_connector.join(c) + cycle_separator
                
        return output