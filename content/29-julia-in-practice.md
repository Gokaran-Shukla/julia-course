---
title: Julia in Practice
part: Part VI · Capstones and Practice
focus: ★★★ Essential
time: 6 h
summary: The habits that turn working code into dependable software — an efficient workflow (REPL, Revise, scripts versus packages); testing in depth with the Test standard library (testsets, approximate comparisons, exceptions, logs, @inferred, broken tests, what to test); logging with levels instead of println; debugging techniques; profiling time and allocations; documentation with docstrings; reproducibility (environments, seeds, versions); continuous integration; the most common Julia pitfalls and how to recognise them; a final performance and quality checklist. Project: turning a numerical routine into a small, documented, tested, logged module with a test suite that runs in one call.
---

You now know the language and its scientific toolbox. This last module is about **practice**: the routine that makes code correct, maintainable and reproducible, and the pitfalls that experienced Julia programmers have learned to spot. Much of it applies to any language; the details are Julia's.

## 29.1 Workflow

A productive Julia workflow minimises restarts, because each fresh session recompiles everything it uses (Module 14):

- **Keep a REPL open** and develop interactively. Load your code with **Revise.jl** (`using Revise` in `startup.jl`, then `includet("file.jl")` or `using MyPackage`): when you save a file, Revise updates the running session's methods, so you never restart for a function change. (Redefining a `struct` still needs a restart.)
- **Put code in functions, in a package**, as early as possible. A package (Module 12) gives you a project environment, precompilation and a test suite: `pkg> generate MyProject` or PkgTemplates.jl.
- **Scripts** are for driving the package: reading a configuration, running a computation, saving results. Keep them short.
- **Notebooks** (Jupyter via IJulia, or **Pluto.jl**, whose reactive notebooks re-run dependent cells automatically) are excellent for exploration and teaching; move mature code into the package.

The REPL's modes are worth knowing: `?` for help, `]` for the package manager, `;` for the shell, and in the normal mode `@which`, `@edit`, `@less`, `methods(f)` and `apropos("text")` find code and documentation.

## 29.2 Testing with the Test standard library

Tests are what let you change code without fear. The `Test` standard library provides everything needed. Throughout this course, the exercises used a small harness of `@check` macros so that results could be reported in the browser; real projects use `Test`.

```julia
using Test
function trapz(f, a, b, n)
    n >= 1 || throw(ArgumentError("need at least one interval"))
    h = (b - a) / n
    return h * (sum(f(a + i * h) for i in 1:n-1; init=0.0) + (f(a) + f(b)) / 2)
end
@testset "trapz" begin
    @test trapz(x -> 2x + 1, 0, 3, 1) ≈ 12                    # exact for linear functions
    @test trapz(sin, 0, π, 1000) ≈ 2 atol = 1e-5                # approximate, with an absolute tolerance
    @test_throws ArgumentError trapz(sin, 0, 1, 0)
    @testset "convergence order" begin
        e(n) = abs(trapz(exp, 0, 1, n) - (ℯ - 1))
        @test 3.9 < e(50) / e(100) < 4.1                        # second order
    end
    @test_broken trapz(x -> x^2, 0, 1, 1) ≈ 1 / 3               # a known limitation, documented as such
end;
```

`@testset` groups tests, keeps going after a failure, and prints a summary; testsets nest. `≈` (`isapprox`) uses a relative tolerance by default, √eps ≈ 1.5·10⁻⁸; give `atol` when comparing with zero or `rtol` for a specific accuracy. `@test_throws T expr` checks that the right exception is raised. `@test_broken` records a known failure: if it unexpectedly starts passing, the suite tells you.

Two macros are particularly useful for Julia code. `@inferred f(x)` fails if the compiler can't infer a concrete return type, which catches type instabilities (Module 15) in the test suite. `@test_logs` checks that the code emits the expected log messages.

