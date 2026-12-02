# The claim library

A generic library, `claims.wl`, to copy into the project's lib folder. A proof script loads it, sets the time limit from the project's number, and ends in `finish[]`:

```wolfram
#!/usr/bin/env wolframscript
Get[FileNameJoin[{DirectoryName[$InputFileName], "claims.wl"}]];
Claims`claimSeconds = 30;
law["cube expands", (x + y)^3 == x^3 + 3 x^2 y + 3 x y^2 + y^3];
finish[];
```

- `30` stands for the number the project's `AGENTS.md` sets; the library exits 2 when `claimSeconds` is not a number.
- `law` and `invariant` take an equation (canonical form, then `FullSimplify`, with exact-rational falsification first) or a real statement (`Resolve`, then a counterexample search). `check` takes a computed condition, `certificate[name, found, verify]` a searched object and an exact check, `table` finite cases, `sampled` evidence, `reference` an exported value.
- Every message is a failure (`Check`); a timeout and `Indeterminate` fail. A sample-free or unsatisfiable claim fails.
- Environment: `CLAIMS_LEDGER` names the JSON ledger path, `CLAIMS_REFERENCE_FILE` the reference values path; both are optional and written only by `finish[]`.
- `isZero[difference, assumptions]` is exported so a `certificate` check uses the same decision.
- Samples: seed `20240601`, 200 draws from a pool of zero, signs, halves, thirds and 10^3, 10^6 mixed with small rationals; points are kept only where the assumptions are `True`.
- `ForAll` holds its variable list; the library inserts it with `Evaluate` (`references/traps.md`).

```wolfram
BeginPackage["Claims`"];
claimSeconds::usage = "Seconds allowed per claim; the project sets it before the first claim.";
isZero::usage = "isZero[difference, assumptions] gives \"decided\", \"simplified\" or $Failed.";
section::usage = "section[number, title, body] groups the claims of body.";
note::usage = "note[text] adds prose to the ledger.";
definition::usage = "definition[name, statement] adds a definition to the ledger.";
law::usage = "law[name, statement, assumptions] shows an equation or a real statement.";
invariant::usage = "invariant[name, statement, assumptions] is a law about something a transform keeps.";
check::usage = "check[name, condition] passes when condition is True.";
certificate::usage = "certificate[name, found, verify] accepts found only when verify[found] is True.";
table::usage = "table[name, test, values] checks test[n] for each value: finite evidence.";
sampled::usage = "sampled[name, statement, assumptions] records evidence: no refutation at the sample points.";
reference::usage = "reference[name, value] stores value to 30 digits for the project's tests.";
finish::usage = "finish[] checks the run against the claim calls in the script file, exports, exits 0 or 1.";
Begin["`Private`"];
seed = 20240601;
sampleTries = 200;
minimumSamples = 20;
digitsExported = 30;
samplePool = {0, 1, -1, 2, -3, 1/2, -1/2, 7/3, -5/4, 10^3, -10^3, 10^6};
count = 0;
failures = 0;
hidden = False;
lastVerdict = "";
samplesUsed = 0;
currentSection = "";
ledger = {};
references = <||>;
scriptPath = First[$ScriptCommandLine];
texOf[expression_] := ToString[TeXForm[expression]];
SetAttributes[guarded, HoldFirst];
guarded[body_] := (If[! NumericQ[claimSeconds], Print["FAILED claimSeconds is not set"]; Exit[2]]; Check[TimeConstrained[body, claimSeconds, $TimedOut], $Failed]);
record[kind_, name_, level_, verdict_, statement_, assumptions_, method_ : ""] := (lastVerdict = verdict;
  If[! hidden,
    count++;
    If[MemberQ[ledger[[All, "id"]], name], failures++; Print["FAILED   ", name, " -> the name is used twice"]];
    AppendTo[ledger, <|"kind" -> kind, "level" -> level, "method" -> method, "id" -> name, "section" -> currentSection, "statement" -> texOf[statement], "assumptions" -> texOf[assumptions], "holds" -> (verdict === "shown"), "samples" -> samplesUsed|>];
    If[verdict === "shown", Print[StringPadRight[level, 12], StringPadRight[method, 22], name], failures++; Print["FAILED   ", name, " -> ", verdict]]];
  verdict === "shown");
