---
title: Error Handling
part: Part II · The Julia Way
focus: ★★ Important
time: 7 h
summary: Exceptions and the built-in exception types (ArgumentError, DomainError, BoundsError, KeyError, MethodError, DimensionMismatch, OverflowError, InexactError, ErrorException); throw and error; try/catch/else/finally, catching selectively and rethrow; custom exception types carrying data, with showerror; choosing between throwing, returning nothing and tryparse-style APIs; assertions; guaranteed cleanup with finally and do-blocks; warnings and logging with @info, @warn, @error and @debug; the cost of exceptions. Project: a fault-tolerant batch runner that classifies failures, retries transient errors and reports a summary.
---

Programs fail: input files are malformed, iterations don't converge, a value is out of range, a network share disappears. Julia reports such conditions with **exceptions**, values that are *thrown* at the point where the problem is detected and *caught* by whoever knows how to handle it. This module covers how to signal errors clearly, how to handle them without hiding bugs, and how to make sure resources are cleaned up whatever happens.

## 11.1 Throwing exceptions

An exception is an ordinary value of a type that is a subtype of `Exception`. `throw(e)` stops the current computation and unwinds the call stack until something catches `e`; if nothing does, the program stops and prints the error.

```julia error
function harmonic_mean(xs)
    isempty(xs) && throw(ArgumentError("harmonic_mean of an empty collection"))
    any(x -> x <= 0, xs) && throw(DomainError(xs, "all values must be positive"))
    return length(xs) / sum(1 / x for x in xs)
end
println(harmonic_mean([1.0, 2.0, 4.0]))
println(harmonic_mean([1.0, -2.0]))
```

Choose the exception type that says what went wrong:

| Exception | Meaning | Typical source |
|---|---|---|
| `ArgumentError(msg)` | an argument is invalid | your own input checks |
| `DomainError(val, msg)` | a value is outside the function's mathematical domain | `sqrt(-1.0)`, `log(-1)` |
| `BoundsError` | index out of range | `v[0]` |
| `KeyError(key)` | key not in a dictionary | `d["missing"]` |
| `MethodError` | no method for these argument types | `1 + "a"` |
| `DimensionMismatch(msg)` | array sizes don't fit together | `[1, 2] + [1, 2, 3]` |
| `OverflowError`, `InexactError` | a result doesn't fit or can't be converted exactly | `Int8(300)` |
| `DivideError` | integer division by zero | `1 ÷ 0` |
| `ErrorException(msg)` | a generic error, created by `error(msg)` | anything else |

`error("message")` is shorthand for `throw(ErrorException("message"))`. It is fine for scripts, but in reusable code prefer a specific type, so that callers can catch exactly the errors they know how to handle.

## 11.2 Catching exceptions

`try … catch … end` runs a block and, if an exception is thrown inside it, runs the `catch` block instead of stopping:

```julia
function parse_temperature(s)
    try
        return parse(Float64, s)
    catch e
        if e isa ArgumentError
            println("  could not parse $(repr(s)): ", e.msg)
            return NaN
        end
        rethrow()                           # anything else is not ours to handle
    end
end
for s in ["21.5", "-3e2", "twenty", ""]
    println(s, " → ", parse_temperature(s))
end
```

- `catch e` binds the exception to `e`, so you can inspect its type and fields.
- **Catch selectively.** Test `e isa SomeType` and call `rethrow()` for everything else. A bare `catch` that swallows every exception also swallows `MethodError`s from typos, `InterruptException` from Ctrl-C and out-of-memory errors, turning bugs into silent wrong results.
- `rethrow()` re-throws the current exception with its original stack trace.

The full form has two more optional clauses:

```julia
function describe_division(a, b)
    local q                                     # declared here so the else block can see it
    try
        q = a ÷ b
    catch e
        e isa DivideError || rethrow()
        println("  $a ÷ $b: division by zero")
    else
        println("  $a ÷ $b = $q")                # runs only if no exception was thrown
    finally
        println("  (done with $a, $b)")         # runs always, exception or not
    end
end
describe_division(7, 2)
describe_division(7, 0)
```