```julia
using Test
stable(x) = x > 0 ? x : zero(x)
unstable(x) = x > 0 ? x : 0                                  # returns Int for some Float64 inputs
@test @inferred(stable(1.5)) == 1.5
r = try
    @inferred unstable(1.5)
catch err
    sprint(showerror, err)
end
println(r)
function load_values(xs)
    bad = count(isnan, xs)
    bad > 0 && @warn "dropping NaN values" count = bad
    return filter(!isnan, xs)
end
@test_logs (:warn, "dropping NaN values") load_values([1.0, NaN, 2.0])
@test_logs load_values([1.0, 2.0])                            # and nothing is logged here
println("log tests passed")
```

**What to test.** Test against things you know independently: exact solutions, limits, invariants (conservation laws, symmetries), convergence orders, round trips (write then read), comparisons with a trusted implementation, edge cases (empty input, one element, zero, huge values, `NaN`), and every bug you fix (a regression test, so it never returns). Randomised tests with a fixed seed cover many cases cheaply. Keep each test fast, so the whole suite runs in seconds and you run it constantly; in a package, `pkg> test` runs `test/runtests.jl` in a clean environment.

:::quiz multi
Which of these are good tests for a new ODE integrator? (Select all that apply.)
- [x] the error on a problem with a known solution falls at the expected rate as the step is halved
- [x] the energy of a harmonic oscillator is conserved to the expected accuracy over many periods
- [x] `@inferred` on the integrator's main function with typical arguments
- [ ] the result printed by the current version, pasted into the test as the expected value, without any independent check
- [x] an empty time span returns the initial state unchanged
> Convergence orders, invariants, type stability and edge cases test properties that must hold for a correct implementation. Pasting the current output as the expected value (a "golden" test) only detects *changes*; it is useful as a regression guard but checks nothing about correctness, and it may enshrine a bug.
:::

## 29.3 Logging instead of println

Use the logging macros `@debug`, `@info`, `@warn` and `@error` for messages about what the program is doing. Unlike `println`, they carry a **level**, the module and source location, and key–value data, and the active **logger** decides what is shown and where it goes, without changing the code.

```julia warn
using Logging, Test
function solve_step(k, residual)
    @debug "iteration details" k residual                       # hidden at the default level
    residual > 1e3 && @warn "residual is growing" k residual
    return residual
end
solve_step(1, 0.5)
solve_step(7, 5e3)
# Show debug messages for this block only, sending everything to stdout:
with_logger(ConsoleLogger(stdout, Logging.Debug)) do
    solve_step(2, 0.25)
end
# Collect messages instead of printing them (useful in tests and long runs):
logger = Test.TestLogger(min_level=Logging.Info)
with_logger(logger) do
    for k in 1:3
        @info "progress" k
    end
end
println("captured ", length(logger.logs), " messages; first: ", logger.logs[1].message, " ", collect(logger.logs[1].kwargs))
```

Setting the environment variable `JULIA_DEBUG=MyPackage` turns on `@debug` output for one package. Loggers that write to files, filter by module or format as JSON are available in LoggingExtras.jl. Keep `println` for output that *is* the program's result.

## 29.4 Debugging

Most bugs yield to a few simple techniques, in roughly this order:

1. **Read the stack trace from the top**: the first frame in your own code is usually where to look. `err` and `stacktrace()` give programmatic access.
2. **Make it small**: reduce the failing case to the smallest input that still fails, and turn it into a test.
3. **Look at values**: `@show x` prints an expression and its value and returns the value, so it can be inserted anywhere; `@debug` leaves the line in place for later.
4. **Check types**: `typeof`, `@code_warntype` (Module 14) and `@which f(x)` (which method is actually called?) explain most surprising behaviour.
5. **Use a debugger** when the state is complex: **Infiltrator.jl** (`@infiltrate` drops into a REPL at that line, with the local variables, at full speed), or **Debugger.jl** and the VS Code Julia extension for stepping through code.

