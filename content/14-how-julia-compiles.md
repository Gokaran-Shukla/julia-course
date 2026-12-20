---
title: How Julia Compiles
part: Part III · Performance
focus: ★★★ Core
time: 9 h
summary: The compilation pipeline in detail (parsing, macro expansion, lowering, type inference, optimisation, LLVM, native code) and the tools that show each stage (Meta.parse, @macroexpand, @code_lowered, @code_typed, @code_llvm, @code_native); methods, method instances and specialisation, including when Julia deliberately does not specialise (@nospecialize, Function, Type and Vararg arguments); type inference, inferred return types and what makes them abstract; inlining, constant propagation and compile-time evaluation; world age, redefining methods, invokelatest and invalidation; compilation latency and how precompilation, precompile statements and package images reduce it. Project: a compilation profiler that separates compile time from run time and flags functions whose return type can't be inferred.
---

Module 1 sketched how Julia turns source code into machine code: lazily, the first time a function is called with particular argument types, specialised for those types. Part III is about performance, and performance in Julia is mostly about **helping that compiler**: giving it code whose types it can infer, so it can produce the same machine code a C compiler would. This module looks at the compiler closely enough that the rules of Module 15 stop being folklore and become consequences.

## 14.1 The pipeline, stage by stage

```julia
ex = Meta.parse("y = 2x + sin(x)")          # text → expression tree
println(ex, "   ", typeof(ex), "   ", ex.head, "   ", ex.args)
dump(Meta.parse("2x + 1"))                  # the full tree structure
println(@macroexpand @assert x > 0 "x must be positive")   # macros are expanded before lowering
```

Parsing produces an `Expr`, Julia's representation of code as data (Module 17 manipulates these directly). **Macros** run next, transforming expressions into other expressions. Then **lowering** turns structured code into a flat sequence of simple statements with explicit control flow:

```julia
using InteractiveUtils
function clamp_sum(v, lo, hi)
    s = zero(eltype(v))
    for x in v
        s += clamp(x, lo, hi)
    end
    return s
end
display(@code_lowered clamp_sum([1, 5, 9], 2, 8))
```

The `for` loop has become calls to `iterate`, a test for `nothing`, and `goto`s: exactly the iteration protocol of Module 10. Lowered code is still untyped and generic. The decisive step is **type inference**, run when the function is first called with concrete argument types:

```julia
using InteractiveUtils
function clamp_sum(v, lo, hi)
    s = zero(eltype(v))
    for x in v
        s += clamp(x, lo, hi)
    end
    return s
end
display(@code_typed clamp_sum([1, 5, 9], 2, 8))
```

Every statement now has a type annotation (`::Int64`), the calls to `iterate`, `clamp` and `+` have been **inlined** into primitive operations (`Base.slt_int`, `Base.add_int`, `Base.arrayref`-style memory loads), and the return type is known. From here, LLVM produces optimised native code, which `@code_llvm` and `@code_native` show. The whole loop compiles to a handful of instructions per element, often vectorised with SIMD.

:::flow What happens on the first call of a method with new argument types
call f(args) -> [method lookup by argument types] -> method -> [already compiled for these types?] -> run native code
method -> [no: type inference + optimisation] -> typed IR -> [LLVM] -> native code -> [cache it] -> run native code
:::

## 14.2 Methods, method instances and specialisation

A **method** is what you write (`f(x::Number) = …`). A **method instance** is that method specialised for concrete argument types (`f(::Int64)`, `f(::Float64)`); each has its own inferred, optimised and compiled code. You can watch them appear:

```julia
f(x) = 2x + 1
count_instances(m::Method) = length(collect(Base.specializations(m)))
m = only(methods(f))
println("instances before any call: ", count_instances(m))
f(1); f(2); f(3)                     # Int64: compiled once, reused
println("after three Int calls:     ", count_instances(m))
f(1.0); f(1//2); f(Int8(3))
println("after Float64, Rational, Int8: ", count_instances(m))
for mi in Base.specializations(m)
    println("   ", mi.specTypes)
end
```

Each distinct combination of argument types creates one method instance, compiled once and cached. This is why Julia code is fast *and* generic: you write `f` once, and the compiler writes a specialised version for every type you use it with.

### When Julia does not specialise

Specialising on every argument could compile an unbounded number of versions, so Julia applies a few heuristics: it does **not** specialise on an argument of type `Function`, `Type` or `Vararg` if the function only passes it on to another function without calling it (it still specialises when the function calls it). You can also ask for less specialisation explicitly, for code where compile time matters more than run time:

```julia
function describe(@nospecialize(x))
    return string(typeof(x), " with ", sizeof(x), " bytes")
end
describe(1); describe(1.0); describe("abc"); describe([1, 2]); describe((1, 2.0))
println(length(collect(Base.specializations(only(methods(describe))))), " instance(s) for 5 argument types")
println(describe(:sym))
```

`@nospecialize` makes Julia compile one generic version for all argument types (with dynamic dispatch inside). It is used in code that handles many types but isn't performance-critical, such as printing, logging and REPL utilities, to keep compilation latency down.

## 14.3 Type inference

Type inference works out, for each method instance, the type of every variable and the return type. You can query its conclusions:

```julia
using InteractiveUtils
pos(x) = x > 0 ? x : 0               # returns x's type or Int
safe_pos(x) = x > 0 ? x : zero(x)    # always returns x's type
println(Base.return_types(pos, (Int,)), " ", Base.return_types(pos, (Float64,)))
println(Base.return_types(safe_pos, (Float64,)))
println(Base.return_types(parse, (Type{Int}, String)))
first_or_nothing(v) = isempty(v) ? nothing : v[1]
println(Base.return_types(first_or_nothing, (Vector{Float64},)))
read_any(d::Dict{String,Any}, k) = d[k]
println(Base.return_types(read_any, (Dict{String,Any}, String)))
```

- `pos(::Int)` is inferred as `Int64`, but `pos(::Float64)` as `Union{Float64, Int64}`: the function returns *different types depending on a value*, so the compiler can only describe the result as a union. Small unions are handled efficiently (Module 8), but every caller now has to branch on the type. `safe_pos` uses `zero(x)` and is **type-stable**: the return type depends only on the argument types.
- `first_or_nothing` returns `Union{Nothing, Float64}`: intentional, fine.
- `read_any` returns `Any`: values from a `Dict{String,Any}` can be anything, so everything downstream of them is dynamically typed. This is the main way type instability enters real code: containers with abstract element types, untyped struct fields, and global variables.

**Type stability** (the output type is determined by the input types, not their values) is the property the next module is built around. `@code_warntype` highlights every non-concrete type in a method instance; we will use it heavily in Module 15.

:::quiz multi
Which of these functions are type-stable for a `Float64` argument? (Select all that apply.)
- [x] `f(x) = x > 0 ? x : zero(x)`
- [ ] `g(x) = x > 0 ? x : 0`
- [x] `h(x) = x > 0 ? sqrt(x) : NaN`
- [ ] `k(x) = x > 0 ? x : nothing` (if a concrete type is required)
- [x] `m(x) = round(Int, x)`
> `f` and `h` always return a `Float64`. `g` returns a `Float64` or an `Int` depending on the value of `x`. `k` returns `Union{Float64, Nothing}`, which is not concrete (although it is a small union the compiler handles well, and often intended). `round(Int, x)` always returns an `Int`.
:::

## 14.4 Inlining, constant propagation and compile-time evaluation

