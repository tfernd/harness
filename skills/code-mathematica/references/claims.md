# Claims, kind by kind

Every line below is in one script that runs (`wolframscript -file`, exit 0) against `references/library.md`. Wolfram 14.3. The library prints `level  method  name` per claim.

## Equations and identities (decided, simplified)

```wolfram
law["cube expands", (x + y)^3 == x^3 + 3 x^2 y + 3 x y^2 + y^3];
law["partial fractions", 1/(x (x + 1)) == 1/x - 1/(x + 1)];
law["square root of a square needs x >= 0", Sqrt[x^2] == x, x >= 0];
```

## Derivative, antiderivative, definite integral

```wolfram
law["derivative of a product", D[x Sin[x], x] == Sin[x] + x Cos[x]];
certificate["antiderivative found, then differentiated back", Integrate[x Exp[x], x], Function[antiderivative, isZero[D[antiderivative, x] - x Exp[x]] =!= $Failed]];
certificate["definite integral under a > 0, read against NIntegrate", Integrate[Exp[-a x], {x, 0, Infinity}, Assumptions -> a > 0], Function[value, FreeQ[value, ConditionalExpression] && isZero[value - 1/a, a > 0] =!= $Failed && Abs[NIntegrate[Exp[-3/2 x], {x, 0, Infinity}, WorkingPrecision -> 30] - (value /. a -> 3/2)] < 10^-20]];
```

`NIntegrate` at default precision can be wrong in the eighth digit (`references/traps.md`).

## Trig and exp turned polynomial, constraints, cofactors

```wolfram
certificate["cos^4 - sin^4 by polynomial reduction", PolynomialReduce[c^4 - s^4 - (c^2 - s^2), {c^2 + s^2 - 1}, {c, s}], Function[reduced, Last[reduced] === 0 && Expand[First[reduced] . {c^2 + s^2 - 1} - (c^4 - s^4 - (c^2 - s^2))] === 0]];
certificate["power sum from elementary symmetric functions", PolynomialReduce[a^2 + b^2 - (e1^2 - 2 e2), GroebnerBasis[{a + b - e1, a b - e2}, {a, b, e1, e2}], {a, b, e1, e2}], Function[reduced, Last[reduced] === 0]];
certificate["gcd cofactors", PolynomialExtendedGCD[x^2 - 1, x^3 - 1, x], Function[found, Expand[found[[2, 1]] (x^2 - 1) + found[[2, 2]] (x^3 - 1) - found[[1]]] === 0]];
```

Replace `Cos[x]` by `c` and `Sin[x]` by `s` and reduce by `c^2 + s^2 - 1`: sound because that relation is the only fact used.

## Invariants and symmetries

```wolfram
invariant["rotation keeps the squared norm", (x Cos[t] - y Sin[t])^2 + (x Sin[t] + y Cos[t])^2 == x^2 + y^2];
```

## ODE solution

```wolfram
certificate["ODE solution by substitution", DSolve[{y''[x] + 4 y[x] == 0, y[0] == 1, y'[0] == 0}, y[x], x], Function[found, With[{solution = y[x] /. First[found]}, isZero[D[solution, {x, 2}] + 4 solution] =!= $Failed && (solution /. x -> 0) === 1 && (D[solution, x] /. x -> 0) === 0]]];
```

## For every n

```wolfram
law["induction step of the sum of k", (n + 1) (n + 2)/2 - n (n + 1)/2 == n + 1, n >= 0];
check["induction base of the sum of k", Sum[k, {k, 0}] == 0];
table["the sum of k up to n = 30, no proof for all n", Function[n, Sum[k, {k, n}] == n (n + 1)/2], Range[0, 30]];
```

## Limits and rates

```wolfram
certificate["limit by series", Normal[Series[(1 - Cos[x])/x^2, {x, 0, 4}]], Function[polynomial, polynomial === 1/2 - x^2/24 + x^4/720]];
table["numeric rate of that limit", Function[k, With[{h = 1/10^k}, Abs[N[(1 - Cos[h])/h^2 - 1/2, 60]/h^2 + 1/24] < h^2]], Range[1, 8]];
```

## Linear algebra

```wolfram
certificate["eigenpairs", Eigensystem[{{2, 1}, {1, 2}}], Function[found, AllTrue[Transpose[found], {{2, 1}, {1, 2}} . #[[2]] === #[[1]] #[[2]] &]]];
```

## Inequalities

```wolfram
law["am-gm for squares", x^2 + y^2 >= 2 x y];
law["tangent line of Exp", Exp[x] >= 1 + x];
```

Polynomial: `decided`. With `Exp` the answer came from `Resolve`, so the level is `simplified` and samples back it.

## Sampled evidence

```wolfram
sampled["Gamma recurrence", Gamma[z + 1] == z Gamma[z], z > 0];
```

## Reference values

```wolfram
reference["square root of two", Sqrt[2]];
reference["pi", Pi];
```

## When a claim fails

```wolfram
law["zeta above one", Zeta[x + 1] >= 1, x > 0];
law["gamma above eight ninths", Gamma[x] >= 8/9, x > 0];
law["impossible assumptions", x == 5, x > 1 && x < 0];
law["square root of a square, no assumption", Sqrt[x^2] == x];
```

Exit 1.

- `not shown`: true or not, `Resolve` did not answer and no counterexample exists. prove it by hand or by a bound, never loosen the claim.
- `refuted`: a counterexample was found at an exact point; read it, then fix the formula, or state the true claim with a constant you can show.
- `assumptions unsatisfiable`: the claim would pass vacuously; fix the assumptions.