```julia
using InteractiveUtils             # loaded automatically in the REPL, but needed in scripts for @which, @code_warntype, …
function mean_of_squares(v)
    s = 0
    for x in v
        s += @show x^2              # @show prints "x ^ 2 = …" and returns the value
    end
    return s / length(v)
end
println("result: ", mean_of_squares([1, 2, 3]))
println("which method: ", @which mean_of_squares([1.0]))
```

## 29.5 Profiling

Never optimise without measuring. The `Profile` standard library samples the call stack periodically while code runs; functions where many samples land are where time goes. In the REPL, view the results as a **flame graph** with ProfileView.jl or the VS Code extension; in text, `Profile.print`:

```julia norun
using Profile
function slow_part(n)
    s = 0.0
    for i in 1:n
        s += sum(sqrt.(rand(100)))          # allocates two temporary arrays per iteration
    end
    return s
end
function fast_part(n)
    s = 0.0
    for i in 1:n
        s += sin(i)
    end
    return s
end
work(n) = slow_part(n) + fast_part(10n)
work(10)                                    # compile first
Profile.init(n = 10^5, delay = 0.001)       # a small sample buffer (the default one takes ~80 MB)
Profile.clear()
@profile work(300_000)
Profile.print(format=:flat, sortedby=:count, mincount=50, noisefloor=2)
```

A typical result on a laptop (abridged; the online runner can't run the profiler's symbol lookup within its memory limit, so this example is shown rather than run):

```text
 Count  Overhead File                    Line Function
 =====  ======== ====                    ==== ========
    57        57 @Base/array.jl           987 setindex!
    64         0 @Random/src/Random.jl    279 rand
    71         0 @Base/math.jl           1531 sin
    74         0 main.jl                   12 fast_part
    91         0 @Base/broadcast.jl       872 materialize
   169         0 main.jl                    5 slow_part(n::Int64)
   244         0 main.jl                   16 work(n::Int64)
 Total snapshots: 250.
```

In the flat report, the `Count` column is the number of samples in each function (including its callees), so `slow_part` and the array operations inside it dominate. **Allocation profiling** (`Profile.Allocs.@profile`, visualised with PProf.jl) finds where memory is allocated, and `@time`/`@allocated` (Module 15) confirm improvements. For reliable micro-benchmarks use **BenchmarkTools.jl** (`@btime`, `@benchmark`), which runs code many times and reports minimum and median times.

## 29.6 Documentation and reproducibility

**Docstrings** placed before a definition are shown by `?name` in the REPL and collected by **Documenter.jl** into a website. A good docstring states the signature, what the function does, the meaning of arguments and return values, and gives an example; examples written as `jldoctest` blocks are run as tests by Documenter, so the documentation can't silently go out of date.

**Reproducibility** is a property you build in:

- Commit both `Project.toml` and `Manifest.toml` for applications and papers: `Pkg.instantiate()` then recreates the exact environment (Module 12).
- Record the Julia version (`versioninfo()`) and the random seeds with every result; pass explicit RNGs (Module 22).
- Save the configuration (Module 25) and the git commit of the code alongside the output.
- Archive in documented formats (HDF5, CSV with a README), not only in `Serialization` files.

**Continuous integration** runs your tests on every push. For a package on GitHub, a workflow file like the following (display only) tests on several Julia versions and operating systems:

```yaml
# .github/workflows/CI.yml
name: CI
on: [push, pull_request]
jobs:
  test:
    runs-on: ${{ matrix.os }}
    strategy:
      matrix:
        version: ['1.10', '1']          # the long-term-support release and the latest
        os: [ubuntu-latest, macos-latest, windows-latest]
    steps:
      - uses: actions/checkout@v4
      - uses: julia-actions/setup-julia@v2
        with:
          version: ${{ matrix.version }}
      - uses: julia-actions/julia-buildpkg@v1
      - uses: julia-actions/julia-runtest@v1
```

