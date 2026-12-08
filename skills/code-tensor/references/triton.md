# Triton

- A kernel sees pointers and `tl.constexpr` sizes. The kernel's only shape statement is its mask.

## Debugging

| Tool | Fact |
|---|---|
| `TRITON_INTERPRET=1` | runs on the interpreter; no `bfloat16` (cast to float32) and no indirect loads such as `ptr = tl.load(ptr)` |
| `tl.device_assert` | runs only with `TRITON_DEBUG=1` |

## Inputs that expose kernel bugs

Sizes 0, 1, BLOCK-1, BLOCK, BLOCK+1; an output buffer padded with a sentinel that must survive; an input padded with
NaN that must not leak; index arithmetic past int32; a non-contiguous or offset input; an input aliased with the output;
each dtype the wrapper admits.