`else` (Julia 1.8+) runs when the `try` block succeeds, which keeps the `try` block minimal (each clause has its own scope, hence the `local q` declaration that makes `q` visible in `else`): only the code that can throw the exception you expect belongs inside it. `finally` runs **in every case**, including when an exception propagates out or the block `return`s early, which makes it the place for cleanup.

`try` is also an expression: its value is the value of whichever block ran last, so `x = try parse(Int, s) catch; 0 end` works, although `something(tryparse(Int, s), 0)` says the same more clearly.

:::quiz multi
Which statements about `try`/`catch` are true? (Select all that apply.)
- [x] code in `finally` runs even if the `try` block executes a `return`
- [ ] a bare `catch` (with no type check) is good practice because it makes programs robust
- [x] `rethrow()` inside a `catch` block propagates the same exception with its original stack trace
- [x] the `else` block runs only when the `try` block threw no exception
- [ ] variables assigned inside `try` are visible after the `end` at the top level of a file
> `finally` always runs on the way out. Catching everything hides bugs (typos become `MethodError`s that you would silently ignore) and even Ctrl-C. `rethrow()` keeps the original backtrace, unlike `throw(e)`. `try` blocks introduce a local scope, like loops, so at the top level of a file assignments inside them create locals (use `global`, or better, a function).
:::

## 11.3 Custom exception types

When a failure carries useful information, define your own exception type: a struct that subtypes `Exception`, with fields for the data. Add a `showerror` method to control the message:

```julia
struct ConvergenceError <: Exception
    method::String
    iterations::Int
    residual::Float64
end
Base.showerror(io::IO, e::ConvergenceError) =
    print(io, "ConvergenceError: ", e.method, " did not converge in ", e.iterations,
          " iterations (last residual ", e.residual, ")")

function fixed_point(g, x0; tol=1e-12, maxiter=50)
    x = x0
    for k in 1:maxiter
        xnew = g(x)
        abs(xnew - x) < tol && return xnew
        x = xnew
    end
    throw(ConvergenceError("fixed-point iteration", maxiter, abs(g(x) - x)))
end

println(fixed_point(cos, 1.0; maxiter=200))            # the Dottie number, cos x = x
try
    fixed_point(x -> 3.9x * (1 - x), 0.3)               # the chaotic logistic map never settles
catch e
    e isa ConvergenceError || rethrow()
    println("caught: ", sprint(showerror, e))
    println("the caller can use the data: iterations = ", e.iterations, ", residual ≈ ", round(e.residual; sigdigits=3))
end
```

The caller can now react precisely (retry with more iterations, switch to a more robust method, report the residual) instead of parsing an error string. Packages commonly define a small hierarchy, e.g. `abstract type SolverError <: Exception end` with concrete subtypes, so that callers can catch the whole family with `e isa SolverError`.

## 11.4 Throw, return nothing, or return a flag?

Not every failure should be an exception. A useful rule:

- **Throw** when the caller made a mistake or the situation is truly exceptional: invalid arguments, violated invariants, impossible states. Most callers can't do anything sensible except stop, and the error message tells the programmer what to fix.
- **Return `nothing`** (documented with a `Union{T,Nothing}` return type) when "no result" is an ordinary, expected outcome that callers will routinely check: searching (`findfirst`), parsing user input (`tryparse`), looking up an optional setting (`get(d, k, nothing)`).
- Offer **both** when both uses exist, as Base does with `parse`/`tryparse`.