## 29.7 Common pitfalls

These are the mistakes that experienced Julia programmers have learned to recognise at a glance. Most have appeared earlier in the course; here they are in one place.

| Symptom | Likely cause | Fix |
|---|---|---|
| Code is fast inside a function, slow at top level | non-constant globals are untyped (Module 15) | put code in functions; use `const` or pass arguments |
| Many allocations in a numeric loop | type instability, abstract containers (`Vector{Any}`, `Vector{Real}`), temporaries from slicing | `@code_warntype`; concrete element types; `@views`, in-place `.=` and `mul!` |
| Closure is slow | a captured variable is reassigned, so it is boxed | don't reassign captured variables; use `let` or a `Ref` |
| `UndefVarError` in a top-level loop | soft scope: assigning a global inside a loop in a file (Module 3) | wrap in a function, or write `global x` |
| An integer result is wildly wrong | silent overflow of `Int` (Module 2) | `big`, `widemul`, `Int128`, or check with `Base.checked_mul` |
| Modifying one element changes another array | two names for the same array; `fill([], n)` repeats one object | `copy`, `deepcopy`, or a comprehension `[[] for _ in 1:n]` |
| Broadcasting error or slow scalar loop | forgot the dot, or mixed shapes (Module 6) | `@.` for a whole expression; check `size` of both sides |
| `MethodError: no method matching f(::Float32)` | over-restrictive type annotations (Module 9) | annotate with abstract types (`Real`, `AbstractVector`) or not at all |
| Different results between runs | unseeded RNGs, data races (Module 18), or iteration over a `Dict` (unordered) | explicit seeded RNGs, per-task data, `sort(collect(keys(d)))` |
| Package load takes minutes | many dependencies, invalidations (Module 14) | precompile workloads (PrecompileTools.jl), fewer dependencies, a custom sysimage |

:::quiz single
A colleague's function `f(xs)` runs fast when called from the REPL, but the same loop pasted at the top level of a script is 100 times slower and allocates gigabytes. What is the most likely reason?
- [ ] scripts are interpreted, while REPL code is compiled
- [x] at top level the loop's variables are untyped globals, so every operation on them is dynamically dispatched and boxed
- [ ] the script runs with fewer threads than the REPL
- [ ] the garbage collector is disabled in the REPL
> Both scripts and the REPL compile code with the same compiler. What differs is that a loop at top level operates on global variables, whose type the compiler can't assume, so it can't specialise the loop body. Inside a function, the variables are local and their types are inferred. Wrapping the loop in a function (and passing data as arguments) fixes it.
:::

## 29.8 A final checklist

Before calling a piece of scientific code finished:

- **Correct**: tested against exact results, limits and invariants; convergence orders measured; edge cases handled; regression tests for every bug fixed.
- **Fast enough**: profiled; hot loops in functions, type-stable, non-allocating; the right algorithm and data structure (Modules 19, 24) before micro-optimisation.
- **Honest**: results with error bars; numerical parameters (tolerances, step sizes, grid sizes) varied to show convergence; limitations stated.
- **Reproducible**: environment files committed, seeds and versions recorded, configuration saved with the results.
- **Readable**: docstrings, clear names, small functions, comments that explain *why*; a README that says how to run it.

## Exercises

:::exercise Fix the performance bugs
The starter `normalize_columns(A)` returns a copy of the matrix `A` with each column scaled to unit Euclidean norm (columns that are entirely zero stay zero). It gives correct results, but it is type-unstable and allocates for every column. Rewrite it so that it is type-stable (the tests use `@inferred`), allocates only the result matrix, and works for any real element type (returning a floating-point matrix).

```julia starter
function normalize_columns(A)
    B = zeros(size(A))
    for j in 1:size(A, 2)
        c = A[:, j]                        # copies the column
        n = sqrt(sum(c .^ 2))              # another temporary
        if n == 0
            n = 1                          # Int or Float64: type-unstable
        end
        B[:, j] = c / n                    # a third temporary
    end
    return B
end
```