After inference, the optimiser **inlines** small callees (replaces the call with the callee's body), which removes call overhead and, more importantly, exposes the combined code to further optimisation. Combined with **constant propagation**, it can make whole computations disappear:

```julia
using InteractiveUtils
area(r) = π * r^2
total_area() = area(1.0) + area(2.0)          # all inputs are constants
display(@code_typed total_area())

@inline square(x) = x * x                     # @inline: a strong hint to inline
@noinline cube(x) = x * x * x                 # @noinline: keep it as a call (e.g. for profiling)
use(x) = square(x) + cube(x)
display(@code_typed use(3))
```

`total_area` compiles to `return 15.707963267948966`: the compiler evaluated the entire function at compile time. `use(3)` shows `square` inlined into a multiplication, while `cube` remains a call (`invoke cube(…)`). Julia inlines automatically based on a cost model; `@inline` and `@noinline` override it. In practice you rarely need either: small functions are inlined anyway, which is why Julia programmers write many small functions without paying for them.

The compiler also tracks the **effects** of each function (does it throw? does it write to memory? is its result always the same for the same arguments?), which `Base.infer_effects(f, argtypes)` displays. Calls to functions it can prove pure may be **evaluated at compile time** when all their arguments are constants, which is what happened to `fib_slow(30)` in Module 3, where the timing came out as nanoseconds until the argument was made a variable.

```julia
fib(n) = n <= 2 ? 1 : fib(n - 1) + fib(n - 2)
fib30() = fib(30)
fib30()
println("constant argument: ", @elapsed(fib30()), " s")    # computed while compiling fib30
n = 30
println("variable argument: ", @elapsed(fib(n)), " s")     # computed at run time
```

## 14.5 World age and redefinition

Julia lets you redefine methods while a program runs (that is how the REPL and Revise.jl work). Compiled code that depended on the old definition is **invalidated** and recompiled when next needed. To keep this sound, every running task sees a fixed snapshot of the method table, called its **world age**: a function that defines a new method with `eval` cannot call that method in the same call, because it is still running in the older world:

```julia error
function define_and_call()
    @eval newly_defined(x) = x + 100     # adds a method in a NEW world
    return newly_defined(1)              # this call runs in the OLD world
end
println(define_and_call())
```

```julia
function define_and_call_latest()
    @eval newly_defined2(x) = x + 100
    return Base.invokelatest(newly_defined2, 1)   # look the method up in the latest world
end
println(define_and_call_latest())
g(x) = 1
h(x) = g(x) + 1
println(h(0))
g(x) = 10                                         # redefine g: h's compiled code is invalidated
println(h(0))                                     # recompiled against the new g
```

`Base.invokelatest` performs a dynamic call in the newest world (slower, but correct); the top level of a script or REPL always runs in the latest world. Invalidation is also a source of latency: loading a package that adds methods to widely used Base functions can invalidate a lot of already-compiled code, which then has to be compiled again. Package authors measure and reduce this with SnoopCompile.jl.

## 14.6 Latency: compile time versus run time

Compilation is the price of specialisation, and it is paid at the first call. You can measure it, and you can move it ahead of time:

```julia
function work(v)
    s = 0.0
    for x in v
        s += sqrt(abs(x)) * sin(x)
    end
    return s
end
v = randn(1000)
stats1 = @timed work(v)          # @timed returns a named tuple instead of printing
stats2 = @timed work(v)
println("first call:  ", round(stats1.time * 1e3; digits=3), " ms (compile time ", round(stats1.compile_time * 1e3; digits=3), " ms)")
println("second call: ", round(stats2.time * 1e3; digits=4), " ms")

precompile(work, (Vector{Float32},))   # compile a specialisation now, without running it
stats3 = @timed work(Float32.(v))
println("Float32 call after precompile: ", round(stats3.time * 1e3; digits=4), " ms, compile ",
        round(stats3.compile_time * 1e3; digits=4), " ms")
```

`precompile(f, argtypes)` compiles a method instance without running it. Packages use the same mechanism at a larger scale: when a package is installed, Julia **precompiles** it and, since Julia 1.9, stores the native code in a **package image** on disk, so loading it later costs milliseconds instead of seconds. Package authors make sure the right method instances are in that image by running a representative workload at precompile time with **PrecompileTools.jl**:

```julia norun
module MyPackage
using PrecompileTools

# … the package code …

@setup_workload begin
    data = rand(100)
    @compile_workload begin          # everything called here is compiled into the package image
        result = analyse(data)
        summary(result)
    end
end
end
```

Other tools in the latency toolbox: `julia --trace-compile=stderr` prints every method instance as it is compiled; `@time` reports compilation percentage; **PackageCompiler.jl** builds a custom system image or a standalone application with everything precompiled; and Julia 1.12's experimental `--trim` mode produces small executables by compiling only what is reachable from an entry point.

:::quiz single
A script takes 8 s, of which the profiler says 7 s is compilation of plotting code. Which change helps most?
- [ ] adding type annotations to every function argument
- [ ] replacing broadcasting with explicit loops
- [x] doing the work in a long-running session (or with packages whose workloads are precompiled into their package images) so the compilation is paid once
- [ ] adding `@inline` to the plotting functions
> Type annotations on arguments don't reduce compilation (functions are specialised on the actual types anyway), loops versus broadcasting changes run time, not compile time, and inlining usually *increases* compile time. Compilation latency is addressed by compiling less often: keep a session alive (Revise), or rely on precompilation and package images (and PackageCompiler for deployment).
:::

## Exercises

:::exercise Make these functions type-stable
Each function below returns the right *values* but is not type-stable. Rewrite each so that its return type depends only on the argument types (the tests check `Base.return_types`):

- `relu(x)` returns `x` if it is positive and zero otherwise; for a `Float64` input it must return a `Float64`, and for an `Int` an `Int`.
- `mean_or_nothing(v)` returns the mean of a vector of numbers, or `nothing` for an empty vector; the result for a `Vector{Int}` must be inferred as `Union{Nothing, Float64}` (small union: fine), not something wider.
- `total_length(words)` returns the total number of characters in a vector of strings; it currently starts its accumulator as `0.0` and converts at the end.

```julia starter
relu(x) = x > 0 ? x : 0
mean_or_nothing(v) = isempty(v) ? nothing : sum(v) / length(v) > 0 ? sum(v) / length(v) : 0
function total_length(words)
    n = 0.0
    for w in words
        n += length(w)
    end
    return n > 0 ? Int(n) : 0.0
end
```

```julia solution
relu(x) = x > 0 ? x : zero(x)
mean_or_nothing(v) = isempty(v) ? nothing : sum(v) / length(v)
function total_length(words)
    n = 0
    for w in words
        n += length(w)
    end
    return n
end
```

```julia tests
rt(f, types) = only(Base.return_types(f, types))
@check_eq relu(-2.5) 0.0
@check_eq relu(3) 3
@check_eq rt(relu, (Float64,)) Float64
@check_eq rt(relu, (Int,)) Int
@check_eq rt(relu, (Float32,)) Float32
@check_eq mean_or_nothing([1, 2, 3, 6]) 3.0
@check_eq mean_or_nothing(Int[]) nothing
@check_eq mean_or_nothing([-1, -3]) -2.0
@check_eq rt(mean_or_nothing, (Vector{Int},)) Union{Nothing,Float64}
@check_eq total_length(["ab", "cde", ""]) 5
@check_eq total_length(String[]) 0
@check_eq rt(total_length, (Vector{String},)) Int
check_done()
```

**Line by line.** `zero(x)` produces a zero of the same type as `x`, so both branches of `relu` have one type. The starter's `mean_or_nothing` also had a value bug hidden by its instability: it replaced negative means by 0, which the `[-1, -3]` test catches. Its fix just returns the mean, giving the intended small union. In `total_length`, starting the accumulator at `0.0` makes it a `Float64`, and the final branch returns either an `Int` or a `Float64`; starting at `0` (an `Int`, the type `length` returns) keeps everything an `Int`. `Base.return_types` asks type inference what each method instance returns, which is how the tests verify stability; Julia's `Test` standard library provides `@inferred f(x)` for the same purpose.
:::

:::exercise A function barrier
Data read from files often arrive in a `Vector{Any}`. Code that loops over such a vector is slow, because every element has an unknown type. A **function barrier** fixes this: convert the data to a concretely typed container once, then pass it to a separate **kernel** function, which is compiled for the concrete type.

Write:

- `kernel(v)` that returns the sum of squares of the deviations from the mean, Σ(xᵢ − x̄)², written as a plain loop;
- `process(raw::Vector{Any})` that narrows `raw` to the tightest element type with `identity.(raw)` (or `[x for x in raw]`), and calls `kernel` on the result.

The tests check the values and that `kernel` is type-stable for `Vector{Float64}` and `Vector{Int}`.

```julia starter
function process(raw::Vector{Any})
    m = sum(raw) / length(raw)
    s = 0
    for x in raw
        s += (x - m)^2
    end
    return s
end
kernel(v) = 0
```

```julia solution
function kernel(v::AbstractVector{<:Real})
    m = sum(v) / length(v)
    s = zero(m)
    for x in v
        s += (x - m)^2
    end
    return s
end

function process(raw::Vector{Any})
    v = identity.(raw)          # Vector{Float64}, Vector{Int}, … : the narrowest element type
    return kernel(v)            # the barrier: kernel is compiled for that concrete type
end
```

```julia tests
@check_close process(Any[1.0, 2.0, 3.0, 4.0]) 5.0
@check_close process(Any[2, 4, 4, 4, 5, 5, 7, 9]) 32.0
@check_close process(Any[1, 2.5]) 1.125
@check typeof(identity.(Any[1.0, 2.0])) == Vector{Float64}
@check_eq only(Base.return_types(kernel, (Vector{Float64},))) Float64
@check_eq only(Base.return_types(kernel, (Vector{Int},))) Float64
data = Any[randn() for _ in 1:10^5]
process(data); kernel(identity.(data))
@check_close process(data) kernel(Float64.(data)) 1e-8
check_done()
```

**Line by line.** `identity.(raw)` broadcasts the identity function, and broadcasting computes the narrowest common element type of the results, so a `Vector{Any}` holding only floats becomes a `Vector{Float64}` (mixed integers and floats become `Vector{Real}`, still better than `Any`, and `float.(raw)` would give `Float64`). The single call `kernel(v)` is a **dynamic dispatch**: Julia looks at the run-time type of `v` once and enters the method instance compiled for it, where everything is concretely typed and the loop runs at full speed. The cost of the barrier is one dynamic call per *dataset* instead of one per *element*. In `kernel`, `s = zero(m)` makes the accumulator a `Float64` from the start (the mean is always a float), which keeps it type-stable even for integer input.
:::

## Challenge questions

**1.** Why does Julia compile functions at their first call rather than ahead of time like C, or by interpreting like Python?

:::answer Answer
Ahead-of-time compilation requires knowing the types in advance: either the programmer declares them everywhere (C, Fortran), or the compiler must generate generic code that handles any type at run time (slow). Interpretation (CPython) is flexible but executes each operation through generic dispatch. Julia's just-ahead-of-time compilation waits until the concrete argument types are known, then compiles code specialised for exactly those types: the flexibility of a dynamic language with the code quality of static compilation. The price is compilation latency at first call, mitigated by caching (method instances, package images).
:::

**2.** A function calls `eval` to define helper functions on the fly and immediately calls them, and fails with a "method too new to be called from this world context" error. Explain, and give two fixes.

:::answer Answer
Each task runs in a fixed world age: the set of methods that existed when the current top-level call began. Methods added by `eval` during the call belong to a newer world, so ordinary calls from the running function can't see them (this guarantees that compiled code doesn't change meaning mid-execution). Fixes: call the new function through `Base.invokelatest(f, args...)`, which dispatches in the newest world; or restructure so the definitions happen at top level before the calls (for example, generate the code with a macro at definition time, or return to the top level between defining and calling). Usually the best fix is to avoid `eval` and use closures or dispatch instead.
:::

