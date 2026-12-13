# A page that must ship as one file

The sources stay small and separate; the one file is a build of them, never edited by hand.

| Source | Holds |
|---|---|
| `src/html/` | one template per view, one root element each |
| `src/css/` | tokens, base, one file per component |
| `src/js/` | ES modules, one concern each, with explicit exports |
| `src/json/` | data |

A no-dependency build script (stdlib only) reads the sources in a fixed order and writes the one file. It stops with a message, and writes nothing, on:

- an import of a name the target module does not export;
- an unbalanced `{` or `}` in any CSS file (strip comments and strings first, then count);
- a template with more than one root element.

After the build, shoot the result with `harness-shot` (`harness:design`, Checking).