SetAttributes[section, HoldRest];
section[number_String, title_String, body_] := (currentSection = number <> " " <> title; Print[currentSection]; AppendTo[ledger, <|"kind" -> "section", "id" -> currentSection|>]; body; currentSection = "");
note[text_String] := AppendTo[ledger, <|"kind" -> "note", "section" -> currentSection, "text" -> text|>];
SetAttributes[definition, HoldRest];
definition[name_String, statement_] := AppendTo[ledger, <|"kind" -> "definition", "section" -> currentSection, "id" -> name, "statement" -> texOf[HoldForm[statement]]|>];
symbolsOf[expression_] := DeleteDuplicates[Cases[expression, symbol_Symbol /; Context[symbol] === "Global`", {0, Infinity}, Heads -> False]];
pointsFor[symbols_, assumptions_] := Module[{points}, SeedRandom[seed];
  points = Select[Table[Thread[symbols -> Table[If[RandomReal[] < 0.5, RandomChoice[samplePool], RandomInteger[{-23, 23}]/RandomInteger[{1, 16}]], Length[symbols]]], {sampleTries}], TrueQ[assumptions /. #] &];
  If[points === {}, points = Select[Flatten[{Quiet[FindInstance[assumptions, symbols, Reals]]}, 1], ListQ]];
  points];
valueAt[expression_, point_] := Quiet[N[expression /. point, 40]];
differsAt[differences_, points_] := AnyTrue[points, Function[point, AnyTrue[differences, With[{value = valueAt[#, point]}, NumericQ[value] && Abs[value] > 10^-25] &]]];
failsAt[statement_, points_] := AnyTrue[points, valueAt[statement, #] === False &];
isRational[expression_] := FreeQ[expression, Except[_Plus | _Times | _Power | _Symbol | _Integer | _Rational | _Complex]] && FreeQ[expression, Power[_, Except[_Integer]]];
isPolynomialStatement[statement_] := FreeQ[statement, Except[_Plus | _Times | _Power | _Symbol | _Integer | _Rational | _Complex | _Less | _LessEqual | _Greater | _GreaterEqual | _Equal | _Unequal | _And | _Or | _Not]] && FreeQ[statement, Power[_, Except[_Integer]]];
isZero[difference_, assumptions_ : True] := Which[isRational[difference] && Expand[Together[difference]] === 0, "decided", TrueQ[FullSimplify[difference, assumptions] === 0], "simplified", True, $Failed];
judgeEquation[left_, right_, assumptions_] := Module[{differences = Flatten[{left - right}], points, usable, levels},
  points = guarded[pointsFor[symbolsOf[{differences, assumptions}], assumptions]];
  If[! ListQ[points] || points === {}, Return[{"", "assumptions unsatisfiable, or no point drawn", ""}]];
  usable = Select[points, AllTrue[differences, Function[difference, NumericQ[valueAt[difference, #]]]] &];
  samplesUsed = Length[usable];
  If[usable === {}, Return[{"", "not sampled: every point left the domain", ""}]];
  If[differsAt[differences, usable], Return[{"", "refuted", ""}]];
  levels = guarded[isZero[#, assumptions] & /@ differences];
  Which[! ListQ[levels] || MemberQ[levels, $Failed], {"", "not shown", ""}, MemberQ[levels, "simplified"], {"simplified", "shown", "FullSimplify+samples"}, True, {"decided", "shown", "Expand+Together"}]];
judgeStatement[statement_, assumptions_] := Module[{symbols = symbolsOf[{statement, assumptions}], satisfiable, points, decided, counter},
  satisfiable = guarded[FindInstance[assumptions, symbols, Reals]];
  If[! ListQ[satisfiable] || satisfiable === {}, Return[{"", "assumptions unsatisfiable, or no point drawn", ""}]];
  points = guarded[pointsFor[symbols, assumptions]]; samplesUsed = If[ListQ[points], Length[points], 0];
  If[ListQ[points] && failsAt[statement, points], Return[{"", "refuted", ""}]];
  decided = guarded[Resolve[ForAll[Evaluate[symbols], assumptions, statement], Reals]];
  Which[decided === True, {If[isPolynomialStatement[statement], "decided", "simplified"], "shown", "Resolve+samples"},
    decided === False, {"", "refuted", ""},
    True, counter = guarded[FindInstance[assumptions && ! statement, symbols, Reals]]; If[ListQ[counter] && counter =!= {}, {"", "refuted", ""}, {"", "not shown", ""}]]];
SetAttributes[judge, HoldFirst];
judge[statement_, assumptions_] := Replace[Hold[statement], {Hold[Equal[left_, right_]] :> judgeEquation[left, right, assumptions], Hold[other_] :> judgeStatement[other, assumptions]}];
SetAttributes[{law, invariant}, HoldRest];
law[name_, statement_, assumptions_ : True] := With[{outcome = judge[statement, assumptions]}, record["law", name, outcome[[1]], outcome[[2]], HoldForm[statement], assumptions, outcome[[3]]]];
invariant[name_, statement_, assumptions_ : True] := With[{outcome = judge[statement, assumptions]}, record["invariant", name, outcome[[1]], outcome[[2]], HoldForm[statement], assumptions, outcome[[3]]]];
SetAttributes[sampled, HoldRest];
sampled[name_, statement_, assumptions_ : True] := Module[{held = Hold[statement], difference, points, usable},
  difference = Replace[held, {Hold[Equal[left_, right_]] :> left - right, _ :> $Failed}];
  If[difference === $Failed, Return[record["law", name, "", "sampled applies to equations only", HoldForm[statement], assumptions]]];
  points = guarded[pointsFor[symbolsOf[{difference, assumptions}], assumptions]]; usable = If[ListQ[points], Select[points, NumericQ[valueAt[difference, #]] &], {}]; samplesUsed = Length[usable];
  Which[Length[usable] < minimumSamples, record["law", name, "", "not sampled: fewer than " <> ToString[minimumSamples] <> " points fit", HoldForm[statement], assumptions],
    differsAt[{difference}, usable], record["law", name, "", "refuted", HoldForm[statement], assumptions],
    True, record["law", name, "sampled", "shown", HoldForm[statement], assumptions, "exact samples"]]];
SetAttributes[{check, certificate, table, reference}, HoldRest];
check[name_, condition_] := record["check", name, "computed", If[TrueQ[guarded[condition]], "shown", "refuted"], HoldForm[condition], True];
certificate[name_, found_, verify_] := Module[{candidate = guarded[found]}, samplesUsed = 0;
  If[candidate === $Failed || candidate === $TimedOut, Return[record["certificate", name, "", "no certificate found", HoldForm[found], True]]];
  record["certificate", name, "certificate", If[TrueQ[guarded[verify[candidate]]], "shown", "refuted"], HoldForm[found], True, "found, verified"]];
table[name_, test_, values_] := (samplesUsed = 0; record["table", name, "table", If[TrueQ[guarded[And @@ (test /@ values)]], "shown", "refuted"], HoldForm[test], True, "finite cases"]);
reference[name_, value_] := Module[{text = ToString[NumberForm[N[value, 40], digitsExported, ExponentFunction -> (Null &)]]}, samplesUsed = 0; references[name] = text; record["reference", name, "reference", If[StringLength[text] >= digitsExported, "shown", "too few digits"], HoldForm[value], True]];
declaredCount[] := Count[ReadList[scriptPath, Hold[Expression]], HoldPattern[law[__] | invariant[__] | sampled[__] | check[__] | certificate[__] | table[__] | reference[__]], Infinity];
finish[] := Module[{declared = declaredCount[]},
  If[count != declared, failures++; Print["FAILED ran ", count, " claims, the file declares ", declared]];
  If[failures == 0 && StringQ[Environment["CLAIMS_REFERENCE_FILE"]] && Length[references] > 0, Export[Environment["CLAIMS_REFERENCE_FILE"], references, "RawJSON"]];
  If[StringQ[Environment["CLAIMS_LEDGER"]], Export[Environment["CLAIMS_LEDGER"], ledger, "RawJSON"]];
  Print[count, " claims, ", failures, " failed"];
  Exit[If[failures == 0, 0, 1]]];
End[];
EndPackage[];
```