**3.** Specialisation makes code fast but costs compile time. Give two situations where you would deliberately reduce it, and how.

:::answer Answer
(1) Code called with a huge variety of argument types where run time doesn't matter: printing, logging, error reporting, user-interface glue, or a function that just forwards a callback. Use `@nospecialize` on those arguments (or on the whole module with `Base.@nospecializeinfer` / module-level `@nospecialize`), so one generic instance serves all types. (2) Functions taking long tuples or many type parameters where each combination would compile a new instance (e.g. heterogeneous tuples of options): pass them in a container with an abstract or `Any` element type, or a `Dict`, accepting dynamic dispatch, or use a function barrier so that only the performance-critical kernel is specialised.
:::

## Module project: a compilation profiler

**Goal.** Write a small tool that, for a list of functions and argument sets,

1. separates **compile time** from **run time** by timing the first call and the median of several later calls with `@timed`;
2. asks type inference for the **return type** and flags functions whose result is not concrete;
3. counts the **method instances** created per function;
4. prints a report, then fixes the unstable functions and shows the effect on run time.

Use a set of functions with typical problems: a type-unstable accumulator, a function returning different types for different values, a closure capturing a reassigned variable, a function using an untyped global, and their fixed versions.

:::answer Full solution with line-by-line explanation
```julia
using Printf, Statistics

struct Profile
    name::String
    first_ms::Float64
    compile_ms::Float64
    run_ms::Float64
    rettype::Any
    instances::Int
end

const SINK = Ref{Any}(nothing)        # storing results stops the compiler from deleting "unused" calls

function timed_ms(f, args)
    t0 = time_ns()
    r = f(args...)
    t1 = time_ns()
    SINK[] = r
    return (t1 - t0) / 1e6
end

function profile(name, f, args; reps=7)
    s1 = @timed f(args...)
    SINK[] = s1.value
    runs = [timed_ms(f, args) for _ in 1:reps]
    rt = Base.return_types(f, Tuple{map(typeof, args)...})
    ninst = sum(m -> length(collect(Base.specializations(m))), methods(f))
    return Profile(name, 1e3 * s1.time, 1e3 * s1.compile_time, median(runs),
                   length(rt) == 1 ? rt[1] : Union{rt...}, ninst)
end

function show_report(ps)
    @printf("%-22s %10s %10s %10s  %-28s %s\n", "function", "1st call", "compile", "run", "inferred return type", "inst")
    for p in ps
        flag = isconcretetype(p.rettype) ? "" : "  ← not concrete"
        @printf("%-22s %8.2fms %8.2fms %8.3fms  %-28s %d%s\n",
                p.name, p.first_ms, p.compile_ms, p.run_ms, string(p.rettype), p.instances, flag)
    end
end

# ---- functions with typical problems ----
function acc_unstable(v)                 # starts as Int, becomes Float64
    s = 0
    for x in v
        s += x
    end
    return s
end
function acc_stable(v)
    s = zero(eltype(v))
    for x in v
        s += x
    end
    return s
end

scale_unstable(x) = x > 0 ? 2x : 0       # Float64 or Int
scale_stable(x) = x > 0 ? 2x : zero(2x)

function count_closure_boxed(v)
    n = 0
    foreach(x -> (x > 0 && (n += 1)), v)  # n is reassigned inside a closure: boxed
    return n
end
count_closure_fixed(v) = count(>(0), v)

THRESHOLD = 0.5                          # a non-constant global
above_global(v) = count(x -> x > THRESHOLD, v)
const THRESHOLD_C = 0.5
above_const(v) = count(x -> x > THRESHOLD_C, v)

v = randn(200_000)
xs = 1.7
ps = [profile("acc_unstable", acc_unstable, (v,)),
      profile("acc_stable", acc_stable, (v,)),
      profile("scale_unstable", x -> sum(scale_unstable, x), (v,)),
      profile("scale_stable", x -> sum(scale_stable, x), (v,)),
      profile("count_closure_boxed", count_closure_boxed, (v,)),
      profile("count_closure_fixed", count_closure_fixed, (v,)),
      profile("above_global", above_global, (v,)),
      profile("above_const", above_const, (v,))]
show_report(ps)

println()
for (bad, good) in [(1, 2), (3, 4), (5, 6), (7, 8)]
    @printf("%-20s → %-20s run time ×%.1f faster\n", ps[bad].name, ps[good].name, ps[bad].run_ms / ps[good].run_ms)
end

println("\nmethod instances of scale_stable after calls with 3 types:")
scale_stable(1); scale_stable(1.0f0); scale_stable(big(2))
for mi in Base.specializations(only(methods(scale_stable)))
    println("   ", mi.specTypes)
end
```

