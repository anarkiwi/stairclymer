"""The instructions a search draws from, their concrete semantics over batches of machine
states (numpy), and which pairs of them never belong in a minimal sequence."""

from dataclasses import dataclass

import numpy as np

from deity_informant_6502 import alu
from deity_informant_6502.isa import CYCLES, ILLEGAL_OPCODES, MODE_LEN, OPCODES
from deity_informant_analysis.flow.semantics import role

REGS = ("A", "X", "Y", "C", "Z", "N", "V")
IMPLIED = "TAX TAY TXA TYA INX INY DEX DEY CLC SEC".split()
FORMS = {
    "LDA": ("imm", "var", "tabx", "taby"),
    "LDX": ("imm", "var", "taby"),
    "LDY": ("imm", "var", "tabx"),
    "STA": ("var",),
    "STX": ("var",),
    "STY": ("var",),
    "ADC": ("imm", "var", "tabx", "taby"),
    "SBC": ("imm", "var", "tabx", "taby"),
    "AND": ("imm", "var", "tabx", "taby"),
    "ORA": ("imm", "var", "tabx", "taby"),
    "EOR": ("imm", "var", "tabx", "taby"),
    "CMP": ("imm", "var", "tabx", "taby"),
    "CPX": ("imm", "var"),
    "CPY": ("imm", "var"),
    "ASL": ("acc", "var"),
    "LSR": ("acc", "var"),
    "ROL": ("acc", "var"),
    "ROR": ("acc", "var"),
    "INC": ("var",),
    "DEC": ("var",),
    **{m: ("impl",) for m in IMPLIED},
}
STABLE_ILLEGAL = {
    "LAX": ("var", "taby"),
    "SAX": ("var",),
    "DCP": ("var",),
    "ISC": ("var",),
    "SLO": ("var",),
    "RLA": ("var",),
    "SRE": ("var",),
    "RRA": ("var",),
    "ANC": ("imm",),
    "ALR": ("imm",),
    "SBX": ("imm",),
}
MNEMONICS = tuple(FORMS) + tuple(STABLE_ILLEGAL)
_MODES = {"imm": "imm", "acc": "acc", "impl": "impl", "tabx": "absx", "taby": "absy"}
ENCODE = {}
for _op, (_m, _mode) in sorted(OPCODES.items(), key=lambda e: (e[0] in ILLEGAL_OPCODES, e[0])):
    ENCODE.setdefault((_m, _mode), _op)
OP_IDS = {m: k for k, m in enumerate(MNEMONICS)}
KINDS = {"impl": 0, "acc": 0, "imm": 1, "var": 2, "tabx": 3, "taby": 4}


@dataclass(frozen=True)
class Instruction:
    """An instruction of a search: its mnemonic, form (``impl``, ``acc``, ``imm``, ``var``,
    ``tabx`` or ``taby``) and operand (an immediate's index, a variable byte's slot, or a
    table's ``(index, offset)``)."""

    mnemonic: str
    form: str
    operand: object = None