```julia solution
function normalize_columns(A::AbstractMatrix{<:Real})
    B = float.(A)                                  # the only allocation: the result, with a float element type
    T = eltype(B)
    @inbounds for j in axes(B, 2)
        s = zero(T)
        for i in axes(B, 1)
            s += B[i, j]^2
        end
        n = sqrt(s)
        if !iszero(n)
            inv_n = one(T) / n
            for i in axes(B, 1)
                B[i, j] *= inv_n
            end
        end
    end
    return B
end
```

```julia tests
using Test
A = [3.0 0.0 1.0; 4.0 0.0 -1.0]
B = normalize_columns(A)
@check_close B [0.6 0.0 1/sqrt(2); 0.8 0.0 -1/sqrt(2)] tol=1e-15
@check (@inferred normalize_columns(A)) isa Matrix{Float64}
@check (@inferred normalize_columns([1 2; 3 4])) isa Matrix{Float64}
@check normalize_columns(Float32[3 4]') isa Matrix{Float32}
X = rand(200, 300)
normalize_columns(X)
@check (@allocated normalize_columns(X)) <= sizeof(X) + 256
@check all(c -> abs(sqrt(sum(abs2, c)) - 1) < 1e-12, eachcol(normalize_columns(X)))
check_done()
```

**Line by line.** `float.(A)` creates the result with a floating-point element type matching the input (`Float32` stays `Float32`, integers become `Float64`): the one allocation that is required. The column norm is accumulated in a scalar of that element type, so no temporaries are created, and the zero test leaves zero columns untouched without introducing an `Int`. Multiplying by `inv_n` instead of dividing each element is a small classic optimisation. Looping down columns with `axes` follows the column-major memory order (Module 16) and works for any index range. The tests check values, type stability with `@inferred` from the Test library inside the course harness, the element type for `Float32` input, and that allocation stays at the size of the result. The starter allocates three temporaries per column and makes `n` an `Int` or a `Float64` depending on the data.
:::

:::exercise A testset of your own
The function `rk2(f, u0, t0, t1, n)` below (given, and correct) integrates du/dt = f(u, t) with the second-order midpoint method. Write a function `rk2_tests(rk=rk2)` that runs a `@testset` named `"rk2"` on the integrator `rk` (call `rk(...)` inside, so that other integrators can be tested with the same suite) with **at least five** `@test`s of the kinds discussed in 29.2: an exact case, a convergence order, an invariant, an edge case and a type check with `@inferred`. It must return the testset object (the value of the `@testset` expression). The course tests check that your testset passes for `rk2` with at least five tests, and that it **fails** for a broken integrator, Euler's method.

```julia starter
using Test
function rk2(f, u0, t0, t1, n)
    h = (t1 - t0) / n
    u, t = u0, t0
    for _ in 1:n
        k = f(u + h / 2 * f(u, t), t + h / 2)
        u = u + h * k
        t += h
    end
    return u
end
rk2_tests(rk=rk2) = @testset "rk2" begin
    @test true
end
```

```julia solution
using Test
function rk2(f, u0, t0, t1, n)
    h = (t1 - t0) / n
    u, t = u0, t0
    for _ in 1:n
        k = f(u + h / 2 * f(u, t), t + h / 2)
        u = u + h * k
        t += h
    end
    return u
end
rk2_tests(rk=rk2) = @testset "rk2" begin
    # exact: the midpoint rule integrates u' = 2t exactly (the solution t² is quadratic)
    @test rk((u, t) -> 2t, 0.0, 0.0, 1.0, 3) ≈ 1.0
    # convergence order: error ratio ≈ 4 on u' = u
    e(n) = abs(rk((u, t) -> u, 1.0, 0.0, 1.0, n) - ℯ)
    @test 3.8 < e(40) / e(80) < 4.2
    # invariant: for u' = (v, -x) the norm x² + v² changes only at O(h²) per unit time
    u = rk((u, t) -> [u[2], -u[1]], [1.0, 0.0], 0.0, 1.0, 1000)
    @test abs(sum(abs2, u) - 1) < 1e-5
    # edge case: an interval of zero length changes nothing
    @test rk((u, t) -> u, 2.5, 0.0, 0.0, 1) == 2.5
    # type stability and type preservation
    @test @inferred(rk((u, t) -> -u, 1.0f0, 0.0f0, 1.0f0, 10)) isa Float32
end
```

