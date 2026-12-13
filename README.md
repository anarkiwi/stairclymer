# stepwise

A 6502/6510 superoptimiser: the shortest straight-line sequence equivalent to a reference on a
stated interface, found by an enumerative search over test vectors (numpy, or CUDA) and proved
with z3 over cloudchaymber's P-Code semantics.

## Install

```
pip install stepwise         # z3 + numpy
pip install stepwise[cuda]   # + CuPy, for an NVIDIA GPU
```

## Use

```
stepwise 'LDA $10; CLC; ADC #$01; STA $10' --var v=0x10 --out v
```

```python
from stepwise import Problem, Spec, Var, search

found = search(Problem(Spec(vars=(Var("v", 0x10),), outputs=("v",)), code, origin=0x1000))
found.instructions, found.size, found.cycles
```

## Test

```
docker build -f docker/Dockerfile -t stepwise .
docker run --rm stepwise
```

## Docs

- [docs/superopt.md](docs/superopt.md): the spec, semantics, search and GPU backend