class Alphabet:
    """The instructions over ``slots`` (variable byte addresses), ``immediates`` (count) and
    ``tables`` ``[(address, offsets)]``, legal ones only unless ``illegal``."""

    def __init__(self, slots, immediates: int, tables, illegal: bool = False):
        self.slots, self.tables = tuple(slots), tuple(tables)
        forms = dict(FORMS, **(STABLE_ILLEGAL if illegal else {}))
        out = []
        for mnemonic, kinds in forms.items():
            for form in kinds:
                if form == "imm":
                    out += [Instruction(mnemonic, form, k) for k in range(immediates)]
                elif form == "var":
                    out += [Instruction(mnemonic, form, s) for s in range(len(self.slots))]
                elif form in ("tabx", "taby"):
                    out += [
                        Instruction(mnemonic, form, (t, offset))
                        for t, (_, offsets) in enumerate(self.tables)
                        for offset in offsets
                    ]
                else:
                    out.append(Instruction(mnemonic, form))
        self.instructions = tuple(out)
        self.codes = np.array([self.code(i) for i in out], dtype=np.int32)
        self.sizes = np.array([self.size(i) for i in out], dtype=np.int32)
        self.cycles = np.array([self.cycle(i) for i in out], dtype=np.int32)

    def __len__(self) -> int:
        return len(self.instructions)

    def mode(self, ins: Instruction) -> str:
        """The 6502 addressing mode of ``ins``."""
        if ins.form == "var":
            return "zp" if self.slots[ins.operand] < 0x100 else "abs"
        return _MODES[ins.form]

    def opcode(self, ins: Instruction) -> int:
        """The opcode of ``ins``."""
        return ENCODE[(ins.mnemonic, self.mode(ins))]

    def size(self, ins: Instruction) -> int:
        """The bytes of ``ins``."""
        return MODE_LEN[self.mode(ins)]

    def cycle(self, ins: Instruction) -> int:
        """The worst-case cycles of ``ins`` (an indexed read off a page start +1)."""
        extra = 0
        if ins.form in ("tabx", "taby"):
            table, offset = ins.operand
            extra = int((self.tables[table][0] + offset) % 256 != 0)
        return CYCLES[self.opcode(ins)] + extra

    def code(self, ins: Instruction) -> tuple:
        """``(op, kind, a, b)``: the op id, operand kind and its two fields."""
        kind = KINDS[ins.form]
        if kind in (3, 4):
            return OP_IDS[ins.mnemonic], kind, ins.operand[0], ins.operand[1]
        return OP_IDS[ins.mnemonic], kind, ins.operand or 0, 0

    def encode(self, ins: Instruction, immediates) -> bytes:
        """The bytes of ``ins``, ``immediates`` the immediate bytes."""
        mode = self.mode(ins)
        out = [self.opcode(ins)]
        if ins.form == "imm":
            out.append(immediates[ins.operand] & 0xFF)
        elif ins.form == "var":
            address = self.slots[ins.operand]
            out += [address & 0xFF] + ([address >> 8] if mode == "abs" else [])
        elif ins.form in ("tabx", "taby"):
            table, offset = ins.operand
            address = self.tables[table][0] + offset
            out += [address & 0xFF, address >> 8]
        return bytes(out)

    def effects(self, ins: Instruction) -> tuple:
        """``(reads, writes)``: the locations ``ins`` reads and writes (registers, flags,
        ``("m", slot)``), from its opcode's deity_informant_6502 :func:`role`."""
        r = role(self.opcode(ins))
        reads, writes = set(r.reads) & set(REGS), set(r.writes) & set(REGS)
        if ins.form == "var":
            cell = ("m", ins.operand)
            if r.loads:
                reads.add(cell)
            if r.stores:
                writes.add(cell)
        return frozenset(reads), frozenset(writes)

    def pruning(self, outputs) -> tuple:
        """``(allowed, last)``: ``allowed[i, j]`` False where ``j`` after ``i`` makes ``i``
        dead or the pair is independent and out of order; ``last[j]`` where ``j`` may end a
        sequence (it writes one of ``outputs``)."""
        effects = [self.effects(i) for i in self.instructions]
        n = len(effects)
        allowed = np.ones((n, n), dtype=np.uint8)
        for i, (ri, wi) in enumerate(effects):
            for j, (rj, wj) in enumerate(effects):
                dead = wi <= wj and not rj & wi
                independent = not wi & (rj | wj) and not wj & ri
                if dead or (independent and j <= i):
                    allowed[i, j] = 0
        last = np.array([bool(w & set(outputs)) for _, w in effects], dtype=np.uint8)
        return allowed, last


def _set(state, regs, out):
    """Assign deity_informant_6502 ``alu`` results ``out`` to ``regs`` (``M`` the slot byte)."""
    for reg, value in zip(regs, out):
        state[reg] = value