```julia tests
using Test
counts(ts) = (c = Test.get_test_counts(ts); (c.passes + c.cumulative_passes, c.fails + c.errors + c.cumulative_fails + c.cumulative_errors))
ts = rk2_tests()
@check ts isa Test.DefaultTestSet
passes, failures = counts(ts)
@check passes >= 5
@check failures == 0
# Euler's method looks right but is only first order: a good test suite must catch it
function euler(f, u0, t0, t1, n)
    h = (t1 - t0) / n; u, t = u0, t0
    for _ in 1:n
        u = u + h * f(u, t); t += h
    end
    return u
end
outer = Test.DefaultTestSet("course checks")   # run inside a parent testset: failures are recorded, not thrown
Test.push_testset(outer)
Test.TESTSET_PRINT_ENABLE[] = false            # and not printed
ts2 = try
    rk2_tests(euler)
finally
    Test.TESTSET_PRINT_ENABLE[] = true
    Test.pop_testset()
end
@check counts(ts2)[2] > 0
check_done()
```

**Line by line.** Passing the integrator as an argument makes the suite reusable: the same tests can check a new implementation, a refactored one or a deliberately broken one. Each test checks something that holds for a correct second-order method and fails for typical bugs. u′ = 2t has a quadratic solution, which the midpoint rule integrates exactly. The error ratio on u′ = u confirms second order. The rotation test checks an invariant; for this method the norm isn't exactly conserved, so the tolerance must reflect the O(h²) error. A zero-length interval must return the input. `@inferred` together with `isa Float32` checks both type stability and that the method doesn't promote `Float32` to `Float64`. The course tests run your suite on Euler's method, a correct-looking but first-order integrator, inside a parent testset so that the failures are recorded instead of stopping the program; your exact-solution and convergence tests must fail for it. The starter's single `@test true` passes for any implementation and so tests nothing.
:::

## Challenge questions

**1.** Your test suite passes, yet a user reports wrong results. Give three ways this happens even with "good coverage", and what to add.

:::answer Answer
(1) The tests exercise the code with easy inputs (small sizes, simple values) and miss regimes such as large n, ill-conditioned matrices, `NaN`s, `Float32` or unusual array types; add randomised and edge-case tests over the input space the users actually have. (2) The tests compare with expected values taken from the code itself (golden values) rather than independent truths; replace them with exact solutions, invariants and convergence orders. (3) The bug lies in the combination of correct parts (wrong units between modules, a default argument changed, a convention mismatch such as row- versus column-major, or periodic versus antiperiodic boundaries); add end-to-end tests of whole workflows against known physical results. Line coverage only says code was executed, not that its output was checked.
:::

**2.** When is `println` debugging better than a debugger, and when not?

:::answer Answer
Printing (or `@show`, `@debug`) is quick, works in any environment, including remote clusters, batch jobs and multithreaded code, doesn't slow the program much, and shows the evolution of a value over many iterations at a glance; for numerical code, where bugs show up as values drifting over thousands of steps, it is often the best tool. A debugger (or Infiltrator) is better when you need to inspect complex state at one moment, explore interactively ("what does this other expression give here?") or step through unfamiliar control flow. Logging statements at `@debug` level combine the advantages: they stay in the code and can be switched on later without editing.
:::

