---
title: Metaprogramming
part: Part III · Performance
focus: ★★ Important
time: 9 h
summary: Code as data: symbols, expressions (Expr), quoting with :( ) and quote, interpolation with $, QuoteNode, Meta.parse, dump and eval; building and transforming expression trees recursively; macros, @macroexpand, hygiene, esc and gensym; common macro patterns (timing, logging, assertions, code generation at definition time) and string macros; generating many methods with @eval loops; generated functions (@generated) for type-driven code generation such as loop unrolling; when metaprogramming is the wrong tool. Project: an @einsum macro that turns Einstein-summation notation into efficient nested loops.
---

Julia programs can manipulate Julia programs. Code is represented by ordinary data structures (symbols and expression trees) that you can build, inspect and transform, and **macros** are functions that run at parse time and return new code. This is how `@time`, `@show`, `@test`, `@printf`, `@views`, `@.` and `@kwdef` are implemented, and it lets libraries offer domain-specific notations (JuMP's optimisation models, ModelingToolkit's equations, Turing's probabilistic programs) that compile down to fast specialised code. It is also the most powerful tool in this course to use sparingly.

## 17.1 Code as data

```julia
s = :x                            # a Symbol: a name
println(typeof(s), " ", s)
ex = :(a + 2b)                    # a quoted expression: not evaluated
println(typeof(ex), " ", ex, " head=", ex.head, " args=", ex.args)
println(ex.args[3].head, " ", ex.args[3].args)        # the sub-expression 2b is itself a call
a, b = 1, 10
println(eval(ex))                 # evaluate it (in the global scope of the current module)
ex2 = Meta.parse("sin(x)^2 + cos(x)^2")
println(ex2.args[1], " | ", ex2.args[2])
```

An `Expr` has a `head` (what kind of expression: `:call`, `:ref`, `:(=)`, `:block`, `:if`, `:for`, …) and `args` (the parts, which are symbols, literals or further `Expr`s). `a + 2b` is the call `+(a, *(2, b))`, so its head is `:call` and its args are `[:+, :a, :(2b)]`. Multi-line code is quoted with `quote … end`:

```julia
blk = quote
    y = x^2
    y + 1
end
println(blk.head, " with ", length(filter(e -> !(e isa LineNumberNode), blk.args)), " expressions")
println(Base.remove_linenums!(blk))
```

### Interpolation

`$` inside a quote inserts a *value* into the expression being built, just as in strings:

```julia
n = 3
ex = :(x^$n + $(n + 1))          # n's value is spliced in
println(ex)
args = [:a, :b, :c]
println(:(f($(args...))))         # splat a list of expressions
println(:(g($(QuoteNode(:sym)))))  # insert a symbol as a literal, not a variable reference
terms = [:(x^$k / $(factorial(k))) for k in 0:4]
taylor_exp = Expr(:call, :+, terms...)       # build an expression programmatically
println(taylor_exp)
x = 0.5
println(eval(taylor_exp), " vs ", exp(0.5))
```

`Expr(:call, :+, terms...)` builds the same object that the parser would produce for `x^0/1 + x^1/1 + …`. Building expressions programmatically like this, rather than by gluing strings together and parsing them, is the robust way to generate code.

:::quiz single
What is `:(f(x) + 1).args`?
- [ ] `[:f, :x, 1]`
- [x] `[:+, :(f(x)), 1]`
- [ ] `[:(f(x)), :+, 1]`
- [ ] `["f(x)", "+", "1"]`
> The expression is a call to `+` with two arguments, so its head is `:call` and its args are the function name first, then the arguments: `:+`, the sub-expression `:(f(x))` (itself a `:call` with args `[:f, :x]`), and the literal `1`.
:::

## 17.2 Transforming expression trees

Since expressions are trees, the natural way to transform them is recursion: transform the arguments, then rebuild the node. Here is a function that rewrites every `x^2` into `x*x`, and another that collects all symbols used:

```julia
square_to_mul(ex) = ex                                       # leaves: symbols, numbers
function square_to_mul(ex::Expr)
    args = map(square_to_mul, ex.args)                       # transform children first
    if ex.head === :call && args[1] === :^ && args[3] == 2
        return :($(args[2]) * $(args[2]))
    end
    return Expr(ex.head, args...)
end

symbols_in(ex::Symbol) = Set([ex])
symbols_in(ex::Expr) = ex.head === :call ? union(Set{Symbol}(), map(symbols_in, ex.args[2:end])...) :
                                          union(Set{Symbol}(), map(symbols_in, ex.args)...)
symbols_in(ex) = Set{Symbol}()

e = :(a^2 + (b + c)^2 - sqrt(d^3))
println(square_to_mul(e))
println(sort(collect(symbols_in(e))))
```

Dispatch makes these walks short: one method for `Expr`, one for everything else. (The package MacroTools.jl provides `postwalk`, `prewalk` and pattern matching with `@capture`, which make larger transformations easier.)

## 17.3 Macros

A **macro** receives the *expressions* of its arguments (unevaluated) and returns a new expression, which replaces the macro call before the code is compiled:

```julia
macro twice(ex)
    return quote
        $(esc(ex))
        $(esc(ex))
    end
end
@twice println("hello")

macro show_value(ex)
    label = string(ex)                                   # the source text, captured at parse time
    return :(println($label, " = ", repr($(esc(ex)))))
end
v = [1, 2, 3]
@show_value sum(v) / length(v)
@show_value v .^ 2
println(@macroexpand @show_value sum(v))
```

- A macro runs **once, when the code is parsed**, not each time the code runs. Its argument `ex` is the expression `sum(v) / length(v)`, and it can inspect it (here, turn it into the label string) before generating code.
- `@macroexpand` shows the code a macro produces: the essential debugging tool for macros.
- `esc(ex)` marks user code so that its names refer to the caller's variables (see hygiene below).

### Hygiene

Variables that a macro *introduces* must not clash with the caller's variables. Julia's macros are **hygienic** by default: every symbol in the returned expression that isn't escaped is renamed to a fresh, unique name (it is "gensym'd"). User expressions passed in must therefore be wrapped in `esc` so that they keep referring to the caller's names:

```julia
macro time_it(ex)
    quote
        t0 = time_ns()                       # t0 and val are renamed by hygiene: no clash
        val = $(esc(ex))
        println("elapsed: ", round((time_ns() - t0) / 1e6; digits=3), " ms")
        val
    end
end
t0 = "the caller's t0"                       # not affected by the macro's own t0
r = @time_it sum(sqrt, 1:10^6)
println(r, "  ", t0)
println(@macroexpand @time_it sum(sqrt, 1:10))
```

The expansion shows the macro's variables renamed to things like `var"#1#t0"`, while `sum(sqrt, 1:10)` is left alone because it was escaped. Forgetting `esc` is the classic macro bug: the user's variables would be renamed too, and the generated code would refer to non-existent (or wrong) globals.

:::quiz multi
Which statements about macros are true? (Select all that apply.)
- [x] a macro receives its arguments as unevaluated expressions
- [ ] a macro runs every time the line containing it executes
- [x] `@macroexpand` shows the code a macro generates
- [x] variables created inside a macro's returned code are renamed unless escaped
- [ ] `esc` makes the macro run at run time instead of parse time
> Macros transform code once, at parse (expansion) time, and the result is compiled like ordinary code. Hygiene renames the macro's own variables; `esc` exempts the user's expressions from renaming so they refer to the caller's variables. It has nothing to do with when the macro runs.
:::

### Some useful macro patterns

```julia
# 1. a macro that inspects its argument to produce better messages
macro check(ex)
    msg = "check failed: " * string(ex)
    return :($(esc(ex)) ? nothing : throw(ErrorException($msg)))
end
x = 5
@check x > 3
try
    @check x > 10
catch e
    println(e.msg)
end

# 2. a string macro: r"…", b"…", raw"…" are macros named @r_str, @b_str, …
macro u_str(s)                     # u"3.5 km" → value in metres, converted when the code is PARSED
    num, unit = split(s)
    factor = Dict("m" => 1.0, "km" => 1e3, "cm" => 1e-2, "mm" => 1e-3, "au" => 1.495978707e11)[unit]
    return parse(Float64, num) * factor
end
println(u"3.5 km" + u"20 cm", " m;  Earth–Sun distance ", u"1 au", " m")

# 3. generating code at definition time: a function per unit
for (name, factor) in ((:km, 1e3), (:cm, 1e-2), (:mm, 1e-3))
    @eval $(Symbol("to_", name))(x_m) = x_m / $factor
end
println(to_km(4200.0), " ", to_cm(0.5), " ", to_mm(0.001))
```

The string macro `u"3.5 km"` does its parsing and unit lookup **when the program is parsed**: at run time the expression is just the constant `3500.0`. The `for … @eval` loop generates three function definitions from one template; Base uses this pattern to define hundreds of similar methods (one per operator, one per numeric type).

## 17.4 Generated functions

A **generated function** (`@generated`) is a function whose *body* is generated from the **types** of its arguments, once per method instance. Inside it, the argument names refer to their types, and it returns an expression that becomes the method body. This allows code that depends on type information, such as the length of a tuple, to be unrolled completely:

```julia
@generated function unrolled_sum(t::NTuple{N,T}) where {N,T}
    ex = :(zero(T))
    for i in 1:N
        ex = :($ex + t[$i])                  # builds t[1] + t[2] + … + t[N]
    end
    return ex
end
println(unrolled_sum((1, 2, 3, 4)), " ", unrolled_sum((1.5, 2.5)))

@generated function dot_unrolled(a::NTuple{N}, b::NTuple{N}) where {N}
    terms = [:(a[$i] * b[$i]) for i in 1:N]
    return Expr(:call, :+, terms...)
end
println(dot_unrolled((1, 2, 3), (4, 5, 6)))
using InteractiveUtils
display(@code_typed dot_unrolled((1.0, 2.0, 3.0), (4.0, 5.0, 6.0)))
```

The typed code shows three multiplications and two additions with no loop and no indexing overhead. Generated functions are powerful but come with rules (the generator must be pure and must not depend on mutable global state, and it can only see types, not values), and the compiler often unrolls small loops over tuples by itself. StaticArrays.jl uses them to produce fully unrolled code for small fixed-size matrices. Reach for them last.

## 17.5 When not to use metaprogramming

Metaprogramming is the most powerful tool in Julia and also the easiest to misuse:

- **Don't use `eval` to create variables or call code at run time** (for example, `eval(Symbol("x", i))` to emulate numbered variables): use arrays or dictionaries. `eval` works in global scope, is slow, and runs into world-age problems (Module 14).
- **Prefer functions to macros.** A macro is justified only when you need the *unevaluated* code (to capture its text, change its evaluation, or transform its syntax) or need to generate code at definition time. If a function can do it, write a function: it composes, can be passed around, and is easier to debug.
- **Prefer dispatch and multiple methods to generating code.** `@eval` loops are fine for repetitive definitions, but often a single generic method does the same job.
- **Keep macros small:** let the macro do the syntax transformation and call ordinary functions for the actual work.

## Exercises

:::exercise Two small macros
Write two macros:

- `@swap!(a, b)` exchanges the values of two variables in the caller's scope: after `x = 1; y = 2; @swap!(x, y)`, `x == 2` and `y == 1`. It must work for any variable names, including names the macro might use internally (such as `tmp`).
- `@unless(cond, body)` runs `body` only if `cond` is false, and returns `body`'s value (or `nothing`).

```julia starter
macro swap!(a, b)
    return :(tmp = $a; $a = $b; $b = tmp)
end
macro unless(cond, body)
    return :($cond && $body)
end
```

```julia solution
macro swap!(a, b)
    return quote
        tmp = $(esc(a))
        $(esc(a)) = $(esc(b))
        $(esc(b)) = tmp
        nothing
    end
end

macro unless(cond, body)
    return :($(esc(cond)) ? nothing : $(esc(body)))
end
```

```julia tests
function swap_test()
    x, y = 1, 2
    @swap!(x, y)
    tmp, other = "a", "b"
    @swap!(tmp, other)
    return (x, y, tmp, other)
end
@check_eq swap_test() (2, 1, "b", "a")
function unless_test(n)
    out = String[]
    @unless(n > 3, push!(out, "small"))
    r = @unless(iseven(n), n^2)
    return out, r
end
@check_eq unless_test(2) (["small"], nothing)
@check_eq unless_test(5) (String[], 25)
@check occursin("esc", string(@macroexpand @swap!(p, q))) == false
check_done()
```

**Line by line.** In `@swap!`, the temporary `tmp` is *not* escaped, so hygiene renames it to a unique gensym; the user's variables (`a` and `b`, escaped) keep their own names. That is why swapping two variables literally called `tmp` and `other` works: the macro's `tmp` and the user's `tmp` are different variables. The starter forgot `esc` entirely, so the assignments went to renamed variables and nothing was swapped in the caller. `@unless` expands to a ternary expression; `cond ? nothing : body` returns `nothing` when the condition holds and `body`'s value otherwise (the starter's `&&` had the logic reversed and returned `false`). The macros are tested inside functions, as most macro uses are, so the variables are local variables of those functions. The last test confirms that `@macroexpand` output contains no literal `esc` calls: `esc` is consumed during expansion.
:::

:::exercise Expression utilities
Write two functions that work on expression trees:

- `count_calls(ex, f::Symbol)` returns how many times `ex` contains a call to the function `f` (at any depth). For example `count_calls(:(sin(x) + sin(sin(y))), :sin) == 3`.
- `substitute(ex, s::Symbol, value)` returns a copy of `ex` in which every occurrence of the symbol `s` is replaced by `value` (which may be a number or an expression), except in the function position of calls (so substituting `:f` in `:(f(f))` gives `:(f(value))`).

```julia starter
count_calls(ex, f) = 0
substitute(ex, s, value) = ex
```

```julia solution
count_calls(ex, f::Symbol) = 0
function count_calls(ex::Expr, f::Symbol)
    here = (ex.head === :call && ex.args[1] === f) ? 1 : 0
    return here + sum(a -> count_calls(a, f), ex.args; init=0)
end

substitute(ex, s::Symbol, value) = ex
substitute(ex::Symbol, s::Symbol, value) = ex === s ? value : ex
function substitute(ex::Expr, s::Symbol, value)
    if ex.head === :call
        return Expr(:call, ex.args[1], (substitute(a, s, value) for a in ex.args[2:end])...)
    end
    return Expr(ex.head, (substitute(a, s, value) for a in ex.args)...)
end
```

```julia tests
@check_eq count_calls(:(sin(x) + sin(sin(y))), :sin) 3
@check_eq count_calls(:(sin(x) + sin(sin(y))), :+) 1
@check_eq count_calls(:(a * b), :sin) 0
@check_eq count_calls(:x, :x) 0
@check_eq substitute(:(x^2 + y), :x, 3) :(3^2 + y)
@check_eq substitute(:(f(f)), :f, :g) :(f(g))
@check_eq substitute(:(sin(x) * x), :x, :(a + b)) :(sin(a + b) * (a + b))
ex = :(x^2 + 2x + 1)
@check_eq eval(substitute(ex, :x, 4)) 25
@check ex == :(x^2 + 2x + 1)
check_done()
```

**Line by line.** Both functions use dispatch to separate leaves from nodes: anything that isn't an `Expr` (or, for `substitute`, a `Symbol`) is returned or counted as is. `count_calls` counts the current node if it is a call whose first argument is `f`, plus the counts of all its children; `init=0` makes the sum of an empty list work. `substitute` rebuilds each node from substituted children, leaving the function name of a call untouched. Expressions are compared structurally with `==`, so `:(3^2 + y)` built by hand equals the substituted result. Because every node is rebuilt, the original expression is never modified, which the last test checks; substituting a value and `eval`-ing turns the expression into a number.
:::

## Challenge questions

**1.** Why does `@time` need to be a macro? Could it be a function `time(f)`?

:::answer Answer
A function receives *values*: by the time `time_function(expensive())` runs, `expensive()` has already been evaluated, so there is nothing left to time. The macro receives the unevaluated expression and wraps it in code that records the clock before and after evaluating it, and it can also capture compilation and allocation statistics around exactly that code. A higher-order function taking a closure, `time_function(() -> expensive())`, would also work (that is what `@elapsed` effectively builds), but the macro gives the natural syntax.
:::

**2.** What goes wrong in a macro that returns `:(result = $ex * 2)` without `esc`, and how should it be written?

:::answer Answer
Hygiene renames every unescaped symbol introduced by the macro: `result` becomes a gensym, so the caller's variable `result` is never assigned, and the symbols inside `ex` (the user's variables) are also resolved in the macro's defining module rather than the caller's scope, so they may refer to the wrong globals or be undefined. If the intent is to assign the caller's `result`, write `:( $(esc(:result)) = $(esc(ex)) * 2 )`. Usually better: return a value and let the caller assign it, `:( $(esc(ex)) * 2 )`, since a macro that silently creates variables in the caller's scope is surprising.
:::

**3.** A colleague uses `@generated` to compute `sum(abs2, v)` for any vector. Why is this a bad use of generated functions?

:::answer Answer
A generated function's body depends only on the argument *types*; for a `Vector{Float64}` the length is a run-time value, not part of the type, so there is nothing to unroll: the generated body would just be the ordinary loop, with the extra complexity and compile-time cost of generated functions. Generated functions are for code that genuinely depends on type-level information (tuple lengths, `NTuple{N}`, dimensions in a type parameter, field lists of a struct). For a `Vector`, an ordinary function (or `sum(abs2, v)` itself) is the right tool.
:::

## Module project: an Einstein-summation macro

**Goal.** Physicists write tensor contractions in **Einstein notation**: in Cᵢⱼ = Aᵢₖ Bₖⱼ the repeated index k is summed over. Write a macro `@einsum` that turns such an expression into nested loops:

1. `@einsum C[i, j] := A[i, k] * B[k, j]` **creates** `C` (with the right size and element type) and fills it;
2. `@einsum C[i, j] = …` **overwrites** an existing `C` in place;
3. indices that appear on the right but not on the left are **summed**; each index's range is taken from the size of the first array it indexes;
4. the right-hand side may be any expression of indexed arrays and scalars (`2 * A[i, k] * B[k, j] + D[i, j]` is fine as long as summed indices make sense).

Test it on matrix multiplication, an outer product, a matrix–vector product, a batched contraction of a 3-index tensor, and compare with Base results; show the generated code.

:::answer Full solution with line-by-line explanation
```julia
"Collect (array, dimension, index) for every indexed array reference in an expression."
function index_uses!(uses, ex)
    if ex isa Expr
        if ex.head === :ref
            arr = ex.args[1]
            for (d, idx) in enumerate(ex.args[2:end])
                idx isa Symbol && push!(uses, (arr, d, idx))
            end
        end
        foreach(a -> index_uses!(uses, a), ex.args)
    end
    return uses
end

macro einsum(ex)
    ex.head in (:(:=), :(=)) || error("@einsum expects `C[i, …] := rhs` or `C[i, …] = rhs`")
    create = ex.head === :(:=)
    lhs, rhs = ex.args
    lhs isa Expr && lhs.head === :ref || error("the left-hand side must be an indexed array")
    out = lhs.args[1]
    out_idx = Symbol[lhs.args[2:end]...]

    uses = index_uses!(Tuple{Any,Int,Symbol}[], rhs)
    all_idx = unique([u[3] for u in uses])
    sum_idx = setdiff(all_idx, out_idx)
    issubset(out_idx, all_idx) || error("every output index must appear on the right-hand side")

    # one size expression per index: the first array that uses it
    range_of = Dict{Symbol,Any}()
    for (arr, d, idx) in uses
        haskey(range_of, idx) || (range_of[idx] = :(axes($arr, $d)))
    end
    arrays = unique([u[1] for u in uses])

    acc = gensym(:acc)
    inner = :($acc += $rhs)
    for idx in reverse(sum_idx)                 # summation loops (innermost)
        inner = :(for $idx in $(range_of[idx]); $inner; end)
    end
    body = quote
        $acc = zero(eltype($out))
        $inner
        $out[$(out_idx...)] = $acc
    end
    for idx in out_idx                          # output loops: first index innermost (column-major)
        body = :(for $idx in $(range_of[idx]); $body; end)
    end

    alloc = create ?
        :($out = zeros(promote_type($([:(eltype($a)) for a in arrays]...)),
                        $([:(length($(range_of[i]))) for i in out_idx]...))) :
        :(nothing)
    return esc(quote
        $alloc
        @inbounds $body
        $out
    end)
end

# ---------------- tests ----------------
A = rand(3, 4); B = rand(4, 5); x = rand(4); y = rand(3)
@einsum C[i, j] := A[i, k] * B[k, j]
println("matrix product:        ", C ≈ A * B, "  ", size(C))
@einsum v[i] := A[i, k] * x[k]
println("matrix-vector:         ", v ≈ A * x)
@einsum O[i, k] := y[i] * x[k]
println("outer product:         ", O ≈ y * x')
T = rand(3, 4, 2)                                # a batch of two 3×4 matrices
@einsum S[i, j, b] := T[i, k, b] * B[k, j]
println("batched contraction:   ", S[:, :, 2] ≈ T[:, :, 2] * B)
D = zeros(3, 5)
@einsum D[i, j] = 2 * A[i, k] * B[k, j]          # in place, existing D
println("in place, scaled:      ", D ≈ 2A * B)
M = rand(1:9, 3, 3)
@einsum tr_check[i] := M[i, i]                    # a repeated index on one array: the diagonal
println("diagonal:              ", tr_check == [M[i, i] for i in 1:3], " (integer arrays keep Int: ", eltype(tr_check), ")")


Abig, Bbig = rand(200, 200), rand(200, 200)
mul_einsum(A, B) = (@einsum C[i, j] := A[i, k] * B[k, j]; C)
mul_einsum(A, B)
println("\n200×200: @einsum ", round(@elapsed(mul_einsum(Abig, Bbig)) * 1e3; digits=1),
        " ms, BLAS ", round(@elapsed(Abig * Bbig) * 1e3; digits=2), " ms")
```

**Parsing the notation.** The macro receives `C[i, j] := A[i, k] * B[k, j]` as an expression with head `:(:=)`. `index_uses!` walks the right-hand side and records every `(array, dimension, index)` triple from `:ref` nodes. Indices on the right but not on the left (`setdiff`) are the summed ones; each index gets its range from the first array that uses it, as `axes(A, 2)` and so on, so the generated loops work for any array sizes, and dimension mismatches surface as bounds errors (which `@inbounds` would hide; production code would check sizes first).

**Generating loops.** The code is built from the inside out: the accumulation `acc += rhs` is wrapped in one `for` per summed index, then the output assignment, then one `for` per output index. Wrapping the output loops in the order of `out_idx` puts the *first* index innermost, matching column-major storage. The accumulator name comes from `gensym`, so it can't clash with user variables.

**Creating or overwriting.** For `:=`, the macro emits an allocation with `zeros` of the promoted element type of all arrays involved and the lengths of the output ranges; for `=`, it writes into the existing array. The whole result is wrapped in `esc`, because all the names in it (`A`, `B`, `C`, `i`, `j`, `k`) are the user's: the loop variables become locals of the user's scope, and `C` is assigned there.

**Results.** All contractions match Base. In the REPL, `@macroexpand @einsum C[i, j] := A[i, k] * B[k, j]` shows the generated code (printing large expressions is slow to compile, so it is left out of the online version). Without line-number nodes it reads:

```text
C = zeros(promote_type(eltype(A), eltype(B)), length(axes(A, 1)), length(axes(B, 2)))
@inbounds for j = axes(B, 2)
    for i = axes(A, 1)
        var"##acc#257" = zero(eltype(C))
        for k = axes(A, 2)
            var"##acc#257" += A[i, k] * B[k, j]
        end
        C[i, j] = var"##acc#257"
    end
end
C
```

These are ordinary nested loops: there is no interpretation at run time, which is why macros give notation without overhead. Against optimised BLAS, the naive triple loop is slower for large matrices (BLAS uses blocking, SIMD and multiple threads; Module 19), which is why real Einstein-summation packages (Tullio.jl, TensorOperations.jl) generate tiled, vectorised and threaded loops, or call BLAS when the contraction is a matrix product.
:::
