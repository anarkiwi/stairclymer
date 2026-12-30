# stairclymer

A 6502/6510 superoptimiser: the shortest straight-line sequence equivalent to a reference on a
stated interface, found by an enumerative search over test vectors (numpy, or CUDA) and proved
with z3 over deity-informant-6502's P-Code semantics.

## Install

```
pip install stairclymer       # z3 + numpy
pip install stairclymer[cuda] # + CuPy, for an NVIDIA GPU
```

## Use

```
stairclymer 'LDA $10; CLC; ADC #$01; STA $10' --var v=0x10 --out v
```

```python
from stairclymer import Problem, Spec, Var, search

found = search(Problem(Spec(vars=(Var("v", 0x10),), outputs=("v",)), code, origin=0x1000))
found.instructions, found.size, found.cycles
```

## Test

```
docker build -f docker/Dockerfile -t stairclymer .
docker run --rm stairclymer
```

## Docs

- [docs/superopt.md](docs/superopt.md): the spec, semantics, search and GPU backend