**3.** You want results that are reproducible years from now. What, concretely, do you archive?

:::answer Answer
The exact code (a git commit hash or tag, ideally archived with a DOI, e.g. via Zenodo), `Project.toml` and `Manifest.toml`, the Julia version, the configuration and random seeds used for each run, the input data (or a checksum and a persistent link to it), and the outputs in documented, self-describing formats, together with the scripts that turn outputs into figures and tables. A container image (Docker, Apptainer) adds protection against operating-system changes. Test the archive by reproducing a key result from it on a different machine.
:::

## Module project: from routine to module

**Goal.** Take a numerical routine (here: adaptive Simpson integration from Module 20) and turn it into code you could hand to a colleague: a module with documented functions, input validation, logging of noteworthy events, a result type that reports the error estimate and the work done, and a test suite that runs in one call.

1. Wrap it in `module QuickQuad` exporting `integrate` and a `QuadResult` struct with fields `value`, `error`, `evaluations`.
2. Validate arguments (finite interval, positive tolerance) with informative errors; support `a > b` by symmetry; warn (with `@warn`) when the maximum recursion depth is reached, since the result may be inaccurate.
3. Give every public function a docstring with an example.
4. Write a `@testset` suite covering exact cases, accuracy against known integrals, error-estimate honesty, argument validation, the warning, type stability and reversed limits; run it and print its summary.

:::answer Full solution with line-by-line explanation
```julia heavy
module QuickQuad

export integrate, QuadResult

"""
    QuadResult(value, error, evaluations)

Result of [`integrate`](@ref): the integral estimate, an estimate of its absolute error,
and the number of integrand evaluations used.
"""
struct QuadResult{T<:AbstractFloat}
    value::T
    error::T
    evaluations::Int
end

Base.show(io::IO, r::QuadResult) = print(io, "QuadResult(", r.value, " ± ", r.error, ", ", r.evaluations, " evaluations)")

"""
    integrate(f, a, b; atol=1e-10, maxdepth=50) -> QuadResult

Integrate `f` over `[a, b]` with adaptive Simpson quadrature, aiming at an absolute error below `atol`.
Limits may be given in either order. Logs a warning if the recursion depth limit is reached somewhere,
in which case the error estimate may be optimistic.

    julia> integrate(x -> 3x^2, 0, 2).value
    8.0
"""
function integrate(f, a::Real, b::Real; atol::Real=1e-10, maxdepth::Integer=50)
    isfinite(a) && isfinite(b) || throw(ArgumentError("limits must be finite, got a = $a, b = $b"))
    atol > 0 || throw(ArgumentError("atol must be positive, got $atol"))
    a == b && return QuadResult(0.0, 0.0, 0)
    if a > b                                          # ∫_a^b = -∫_b^a
        r = integrate(f, b, a; atol, maxdepth)
        return QuadResult(-r.value, r.error, r.evaluations)
    end
    a, b = float(a), float(b)
    fa, fm, fb = f(a), f((a + b) / 2), f(b)
    state = (evals = Ref(3), hit_limit = Ref(false), err = Ref(0.0))
    whole = (b - a) / 6 * (fa + 4fm + fb)
    val = _simpson(f, a, (a + b) / 2, b, fa, fm, fb, whole, atol, maxdepth, state)
    state.hit_limit[] && @warn "maximum recursion depth reached; the result may be inaccurate" maxdepth
    return QuadResult(val, state.err[], state.evals[])
end

function _simpson(f, a, m, b, fa, fm, fb, whole, tol, depth, state)
    lm, rm = (a + m) / 2, (m + b) / 2
    flm, frm = f(lm), f(rm)
    state.evals[] += 2
    left = (m - a) / 6 * (fa + 4flm + fm)
    right = (b - m) / 6 * (fm + 4frm + fb)
    δ = left + right - whole
    if abs(δ) <= 15tol || depth <= 0
        depth <= 0 && (state.hit_limit[] = true)
        state.err[] += abs(δ) / 15
        return left + right + δ / 15
    end
    return _simpson(f, a, lm, m, fa, flm, fm, left, tol / 2, depth - 1, state) +
           _simpson(f, m, rm, b, fm, frm, fb, right, tol / 2, depth - 1, state)
end

end # module

using .QuickQuad, Test
import REPL                          # makes @doc render docstrings as text outside the REPL

println(integrate(sin, 0, π))
println(@doc integrate)

results = @testset "QuickQuad" begin
    @testset "exact for cubics" begin
        @test integrate(x -> x^3 - 2x + 1, -1, 2).value ≈ 3.75
        @test integrate(x -> 5.0, 0, 4).evaluations == 5            # accepted at once: one refinement only
    end
    @testset "accuracy and honest error estimates" begin
        for (f, a, b, exact) in ((exp, 0, 1, ℯ - 1), (x -> 1 / (1 + x^2), 0, 1, π / 4), (sqrt, 0, 1, 2 / 3))
            r = integrate(f, a, b; atol=1e-9)
            @test abs(r.value - exact) < 1e-8
            @test abs(r.value - exact) <= 10 * r.error + 1e-12      # the estimate is not wildly optimistic
        end
    end
    @testset "limits and validation" begin
        @test integrate(cos, π / 2, 0).value ≈ -1
        @test integrate(cos, 1, 1).value == 0
        @test_throws ArgumentError integrate(cos, 0, Inf)
        @test_throws ArgumentError integrate(cos, 0, 1; atol=0)
    end
    @testset "warning at the depth limit" begin
        @test_logs (:warn, r"maximum recursion depth") integrate(x -> sin(1 / x), 1e-6, 1; maxdepth=8)
    end
    @testset "types" begin
        @test @inferred(integrate(exp, 0.0, 1.0)) isa QuadResult{Float64}
    end
end
println("all passed: ", Test.get_test_counts(results).fails == 0)
```