def apply(state: dict, code, rows, operand) -> None:
    """Applies instruction ``code`` (an :meth:`Alphabet.code`) to the batch ``rows`` of
    ``state`` (arrays of registers and flags, ``M`` the variable bytes ``[row, slot]``),
    ``operand`` the operand byte of each row; a store or read-modify-write writes slot
    ``code[2]``."""
    # pylint: disable=too-many-branches,too-many-locals
    mnemonic = MNEMONICS[code[0]]
    sub = {k: v[rows] for k, v in state.items()}
    slot = code[2]
    a, x, y, c = sub["A"], sub["X"], sub["Y"], sub["C"]
    memory = sub["M"][:, slot]
    out = {}
    if mnemonic in ("LDA", "LDX", "LDY", "LAX"):
        n, z = alu.nz(operand)
        out = {"N": n, "Z": z}
        for reg in {"LDA": "A", "LDX": "X", "LDY": "Y", "LAX": "AX"}[mnemonic]:
            out[reg] = operand
    elif mnemonic in ("STA", "STX", "STY", "SAX"):
        out["M"] = {"STA": a, "STX": x, "STY": y, "SAX": a & x}[mnemonic]
    elif mnemonic in ("TAX", "TAY", "TXA", "TYA"):
        value = sub[mnemonic[1]]
        _set(out, (mnemonic[2], "N", "Z"), (value,) + alu.nz(value))
    elif mnemonic in ("ADC", "SBC"):
        fn = alu.adc if mnemonic == "ADC" else alu.sbc
        _set(out, "ANVZC", fn(a, operand, c, flags=True))
    elif mnemonic in ("AND", "ORA", "EOR"):
        fn = {"AND": alu.and_, "ORA": alu.ora, "EOR": alu.eor}[mnemonic]
        _set(out, "ANZ", fn(a, operand))
    elif mnemonic in ("CMP", "CPX", "CPY"):
        _set(out, "NZC", alu.cmp(sub[{"CMP": "A", "CPX": "X", "CPY": "Y"}[mnemonic]], operand))
    elif mnemonic in ("ASL", "LSR", "ROL", "ROR"):
        fn = {"ASL": alu.asl, "LSR": alu.lsr, "ROL": alu.rol, "ROR": alu.ror}[mnemonic]
        value = a if code[1] == 0 else memory
        args = (value, c) if mnemonic in ("ROL", "ROR") else (value,)
        _set(out, ("A" if code[1] == 0 else "M", "N", "Z", "C"), fn(*args))
    elif mnemonic in ("INC", "DEC"):
        _set(out, "MNZ", (alu.inc if mnemonic == "INC" else alu.dec)(memory))
    elif mnemonic in ("INX", "INY", "DEX", "DEY"):
        reg = mnemonic[2]
        _set(out, (reg, "N", "Z"), (alu.inc if mnemonic[0] == "I" else alu.dec)(sub[reg]))
    elif mnemonic in ("CLC", "SEC"):
        out["C"] = np.full_like(c, int(mnemonic == "SEC"))
    elif mnemonic == "DCP":
        _set(out, "NZCM", alu.dcp(a, memory))
    elif mnemonic in ("ISC", "RRA"):
        _set(out, "ANVZCM", (alu.isc if mnemonic == "ISC" else alu.rra)(a, memory, c))
    elif mnemonic in ("SLO", "SRE"):
        _set(out, "ANZCM", (alu.slo if mnemonic == "SLO" else alu.sre)(a, memory))
    elif mnemonic == "RLA":
        _set(out, "ANZCM", alu.rla(a, memory, c))
    elif mnemonic in ("ANC", "ALR"):
        _set(out, "ANZC", (alu.anc if mnemonic == "ANC" else alu.alr)(a, operand))
    elif mnemonic == "SBX":
        _set(out, "XNZC", alu.sbx(a, x, operand))
    if "M" in out:
        sub["M"][:, slot] = out.pop("M")
    sub.update(out)
    for k, v in sub.items():
        state[k][rows] = v
