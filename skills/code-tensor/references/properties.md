# Property tests for tensor code

Oracle independence and measured tolerances: `harness:testing`.

## Strategies

- Hypothesis has no official torch strategy. Build one from `hypothesis.extra.numpy` (`arrays`, `array_shapes`,
  `mutually_broadcastable_shapes`) and convert with `torch.from_numpy` (the pattern is common; verify on the installed
  versions), or draw the shape first and build the data in the test body.
- `array_shapes` yields axes of size at least 1; draw sizes 0 separately to test empty input.
- `floats`: with bounds set, `allow_nan` is an error; `allow_subnormal` errors when the range has no subnormals; `width`
  sets the precision. For an array of hundreds of elements a fill value is essential (numpy docs).

## Reference and laws

An invariant that holds only approximately (layer norm with `eps`: a per-row scale changes the result by about
`eps / variance`) is kept honest with a tiny `eps` in the test, a variance floor in the strategy, and a tolerance
measured at those inputs, not chosen.

## assert_close

`torch.testing.assert_close` default tolerances (rtol, atol), torch 2.15 docs:

| dtype | rtol | atol |
|---|---|---|
| float16 | 1e-3 | 1e-5 |
| bfloat16 | 1.6e-2 | 1e-5 |
| float32 | 1.3e-6 | 1e-5 |
| float64 | 1e-7 | 1e-7 |
| other, including integers | 0.0 | 0.0 |

- No float8 row, so float8 falls under 0 and 0 (DERIVED); verify with a probe.
- Set `rtol` and `atol` together, from a measurement (`harness:testing`).
- `check_dtype=True` by default; with False the tensors are promoted and the larger tolerance is used.
- `equal_nan=False` by default: two NaN do not match.