**Measuring.** `@timed` returns a named tuple with the elapsed `time`, the `compile_time` spent compiling during the call, and the result `value`. The first call includes compilation; the **median** of several later calls is a robust estimate of the steady-state run time (the minimum is also common; the mean is distorted by occasional slow runs). Every result is stored in the global `SINK`: if a pure function's result were never used, the compiler would be entitled to delete the call entirely, and the benchmark would measure nothing (an early version of this profiler reported 0.000 ms for exactly that reason).

**Asking the compiler.** `Base.return_types(f, argtypes)` runs type inference for the given argument types and returns the inferred return types (one per matching method); a non-concrete result means callers can't be fully specialised. `Base.specializations(m)` lists the method instances compiled so far for a method, so the profiler can count how many specialisations each function produced.

**The four problems.**

- `acc_unstable` starts its accumulator as `Int` and adds `Float64`s, so `s` is a `Union{Int, Float64}` inside the loop; inference widens and the loop can't be vectorised. `zero(eltype(v))` fixes it.
- `scale_unstable` returns `2x` (`Float64`) or `0` (`Int`), so its callers see a union; `zero(2x)` makes both branches the same type. (The inferred return type of the anonymous wrapper with `sum` reveals it.)
- `count_closure_boxed` captures `n` and reassigns it inside the closure, so `n` lives in a `Core.Box` with type `Any` and every increment is dynamic. Using `count` (or a `Ref`) removes the box.
- `above_global` reads a **non-constant global**: its type could change at any time, so every comparison is a dynamic dispatch; the inferred return type may still be `Int`, which is why the profiler also measures time. Declaring the global `const` (or passing the threshold as an argument) fixes it.

**Reading the report.** Three of the four fixes make the function tens to a hundred times faster. The accumulator is the exception: its run time doesn't change, because for a small union such as `Union{Int64, Float64}` the compiler applies **union splitting** (it compiles both cases and branches once on the actual type), so a mild instability can be cheap; its result type is still a union, which costs its callers. Note also that the inferred return type alone doesn't reveal every problem (the global and the boxed closure still return a concrete `Int`, yet they are the slowest): instabilities *inside* a function hurt even when its result is stable. Module 15 introduces `@code_warntype`, which shows the type of every variable inside a function, and makes such problems visible directly.
:::