**Results.** `integrate(sin, 0, π)` prints `QuadResult(2.0000000000… ± 1.…e-11, … evaluations)` through the custom `show` method. `@doc integrate` displays the docstring as the REPL's `?integrate` would. The test suite prints a summary table with 14 passing tests in five nested testsets. The constant function is accepted after one refinement (5 evaluations); the integrals of exp, 1/(1 + x²) and √x (which has an infinite derivative at 0) all meet the tolerance, and the actual errors are within the reported estimates; reversed limits give the negated integral; invalid input raises `ArgumentError` with an informative message; the wildly oscillating sin(1/x) near 0 with a small depth limit triggers the warning, which `@test_logs` checks.

**Line by line.**

- The `module` creates a namespace; `export` lists the public interface, and the helper `_simpson` (leading underscore by convention) stays internal. `using .QuickQuad` loads a module defined in the current file (Module 12).
- `QuadResult{T<:AbstractFloat}` is a parametric immutable struct (Module 8) with a concrete field type, so results are cheap and type-stable; the custom `show` method makes it print readably.
- Validation happens at the public entry point, with error messages that include the offending values. Reversed limits are handled by recursion with the sign flipped, which keeps the core algorithm simple.
- The mutable bookkeeping (evaluation count, depth-limit flag, accumulated error estimate) lives in a named tuple of `Ref`s passed down the recursion, instead of in globals, so the function is reentrant and thread-safe.
- `_simpson` is the adaptive Simpson rule of Module 20 with a Richardson correction. Each accepted panel adds |δ|/15 to the error estimate, which is the standard estimate of the corrected Simpson error.
- The `@warn` call carries the depth limit as structured data, and `@test_logs` matches the message with a regular expression.
- The test suite is organised by property, mirrors the checklist of 29.2, and includes a test of the error estimate's honesty: a quadrature routine whose reported error is far smaller than its true error is dangerous even if its values are usually right.
:::