```julia
function lookup_mass(element)
    masses = Dict("H" => 1.008, "C" => 12.011, "O" => 15.999)
    return get(masses, element, nothing)          # absence is normal: return nothing
end

function molar_mass(formula::Vector{Pair{String,Int}})
    total = 0.0
    for (el, n) in formula
        n > 0 || throw(ArgumentError("count of $el must be positive"))   # a caller bug: throw
        m = lookup_mass(el)
        m === nothing && throw(ArgumentError("unknown element $(repr(el))"))
        total += n * m
    end
    return total
end

println(lookup_mass("C"), " ", lookup_mass("Xx"))
println(molar_mass(["C" => 2, "H" => 6, "O" => 1]))
r = tryparse(Int, "12a")
println(r === nothing ? "not a number" : r)
```

:::quiz single
You are writing `find_peak(spectrum, window)`. Which design is best when `window` is an empty range, and when the spectrum simply has no peak inside the window?
- [ ] return `nothing` in both cases, so callers never see exceptions
- [x] throw an `ArgumentError` for the empty window, and return `nothing` when there is no peak
- [ ] throw in both cases, since both mean the function could not produce an answer
- [ ] return `-1` in both cases, as C functions do
> An empty window is a mistake by the caller: throwing reports it at once with a clear message. "No peak in this window" is an ordinary outcome that callers will check for, so a `Union{Int,Nothing}` result fits it. Sentinel values like `-1` are easy to forget to check and can be valid data.
:::

### Assertions

`@assert cond "message"` throws an `AssertionError` if `cond` is false. Use it for **internal consistency checks** ("this can't happen if my code is right"), not for validating user input: the documentation notes that assertions may be disabled at some optimisation levels in future, so code must not rely on them to reject bad arguments.

```julia
function normalise(p)
    s = sum(p)
    q = p ./ s
    @assert sum(q) ≈ 1 "normalised probabilities must sum to 1"
    return q
end
println(normalise([1, 2, 5]))
```

## 11.5 Guaranteed cleanup

Resources that must be released (files, locks, network connections, temporary directories) need cleanup on every path out of a block, including errors. `finally` guarantees it:

```julia
function process_lines(path)
    io = open(path)
    try
        return count(line -> startswith(line, "#"), eachline(io))
    finally
        close(io)                               # runs on success, on error, and on return
        println("  closed ", basename(path), ": ", !isopen(io))
    end
end

path = tempname()
write(path, "# header\n1 2\n# comment\n3 4\n")
println("comment lines: ", process_lines(path))
rm(path)
```

Better still, most resource-opening functions accept a function as their first argument, which they call and then clean up after, so a **do-block** gives the same guarantee without writing the `finally` yourself:

```julia
path = tempname()
open(path, "w") do io                  # the file is closed when the block ends, whatever happens
    for k in 1:3
        println(io, "line ", k)
    end
end
n = open(path) do io
    length(readlines(io))
end
println(n, " lines")
mktempdir() do dir                     # a temporary directory, deleted afterwards
    p = joinpath(dir, "data.txt")
    write(p, "temporary")
    println(isfile(p), " ", read(p, String))
end
rm(path)
```

Writing your own function in the same style takes one `try`/`finally`: `with_resource(f) = (r = acquire(); try f(r) finally release(r) end)`. Module 25 covers files and I/O in detail.

## 11.6 Warnings and logging

Not every problem should stop the program. The logging macros report conditions with a severity level, a message and optional key–value data, to standard error:

```julia warn
function fit_line(x, y)
    length(x) == length(y) || throw(DimensionMismatch("x and y have different lengths"))
    length(x) < 5 && @warn "fitting a line to very few points" n = length(x)
    x̄, ȳ = sum(x) / length(x), sum(y) / length(y)
    slope = sum((x .- x̄) .* (y .- ȳ)) / sum((x .- x̄) .^ 2)
    @info "fit complete" slope intercept = ȳ - slope * x̄
    return slope, ȳ - slope * x̄
end
fit_line([1.0, 2.0, 3.0], [2.1, 3.9, 6.2])
@debug "this is hidden unless debug logging is enabled for the module"
```

