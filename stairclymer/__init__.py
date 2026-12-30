"""A 6502 superoptimiser: z3 semantics from deity_informant_6502's P-Code and a minimal-sequence
search over test vectors (numpy, or CUDA through CuPy) with z3 proofs."""

from stairclymer.search import Found, Problem, cuda_available, search
from stairclymer.symbolic import Semantics, Spec, SymbolicError, Table, Var, execute, prove

__all__ = [
    "Found",
    "Problem",
    "Semantics",
    "Spec",
    "SymbolicError",
    "Table",
    "Var",
    "cuda_available",
    "execute",
    "prove",
    "search",
]
