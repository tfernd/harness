# Traps

Each row was run (Wolfram 14.3). The result column is the kernel's output; the rule is what a proof script does about it.

| Trap | Run, result | Rule |
|---|---|---|
| `==` against `===` | `(x + 1)^2 == x^2 + 2 x + 1` stays unevaluated; `(x + 1)^2 === x^2 + 2 x + 1` is `False` | `===` asks for the same expression, `==` stays a claim; neither proves an identity: use `law` |
| `=` against `:=` | `g := RandomInteger[100]; g === g` is `False`; `f = x^2` stores `x^2` | `=` for a value that must stay fixed, `:=` for a function of its arguments |
| `/.` against `//.` | `f[f[a]] /. f[u_] :> u` is `f[a]`; with `//.` it is `a` | one pass or until fixed: say which |
| Simplify's generic answers | `Simplify[(x^2 - 1)/(x - 1)]` is `1 + x`; the original is undefined at 1 | a rational identity holds where defined; the library skips sample points outside the domain |
| `Solve` drops special cases | `Solve[a x == b, x]` is `{{x -> b/a}}`; `Reduce[a x == b, x]` is `(b == 0 && a == 0) \|\| (a != 0 && x == b/a)` | `Reduce` when parameters can vanish |
| `PowerExpand` is unsound | `PowerExpand[Sqrt[x^2]]` is `x`; at `x = -1` that is `-1` and `Sqrt[(-1)^2]` is `1` | never in a proof; state `x >= 0` and use `Simplify` with it |
| `ComplexExpand` assumes real variables | `ComplexExpand[Re[Exp[a + I b]]]` is `E^a Cos[b]`; at `a = I, b = 0` that is `E^I`, but `Re[Exp[I]]` is `Cos[1]` | declare the variables real in the claim or do not use it |
| Principal branches | `Log[(-1) (-1)]` is `0` while `Log[-1] + Log[-1]` is `2 I Pi`; `ArcTan[x] + ArcTan[1/x]` at `x = -2` is `-Pi/2`, not `Pi/2`; `(z^a)^b` at `z = -1, a = 2, b = 1/2` is `1` while `z^(a b)` is `-1` | a claim that holds on one branch carries its assumptions (`Sqrt[x^2] == x` needs `x >= 0`) |
| `0^0` | `0^0` gives `Power::indet`; `With[{t = 0}, Sum[Binomial[2, i] t^i (1 - t)^(2 - i), {i, 0, 2}]]` is `Indeterminate`, while `Expand` of the same sum at `t = 0` is `1` | a true claim fails when `t^i` is evaluated at `t = 0`: expand the polynomial, or take a limit, before substituting |
| `Inverse` of a symbolic matrix | `Inverse[{{a, b}, {c, d}}]` is `{{d/(-b c + a d), ...}}` with no condition; at `a=1, b=2, c=2, d=4` it emits a message | the formula holds only where the determinant is nonzero; put `a d - b c != 0` in the assumptions |
| Reserved symbols | `E = 2`, `I = 2`, `N = 3` and `D = 3` each emit a protection message; `DSolve[y'[x] == y[x], y[x], x]` returns `E^x C[1]` | never name a symbol `E`, `I`, `N`, `D` or `C`; `O` is not protected but is the `Series` remainder head |
| `Integrate` conditions | `Integrate[Exp[-a x], {x, 0, Infinity}]` is `ConditionalExpression[1/a, Re[a] > 0]`; with `GenerateConditions -> False` it is `1/a`; with `Assumptions -> a > 0` it is `1/a` | never turn conditions off; give `Assumptions` and read the result for `ConditionalExpression` |
| Vacuous assumptions | `Resolve[ForAll[x, x > 1 && x < 0, x == 5], Reals]` is `True`; `Simplify[x == 5, x > 1 && x < 0]` emits `cas` (contradictory assumptions) | `Check` turns that message into a failure; `Resolve` gives no message, so the library asks `FindInstance` for a satisfying point first |
| `ForAll` holds its variables | `vars = {x, y}; Resolve[ForAll[vars, x^2 + y^2 >= 2 x y], Reals]` returns the input unevaluated; with `Evaluate[vars]` it is `True` | insert a variable list with `Evaluate` or `With` |
| Default `NIntegrate` | `NIntegrate[Sin[x]/x, {x, 0, Infinity}]` is `1.5707963472...`, `Pi/2` is `1.5707963267...` | set `WorkingPrecision`, compare to a tolerance you can state, and rely on a symbolic result for the claim |
| `Limit` gives `Indeterminate` | `Limit[Sin[1/x], x -> 0]` is `Indeterminate` | a failure, never a pass |
| Canonical forms know no identities | `Expand[Together[Cos[x]^2 + Sin[x]^2 - 1]]` is `-1 + Cos[x]^2 + Sin[x]^2` | turn trig into a polynomial in `c`, `s` and reduce by `c^2 + s^2 - 1` |
| Assumptions change the answer | `Simplify[Sqrt[x^2]]` is `Sqrt[x^2]`; with `x < 0` it is `-x`; `Refine[Sqrt[x^2], x < 0]` is `-x` | state the assumption in the claim, not in a global `$Assumptions` |