`@debug`, `@info`, `@warn` and `@error` are the four standard levels. Logging is configurable without changing the code: the environment variable `JULIA_DEBUG=MyModule` enables `@debug` output for one module, and the `Logging` standard library can redirect messages to a file, filter them by level, or capture them in tests (`@test_logs`). Prefer logging to `println` for diagnostics in library code: callers can silence or redirect it.

## 11.7 The cost of exceptions

Throwing and catching an exception is **slow** compared with an ordinary branch: the runtime must unwind the stack and record a backtrace. Code that uses exceptions for expected situations in a hot loop pays for it:

```julia
function count_ints_try(strings)
    n = 0
    for s in strings
        try
            parse(Int, s)
            n += 1
        catch
        end
    end
    return n
end
count_ints_tryparse(strings) = count(s -> tryparse(Int, s) !== nothing, strings)

data = [isodd(k) ? string(k) : "x$k" for k in 1:20_000]
count_ints_try(data[1:10]); count_ints_tryparse(data[1:10])
t1 = @elapsed n1 = count_ints_try(data)
t2 = @elapsed n2 = count_ints_tryparse(data)
println("try/catch: $n1 in $(round(t1 * 1000; digits=1)) ms;  tryparse: $n2 in $(round(t2 * 1000; digits=2)) ms")
```

