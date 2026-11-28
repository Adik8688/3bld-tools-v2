from .Cube import Cube
from .Solver import Solver
from .Analyzer import Analyzer
from copy import deepcopy

class CubePipeline:
    """Run Cube -> Solver -> Analyzer in order and expose results."""

    def __init__(self, scramble: str, store_scrambled: bool = True):
        self.scramble = scramble
        self.store_scrambled = store_scrambled
        self.cube = None
        self.scrambled_cube = None
        self.solver = None
        self.solution = None
        self.analyzer = None
        self.basic_props = None
        self.detailed_props = None
        self.detailed_reco = None

    def run(self):
        """Execute the whole pipeline."""
        # 1. Apply scrambles
        self.cube = Cube()
        self.cube.execute_algorithm(self.scramble)
        
        # 2. Store scrambled state before solving (if requested)
        if self.store_scrambled:
            self.scrambled_cube = deepcopy(self.cube)

        # 3. Solve
        self.solver = Solver(self.cube)
        self.solution = self.solver.solve()

        # 4. Analyze
        self.analyzer = Analyzer(self.solution)
        self.basic_props = self.analyzer.basic_properties()
        self.analyzer.optimize_solution()
        self.analyzer.render_detailed_reconstruction()
        self.detailed_reco = self.analyzer.detailed_reconstruction
        self.detailed_props = self.analyzer.detailed_properties()

        return self  # allows chaining