Half the inputs fail, and the exception version is typically tens to hundreds of times slower. (The empty `catch` is there only to measure the cost; don't write one in real code.) When failures are frequent, use a non-throwing API; when they are rare, exceptions cost nothing on the success path.

## Exercises

:::exercise Newton's method with a convergence error
Define `struct NewtonFailure <: Exception` with fields `x::Float64` (the last iterate), `iterations::Int` and `reason::String`, and a `Base.showerror` method. Then write `newton(f, df, x0; tol=1e-12, maxiter=50)` that iterates xₙ₊₁ = xₙ − f(xₙ)/f′(xₙ) and returns the root when |xₙ₊₁ − xₙ| < tol. It must throw a `NewtonFailure`:

- with reason `"zero derivative"` if `df(x) == 0` at some iterate (before dividing);
- with reason `"not finite"` if an iterate becomes `Inf` or `NaN`;
- with reason `"max iterations"` if `maxiter` iterations are not enough.

```julia starter
struct NewtonFailure <: Exception
    x::Float64
    iterations::Int
    reason::String
end
function newton(f, df, x0; tol=1e-12, maxiter=50)
    x = x0
    for k in 1:maxiter
        x = x - f(x) / df(x)
    end
    return x
end
```

```julia solution
struct NewtonFailure <: Exception
    x::Float64
    iterations::Int
    reason::String
end
Base.showerror(io::IO, e::NewtonFailure) =
    print(io, "NewtonFailure: ", e.reason, " after ", e.iterations, " iterations (x = ", e.x, ")")

function newton(f, df, x0; tol=1e-12, maxiter=50)
    x = float(x0)
    for k in 1:maxiter
        d = df(x)
        d == 0 && throw(NewtonFailure(x, k - 1, "zero derivative"))
        xnew = x - f(x) / d
        isfinite(xnew) || throw(NewtonFailure(x, k, "not finite"))
        abs(xnew - x) < tol && return xnew
        x = xnew
    end
    throw(NewtonFailure(x, maxiter, "max iterations"))
end
```

```julia tests
@check_close newton(x -> x^2 - 2, x -> 2x, 1.0) sqrt(2) 1e-12
@check_close newton(x -> cos(x) - x, x -> -sin(x) - 1, 1) 0.7390851332151607 1e-12
@check_throws NewtonFailure newton(x -> x^2 + 1, x -> 2x, 0.0)
reason(f) = try f(); "no error" catch e; e isa NewtonFailure ? e.reason : "other" end
@check_eq reason(() -> newton(x -> x^2 + 1, x -> 2x, 0.0)) "zero derivative"
@check_eq reason(() -> newton(x -> x^2 + 1, x -> 2x, 0.5; maxiter=30)) "max iterations"
@check_eq reason(() -> newton(x -> cbrt(x), x -> cbrt(x)^-2 / 3, 1.0; maxiter=2000)) "not finite"
@check occursin("zero derivative", sprint(showerror, NewtonFailure(1.0, 3, "zero derivative")))
check_done()
```

**Line by line.** `float(x0)` makes the iterate floating point even for an integer start. The derivative is checked **before** dividing, so the failure is reported with a meaningful reason instead of producing `Inf`. x² + 1 has no real root: starting at 0 the derivative is zero immediately, and starting at 0.5 the iterates wander chaotically forever, exhausting `maxiter`. For f(x) = ∛x, Newton's method is famous for *diverging*: each step maps x to −2x, so the iterate doubles in size until it overflows to `Inf`, which `isfinite` catches. The exception carries the last iterate, the iteration count and the reason, so callers can decide what to do; the test helper `reason` extracts it with a `try`/`catch` expression, rethrowing nothing and mapping other exceptions to `"other"`.
:::

:::exercise A configuration parser with line-numbered errors
Write a parser for simple configuration text with lines `key = value`, blank lines and comments starting with `#`:

- define `struct ConfigError <: Exception` with fields `line::Int` and `msg::String`, and a `showerror` that prints `config line N: msg`;
- `parse_config(text)` returns a `Dict{String,String}` of stripped keys and values; it throws a `ConfigError` with the right line number for a line without `=`, for an empty key, and for a key that appears twice;
- `config_or_defaults(text, defaults)` returns the parsed configuration merged over `defaults` (parsed values win), or, if parsing fails, logs nothing and returns a **copy** of `defaults` together with the error, as a tuple `(dict, error_or_nothing)`.

```julia starter
struct ConfigError <: Exception
    line::Int
    msg::String
end
parse_config(text) = Dict{String,String}()
config_or_defaults(text, defaults) = (defaults, nothing)
```

```julia solution
struct ConfigError <: Exception
    line::Int
    msg::String
end
Base.showerror(io::IO, e::ConfigError) = print(io, "config line ", e.line, ": ", e.msg)

function parse_config(text)
    cfg = Dict{String,String}()
    for (n, raw) in enumerate(split(text, '\n'))
        line = strip(raw)
        (isempty(line) || startswith(line, '#')) && continue
        i = findfirst('=', line)
        i === nothing && throw(ConfigError(n, "expected 'key = value', got $(repr(line))"))
        key = strip(line[1:prevind(line, i)])
        value = strip(line[nextind(line, i):end])
        isempty(key) && throw(ConfigError(n, "empty key"))
        haskey(cfg, key) && throw(ConfigError(n, "duplicate key $(repr(key))"))
        cfg[String(key)] = String(value)
    end
    return cfg
end

function config_or_defaults(text, defaults)
    try
        return merge(defaults, parse_config(text)), nothing
    catch e
        e isa ConfigError || rethrow()
        return copy(defaults), e
    end
end
```

```julia tests
txt = """
# simulation settings
steps = 1000
dt = 0.01
name = run A = first try
"""
c = parse_config(txt)
@check_eq c Dict("steps" => "1000", "dt" => "0.01", "name" => "run A = first try")
lineof(t) = try parse_config(t); 0 catch e; e isa ConfigError ? e.line : -1 end
@check_eq lineof("a = 1\nb 2\n") 2
@check_eq lineof("a = 1\n\n = 3") 3
@check_eq lineof("x = 1\n# c\nx = 2") 3
@check_eq sprint(showerror, ConfigError(7, "oops")) "config line 7: oops"
d = Dict("steps" => "10", "seed" => "42")
cfg, err = config_or_defaults("steps = 500", d)
@check_eq cfg Dict("steps" => "500", "seed" => "42")
@check err === nothing
cfg2, err2 = config_or_defaults("steps 500", d)
@check cfg2 == d && cfg2 !== d
@check err2 isa ConfigError && err2.line == 1
@check_throws MethodError config_or_defaults(42, d)
check_done()
```

**Line by line.** Each line is stripped and skipped if blank or a comment. `findfirst('=', line)` finds the *first* equals sign, so values may themselves contain `=` (the "name" test). Splitting around it uses `prevind`/`nextind` rather than `i - 1`/`i + 1`, which stays correct even if a multi-byte character sits next to the `=` (Module 4). Each error carries its line number, computed by `enumerate` over the raw lines so that blank and comment lines are counted. In `config_or_defaults`, the `try` catches only `ConfigError`; anything else (here, passing a number instead of text, which raises a `MethodError` inside `split`) is a programming error and is rethrown, as the last test checks. Returning a *copy* of the defaults means the caller can modify the result without corrupting the shared defaults.
:::

## Challenge questions

**1.** Why is `catch` without a type check considered harmful, and what exactly can it hide?

:::answer Answer
It catches every exception, including those that indicate bugs in the code inside the `try` (a misspelt function name throws `UndefVarError`, a wrong argument type throws `MethodError`, an off-by-one index throws `BoundsError`), and system-level events such as `InterruptException` (Ctrl-C) and `OutOfMemoryError`. The program then continues with a fallback value as if an expected failure had occurred, so the bug produces silently wrong results far from its cause. Catch only the types you expect, and `rethrow()` the rest.
:::

**2.** A numerical library function returns `NaN` when an iteration fails to converge instead of throwing. What are the advantages and disadvantages?

:::answer Answer
Advantages: no exception overhead, the function can be used in vectorised or GPU code where exceptions are awkward, and one failure in a large batch doesn't abort the batch. Disadvantages: NaN propagates silently through later arithmetic, so the failure surfaces far away (or not at all, since comparisons with NaN are false), and NaN carries no information about why it failed. A common compromise is to return a result object with a status (`(value = x, converged = false, iterations = k)`), or to throw by default and provide a keyword such as `throw_on_failure=false`.
:::

**3.** Why does `finally` matter even in a language with a garbage collector?

:::answer Answer
The garbage collector reclaims *memory*, and only at some unspecified later time. Other resources (open files and their buffered writes, locks, network sockets, GPU memory, temporary files, database transactions) must be released promptly and deterministically, and many are limited (an operating system allows only so many open files). `finally` and do-block functions guarantee release at the end of the block on every path, including exceptions; finalizers run by the GC give no such timing guarantee.
:::

## Module project: a fault-tolerant batch runner

**Goal.** Scientific workflows run many jobs (simulations, fits, file conversions), and some fail. Write a runner that executes a list of named jobs and:

1. classifies each failure: **transient** errors (a custom `TransientError`, such as a flaky file system) are retried up to 3 times with exponential back-off; **invalid input** (`ArgumentError`, `DomainError`) fails immediately; **anything else** is treated as a bug, reported with its type, and the run continues;
2. records for each job the outcome, the number of attempts and the elapsed time, using `finally` so that timing is recorded on every path;
3. never lets one job's failure stop the others, but stops the whole batch on `InterruptException` (Ctrl-C);
4. prints a summary table and the details of every failure.

The jobs are simulated, including a deterministic "flaky sensor" that fails the first few times it is called.

:::answer Full solution with line-by-line explanation
```julia
using Printf

struct TransientError <: Exception
    msg::String
end
Base.showerror(io::IO, e::TransientError) = print(io, "TransientError: ", e.msg)

mutable struct JobResult
    name::String
    outcome::Symbol            # :ok, :invalid, :gave_up, :bug
    attempts::Int
    seconds::Float64
    value::Any
    error::Union{Nothing,Exception}
end

classify(e::TransientError) = :transient
classify(e::Union{ArgumentError,DomainError}) = :invalid
classify(e::InterruptException) = :interrupt
classify(e::Exception) = :bug

function run_job(name, f; max_attempts=3, base_delay=0.01)
    r = JobResult(name, :ok, 0, 0.0, nothing, nothing)
    t0 = time()
    try
        while true
            r.attempts += 1
            try
                r.value = f()
                r.outcome = :ok
                return r
            catch e
                kind = classify(e)
                kind === :interrupt && rethrow()                 # never swallow Ctrl-C
                r.error = e
                if kind === :transient && r.attempts < max_attempts
                    delay = base_delay * 2^(r.attempts - 1)        # exponential back-off
                    @printf("  %-14s attempt %d failed (%s); retrying in %.0f ms\n",
                            name, r.attempts, e.msg, 1000delay)
                    # sleep(delay) in a real system; skipped here to keep the demo fast
                    continue
                end
                r.outcome = kind === :transient ? :gave_up : kind
                return r
            end
        end
    finally
        r.seconds = time() - t0                                  # recorded on every path
    end
end

# ---- simulated jobs ----
function make_flaky(failures)
    calls = Ref(0)                                               # a mutable counter captured by the closure
    return () -> begin
        calls[] += 1
        calls[] <= failures && throw(TransientError("sensor busy (call $(calls[]))"))
        return 21.7 + 0.1 * calls[]
    end
end

jobs = [
    "integrate"     => () -> sum(1 / k^2 for k in 1:10^6),
    "flaky sensor"  => make_flaky(2),            # fails twice, then works
    "dead sensor"   => make_flaky(10),           # never recovers within 3 attempts
    "bad input"     => () -> sqrt(-1.0),         # DomainError: invalid input
    "missing key"   => () -> Dict("a" => 1)["b"],  # KeyError: a bug in the job
    "matrix"        => () -> round(sum(inv([4.0 1; 2 3])); digits=6),
    "typo"          => () -> lenght([1, 2, 3]),  # UndefVarError: a bug
]

results = JobResult[]
for (name, f) in jobs
    push!(results, run_job(name, f))
end

println("\n", rpad("job", 15), rpad("outcome", 10), "attempts      time    value")
for r in results
    @printf("%-15s%-10s%8d  %8.2f ms   %s\n", r.name, r.outcome, r.attempts, 1000r.seconds,
            r.outcome === :ok ? string(r.value) : "—")
end

failed = filter(r -> r.outcome !== :ok, results)
println("\n", length(results) - length(failed), " succeeded, ", length(failed), " failed:")
for r in failed
    println("  ", rpad(r.name, 14), " [", r.outcome, "] ", sprint(showerror, r.error))
end
```

**Classifying by dispatch.** `classify` is four methods; Julia picks the most specific one for the exception's type, so the retry policy reads like a table and is easy to extend (a new transient type just needs one more method). `Union{ArgumentError,DomainError}` covers both kinds of invalid input with one method.

**Retries.** The inner `try` runs one attempt. On a transient error the loop `continue`s with an exponentially growing delay (10 ms, 20 ms, 40 ms…, the standard back-off that avoids hammering a struggling resource); the actual `sleep` is commented out so the demo runs instantly. After `max_attempts` the job is marked `:gave_up`, keeping the last error.

**Never swallow interrupts.** `InterruptException` is classified separately and rethrown, so pressing Ctrl-C stops the whole batch instead of being recorded as one failed job: the selective-catch principle of section 11.2.

**Guaranteed bookkeeping.** The outer `try`/`finally` records the elapsed time whether the job succeeded, failed, or is being interrupted; the `return r` statements inside the `try` still trigger the `finally` block before the function returns.

**Simulated failures.** `make_flaky(n)` returns a closure with its own call counter stored in a `Ref` (a one-element mutable container): the first `n` calls throw `TransientError`, later calls succeed. "flaky sensor" therefore succeeds on attempt 3, while "dead sensor" gives up. `sqrt(-1.0)` throws a `DomainError` (invalid input, no retry); the `KeyError` and the misspelt `lenght` (an `UndefVarError`) are classified as bugs, reported with their full messages, and the remaining jobs still run.
:::
