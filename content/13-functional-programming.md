---
title: Functional Programming and Higher-Order Functions
part: Part II · The Julia Way
focus: ★★ Important
time: 8 h
summary: Functions as first-class values; anonymous functions and closures, and the performance trap of captured variables that are reassigned; map, filter, reduce, foldl, foldr, mapreduce, accumulate, count, any, all and foreach, with init and the role of associativity; composition with ∘ and piping with |> and .|>; partial application with Base.Fix1, Fix2 and >(x)-style predicates; lazy pipelines with Iterators (map, filter, takewhile, dropwhile, flatten, accumulate); functions that return functions (factories, memoisation, iterated application); purity and why it helps parallelism. Project: a composable signal-processing pipeline that cleans a noisy pulse train and measures its frequency.
---

Julia is not a purely functional language, but **functions are values** like any other, and a large part of idiomatic Julia is built from small functions combined by higher-order functions such as `map`, `filter` and `reduce`. Written this way, code says *what* is computed rather than how the loop indices move, and it composes: the same `mapreduce` works on vectors, ranges, generators, GPU arrays and distributed arrays. And because the compiler specialises higher-order functions on the exact function passed in, `map(x -> 2x, v)` is as fast as a hand-written loop.

## 13.1 Functions as values

```julia
square(x) = x^2
f = square                       # the function itself, not a call
g = x -> x^2 + 1                 # an anonymous function
h = function (x, y)              # a multi-line anonymous function
    return hypot(x, y)
end
println(f(3), " ", g(3), " ", h(3, 4))
println(typeof(square), " ", typeof(g) <: Function)
apply_twice(fun, x) = fun(fun(x))
println(apply_twice(square, 3), " ", apply_twice(sqrt, 16.0), " ", apply_twice(uppercase ∘ reverse, "abc"))
ops = Dict("+" => +, "max" => max, "hyp" => hypot)
println([op(3, 4) for op in values(ops)] |> sort)
```

Every function has its own type (`typeof(square)`), which is why passing a function to another function costs nothing: `apply_twice(square, 3)` is compiled specifically for `square` and inlines it.

### Closures and the captured-variable trap

A closure captures variables from its enclosing scope (Module 3). Capturing is free when the captured variable is never reassigned. When it **is** reassigned, either inside the closure or after the closure is created, Julia must store it in a heap-allocated **box** whose contents can change type, and code using it becomes slow:

```julia
function sum_with_closure_slow(v)
    total = 0                         # reassigned below, and captured by the closure
    foreach(x -> (total += x), v)
    return total
end

function sum_with_closure_fast(v)
    total = Ref(0)                    # a typed, mutable container that is never itself reassigned
    foreach(x -> (total[] += x), v)
    return total[]
end

v = rand(1:10, 10^6)
sum_with_closure_slow(v); sum_with_closure_fast(v); sum(v)
println("boxed capture: ", round(@elapsed(sum_with_closure_slow(v)) * 1000; digits=2), " ms")
println("Ref capture:   ", round(@elapsed(sum_with_closure_fast(v)) * 1000; digits=2), " ms")
println("sum:           ", round(@elapsed(sum(v)) * 1000; digits=2), " ms")
println(sum_with_closure_slow(v) == sum_with_closure_fast(v) == sum(v))
```

The fix is either to avoid mutation (use `sum`/`reduce`, which is better style anyway), or to capture a `Ref` (or an array) whose *contents* change while the binding itself stays fixed. `@code_warntype` shows the problem as a `Core.Box` (Module 15). This is the most common hidden performance pitfall with closures, and the reason idiomatic Julia prefers `reduce` to accumulating into a captured variable.

## 13.2 map, filter and reduce

These three functions, and their relatives, replace most explicit loops that transform or summarise collections:

```julia
v = [3, 1, 4, 1, 5, 9, 2, 6]
println(map(x -> x^2, v))                       # transform each element
println(map(+, [1, 2, 3], [10, 20, 30]))        # several collections, element by element
println(filter(isodd, v))                       # keep the elements satisfying a predicate
println(reduce(+, v), " ", reduce(max, v), " ", reduce(*, 1:6))   # combine all elements
println(foldl(-, [10, 3, 2]), " ", foldr(-, [10, 3, 2]))         # (10-3)-2 vs 10-(3-2)
println(mapreduce(x -> x^2, +, v))              # map then reduce, without a temporary array
println(accumulate(+, v))                       # running results: like cumsum
println(accumulate(max, v))                     # running maximum
println(count(>(3), v), " ", any(iszero, v), " ", all(<(10), v))
foreach(x -> print(x, ";"), v[1:3]); println()
println(reduce(+, Int[]; init=0), " ", sum(Float64[]), " ", maximum(abs, [-3, 2]; init=0))
```

- `reduce(op, v)` combines the elements with a binary operator. It requires `op` to be **associative** (`(a op b) op c == a op (b op c)`), because the implementation may group the operations in any order (pairwise for accuracy, in chunks for parallelism). For non-associative operations such as `-` or `/`, use `foldl` (left to right) or `foldr` (right to left), which guarantee the order.
- `mapreduce(f, op, v)` applies `f` and reduces in one pass, allocating nothing; `sum(f, v)`, `prod(f, v)`, `maximum(f, v)`, `count(pred, v)` are specialised forms.
- Reductions over empty collections need to know the identity element: pass `init=…`. (`sum` and `prod` know theirs for numeric element types.)

:::quiz single
Which call is guaranteed to compute `((((1 - 2) - 3) - 4) - 5) = -13` for `v = 1:5`?
- [ ] `reduce(-, v)`
- [x] `foldl(-, v)`
- [ ] `foldr(-, v)`
- [ ] `mapreduce(identity, -, v)`
> Subtraction is not associative, and `reduce` and `mapreduce` don't promise an order of association (in practice they may group pairwise for long inputs). `foldl` always associates from the left. `foldr` computes `1 - (2 - (3 - (4 - 5))) = 3`.
:::

## 13.3 Composition, piping and partial application

`f ∘ g` (typed `\circ<Tab>`) is the function `x -> f(g(x))`. `x |> f` applies `f` to `x`, so a chain of `|>` reads left to right:

```julia
normalize_words = (ws -> join(ws, " ")) ∘ (ws -> sort(ws; by=lowercase)) ∘ split ∘ strip
println(normalize_words("  banana Apple cherry "))
sumsq = sum ∘ (x -> x .^ 2)
println(sumsq([1, 2, 3]), " ", (sqrt ∘ sumsq)([3, 4]))
"  The Quick Brown Fox  " |> strip |> lowercase |> split |> length |> println
[1, 4, 9] .|> sqrt |> println                        # .|> broadcasts the pipe
println(map(string ∘ abs, [-1, 2, -3]))
```

Many functions have a **partially applied** form, which fixes one argument and returns a function of the other: `==(3)` is `x -> x == 3`, `>(0)` is `x -> x > 0`, `in(collection)` is `x -> x in collection`, `startswith("#")`, `isequal(x)`… They are objects of type `Base.Fix2` (the second argument fixed) and avoid creating many little anonymous functions:

```julia
v = [-2, 0, 5, 3, 0, 7]
println(filter(>(0), v), " ", count(==(0), v), " ", findfirst(>=(5), v))
vowels = Set("aeiou")
println(filter(in(vowels), "functional programming"))
lines = ["# comment", "x = 1", "# another", "y = 2"]
println(filter(!startswith("#"), lines))             # ! negates a predicate
add5 = Base.Fix1(+, 5)                               # fix the first argument of any function
halve = Base.Fix2(/, 2)
println(add5(10), " ", halve(10), " ", map(Base.Fix1(*, 3), 1:3))
```

## 13.4 Lazy pipelines

`map` and `filter` build new arrays. When the data are large, infinite, or consumed only once, use the **lazy** versions from `Iterators`, which produce elements on demand, together with generators:

```julia
using Base.Iterators: takewhile, dropwhile, flatten, countfrom, partition

squares = Iterators.map(n -> n^2, countfrom(1))                 # infinite and lazy
println(collect(takewhile(<(100), squares)))
println(sum(Iterators.filter(isodd, Iterators.map(n -> n^3, 1:10))))
println(collect(dropwhile(<(5), [1, 3, 7, 2, 8])))
println(collect(flatten(map(n -> 1:n, 1:4))))
println(collect(Iterators.accumulate(+, 1:6)))                  # a lazy running sum
words = ["a", "bb", "ccc", "dddd", "eeeee"]
println([length(w) for w in words if isodd(length(w))])         # a comprehension with a filter
println(first(Iterators.filter(n -> n % 7 == 0 && n % 11 == 0, countfrom(1000)), 3))
println(map(sum, partition(1:10, 3)))
```

A lazy pipeline does one pass and allocates nothing for intermediate results: `sum(Iterators.filter(isodd, Iterators.map(f, xs)))` computes each `f(x)`, tests it, and adds it, element by element. The price is that lazy iterators can't be indexed or traversed backwards, and their length may be unknown.

## 13.5 Functions that build functions

A **function factory** returns a closure configured with some data. This is how you create families of related functions:

```julia
make_polynomial(cs...) = x -> evalpoly(x, cs)                 # evalpoly uses Horner's rule
p = make_polynomial(1, 0, -1)                                  # 1 - x²
println(p(0.5), " ", map(p, -1:1))

function make_integrator(rule::Symbol, n::Int)
    weights = rule === :trapezoid ? [0.5; ones(n - 1); 0.5] :
              rule === :simpson   ? [1; repeat([4, 2], n ÷ 2 - 1); 4; 1] ./ 3 :
              throw(ArgumentError("unknown rule $rule"))
    return (f, a, b) -> begin
        h = (b - a) / n
        return h * sum(w * f(a + (k - 1) * h) for (k, w) in enumerate(weights))
    end
end
simpson = make_integrator(:simpson, 100)
trapz = make_integrator(:trapezoid, 100)
println(simpson(sin, 0, π), " ", trapz(sin, 0, π))

iterate_n(f, n) = n == 0 ? identity : f ∘ iterate_n(f, n - 1)  # f applied n times
newton_sqrt2 = iterate_n(x -> (x + 2 / x) / 2, 5)
println(newton_sqrt2(1.0), " vs ", sqrt(2))
```

The weights of the integration rule are computed **once**, when the factory runs; the returned closure reuses them for every integral. `iterate_n` builds a composed function recursively: `iterate_n(f, 3)` is `f ∘ f ∘ f ∘ identity`.

### Memoisation

A **memoised** function remembers the results of previous calls. A higher-order function can add memoisation to any function of one argument:

```julia
function memoize(f)
    cache = Dict{Any,Any}()
    return x -> get!(() -> f(x), cache, x)       # compute f(x) only on a cache miss
end

calls = Ref(0)
slow_square = x -> (calls[] += 1; sleep(0.001); x^2)
fast_square = memoize(slow_square)
r = [fast_square(x) for x in [3, 4, 3, 3, 4, 5]]
println(r, " computed ", calls[], " times")

# recursion needs the memoised version to call itself:
const fib_cache = Dict{Int,BigInt}()
fib(n) = n <= 2 ? big(1) : get!(() -> fib(n - 1) + fib(n - 2), fib_cache, n)
println(fib(200))
```

`get!(f, dict, key)` returns the cached value or calls `f()` to compute and store it; the do-function form avoids evaluating `f(x)` when the key is present. For a recursive function, the recursion itself must go through the cache, as `fib` does, turning exponential time into linear time. (The package Memoize.jl provides a `@memoize` macro.)

:::quiz multi
Which statements are true? (Select all that apply.)
- [x] `filter(>(0), v)` is equivalent to `filter(x -> x > 0, v)`
- [x] `(f ∘ g)(x)` calls `g` first, then `f`
- [ ] `Iterators.map(f, v)` computes all `f.(v)` immediately and stores them
- [x] a closure that reassigns a captured local variable forces that variable into a heap-allocated box
- [ ] `reduce(-, v)` always subtracts from left to right
> `>(0)` is a partially applied comparison. Composition applies the right-hand function first. `Iterators.map` is lazy. Reassigned captured variables are boxed (use a `Ref` or avoid the mutation). `reduce` makes no promise about the order of association: use `foldl` when it matters.
:::

## 13.6 Purity and parallelism

A **pure** function's result depends only on its arguments and it has no side effects (no mutation of shared state, no I/O). Pure functions are easy to test, safe to memoise, and safe to run in parallel. Higher-order functions make the parallel structure of a computation explicit: `map` is embarrassingly parallel, and `reduce` with an associative operator can be split into chunks whose partial results are combined:

```julia
function chunked_mapreduce(f, op, xs; nchunks=4)
    chunks = Iterators.partition(xs, cld(length(xs), nchunks))
    partials = map(c -> mapreduce(f, op, c), chunks)        # each chunk could run on its own thread
    return reduce(op, partials)
end
xs = 1:1_000_000
println(chunked_mapreduce(x -> 1 / x^2, +, xs), " ≈ ", mapreduce(x -> 1 / x^2, +, xs))
println(chunked_mapreduce(identity, max, [3, 9, 2, 7, 5, 1, 8]; nchunks=3))
```

Replacing that inner `map` with a threaded version (`Threads.@spawn` per chunk) parallelises the computation without touching the logic, *because* `f` is pure and `op` is associative. Module 18 does exactly that.

## Exercises

:::exercise Composition and memoisation
Write three higher-order functions:

- `compose_all(fs...)` returns the composition of any number of functions, applied **right to left** (`compose_all(f, g, h)(x) == f(g(h(x)))`); with no arguments it returns `identity`;
- `apply_n(f, n)` returns a function that applies `f` exactly `n` times (`n >= 0`);
- `memoize(f)` returns a function `g` of one argument that calls `f` only the first time it sees each argument value, plus a way to inspect the cache: return the tuple `(g, cache)` where `cache` is the `Dict` used.

```julia starter
compose_all(fs...) = identity
apply_n(f, n) = f
memoize(f) = (f, Dict())
```

```julia solution
compose_all(fs...) = foldr(∘, fs; init=identity)

apply_n(f, n) = n == 0 ? identity : x -> foldl((acc, _) -> f(acc), 1:n; init=x)

function memoize(f)
    cache = Dict{Any,Any}()
    g = x -> get!(() -> f(x), cache, x)
    return g, cache
end
```

```julia tests
inc(x) = x + 1
dbl(x) = 2x
@check_eq compose_all(inc, dbl)(5) 11
@check_eq compose_all(dbl, inc)(5) 12
@check_eq compose_all(string, inc, dbl, abs)(-4) "9"
@check_eq compose_all()(42) 42
@check_eq apply_n(dbl, 10)(1) 1024
@check_eq apply_n(inc, 0)(7) 7
@check_close apply_n(x -> (x + 9 / x) / 2, 6)(1.0) 3.0 1e-12
calls = Ref(0)
counted(x) = (calls[] += 1; x^2)
g, cache = memoize(counted)
@check_eq [g(x) for x in (2, 3, 2, 2, 3, 4)] [4, 9, 4, 4, 9, 16]
@check_eq calls[] 3
@check_eq sort(collect(keys(cache))) [2, 3, 4]
check_done()
```

**Line by line.** `foldr(∘, fs; init=identity)` folds the functions from the right: `f ∘ (g ∘ (h ∘ identity))`, which applies `h` first. `init=identity` handles the empty case and is the neutral element of composition. `apply_n` uses `foldl` over `1:n`, ignoring the counter (`_`) and feeding each result into the next call; unlike the recursive `iterate_n` of section 13.5, it builds no chain of composed function objects, so it works for large `n` without deep nesting. `memoize` keeps its cache in a variable captured by the closure and also returns it, so callers (here, the tests) can inspect it; `get!` with a zero-argument function computes `f(x)` only on a miss, which the call counter verifies.
:::

:::exercise Grouping records functionally
Given a vector of named tuples, write two functions without explicit `for` loops (use `map`, `filter`, `reduce`, `mapreduce`, comprehensions, `sort`, `Dict` constructors):

- `average_by(records, key, value)` returns a `Dict` from each distinct `key(r)` to the mean of `value(r)` over the records with that key. `key` and `value` are functions (e.g. `r -> r.dept`).
- `top_by(records, score, n)` returns the `n` records with the highest `score(r)`, highest first, ties broken by keeping the original order.

```julia starter
average_by(records, key, value) = Dict()
top_by(records, score, n) = records[1:n]
```

```julia solution
function average_by(records, key, value)
    keys_ = unique(map(key, records))
    return Dict(k => (vals = [value(r) for r in records if key(r) == k]; sum(vals) / length(vals))
                for k in keys_)
end

top_by(records, score, n) = first(sort(records; by=score, rev=true), n)
```

```julia tests
staff = [(name="Ada", dept="theory", salary=7200, papers=12),
         (name="Bo", dept="lab", salary=5100, papers=3),
         (name="Cy", dept="theory", salary=6800, papers=7),
         (name="Di", dept="lab", salary=5900, papers=9),
         (name="Ed", dept="admin", salary=4000, papers=0)]
avg = average_by(staff, r -> r.dept, r -> r.salary)
@check_eq avg Dict("theory" => 7000.0, "lab" => 5500.0, "admin" => 4000.0)
@check_close average_by(staff, r -> r.salary > 5000, r -> r.papers)[true] 7.75
@check_eq [r.name for r in top_by(staff, r -> r.papers, 2)] ["Ada", "Di"]
@check_eq [r.name for r in top_by(staff, r -> r.dept == "lab", 5)] ["Bo", "Di", "Ada", "Cy", "Ed"]
@check_eq length(top_by(staff, r -> r.salary, 10)) 5
check_done()
```

**Line by line.** `unique(map(key, records))` lists the distinct keys in order of first appearance. The `Dict` is built from a generator of `k => mean` pairs; inside, a parenthesised block `(vals = …; sum(vals) / length(vals))` computes the selected values once and returns their mean. Keys can be anything returned by `key`, including `Bool`s (second test). For `top_by`, `sort` with `by=score, rev=true` orders by decreasing score; Julia's default sort for arbitrary objects is a **stable** algorithm, so records with equal scores keep their original order, which the `dept == "lab"` test relies on. `first(v, n)` returns at most `n` elements, so asking for more than exist is safe. The grouping is O(k·n) for k groups, fine for small data; for large data, one pass accumulating into a dictionary of sums and counts is O(n).
:::

## Challenge questions

**1.** Why is `map(f, v)` with an anonymous function as fast as a hand-written loop in Julia, while in Python `map` with a lambda is slower than a list comprehension?

:::answer Answer
Every Julia function, including each anonymous function, has its own type, so `map` is compiled separately for each function passed to it, with the call to `f` inlined into the loop: the result is the same machine code as a manual loop. In CPython, `map` calls the lambda through the generic function-call protocol for every element (creating frames, boxing arguments), and a comprehension avoids part of that overhead by running in the interpreter's bytecode loop directly; neither is compiled to machine code.
:::

**2.** `reduce(+, v)` on a `Vector{Float64}` can give a slightly different result from a left-to-right loop. Why, and which is more accurate?

:::answer Answer
`reduce` (and `sum`) on arrays uses **pairwise summation**: split the array in halves recursively and add the partial sums, with SIMD inside small blocks. Floating-point addition is not associative, so a different grouping gives a different rounding. Pairwise summation has a worst-case error growing like O(log n)·ε instead of O(n)·ε for the naive left-to-right loop, so it is usually *more* accurate, and faster. If you need a specific order (for reproducibility against another code), use `foldl`.
:::

**3.** When would you prefer an explicit `for` loop to `map`/`filter`/`reduce`?

:::answer Answer
When the computation has several outputs or complex state (updating several accumulators, early exits with `break`, conditions that depend on previous iterations), when it must work in place on preallocated arrays with careful control of memory, or when the functional version would need awkward tricks (such as boxed captured variables) that obscure the logic. Loops are fast in Julia, so the choice is about clarity: use higher-order functions when the operation is naturally "transform each", "keep some" or "combine all", and loops otherwise.
:::

## Module project: a composable signal-processing pipeline

**Goal.** A detector records a noisy train of pulses. Build a processing pipeline from small, reusable **stages**, each a function from a signal (a vector) to a signal, created by **factories** and combined with **composition**:

1. `lowpass(α)`: exponential smoothing yₖ = α xₖ + (1 − α) yₖ₋₁, implemented with `accumulate`;
2. `remove_baseline(w)`: subtract a running median computed over a window of `w` samples;
3. `threshold(level)`: map to `true`/`false`;
4. `debounce(k)`: ignore state changes that last fewer than `k` samples;
5. `rising_edges`: the indices where the signal turns on.

Compose them with `∘` into a detector, apply it to a synthetic signal (a 7 Hz pulse train with drift and noise), and estimate the pulse frequency from the edges. Then show that stages can be swapped by building a second pipeline without the low-pass filter.

:::answer Full solution with line-by-line explanation
```julia
using Random, Statistics

# ---- stage factories: each returns a function Vector -> Vector ----
lowpass(α) = x -> accumulate((y, xk) -> α * xk + (1 - α) * y, x; init=first(x))

function remove_baseline(w)
    return x -> begin
        n = length(x)
        [x[k] - median(@view x[max(1, k - w):min(n, k + w)]) for k in 1:n]
    end
end

threshold(level) = x -> x .> level

function debounce(k)
    return s -> begin
        out = copy(s)
        state = s[1]
        run = 0
        for i in eachindex(s)
            if s[i] != state
                run += 1
                if run >= k                       # the change has lasted k samples: accept it
                    state = s[i]
                    out[i-k+1:i] .= state
                    run = 0
                end
            else
                run = 0
            end
            out[i] = state
        end
        out
    end
end

rising_edges(s) = [i for i in 2:length(s) if s[i] && !s[i-1]]

# ---- a synthetic measurement ----
rng = MersenneTwister(2024)
fs = 1000.0                                          # samples per second
t = (0:2999) ./ fs                                   # 3 seconds
f_true = 7.0
pulses = @. 1.0 * (mod(t * f_true, 1) < 0.3)         # 30 % duty cycle
drift = @. 0.8 * sin(2π * 0.2 * t) + 0.5t            # slow baseline wander
signal = pulses .+ drift .+ 0.35 .* randn(rng, length(t))

# ---- pipelines built by composition (applied right to left) ----
detector = rising_edges ∘ debounce(15) ∘ threshold(0.5) ∘ remove_baseline(150) ∘ lowpass(0.1)
no_filter = rising_edges ∘ debounce(15) ∘ threshold(0.5) ∘ remove_baseline(150)
raw_edges = rising_edges ∘ threshold(0.5)            # the naive approach

function report(name, edges)
    if length(edges) < 2
        println(rpad(name, 22), length(edges), " edges")
        return
    end
    periods = diff(edges) ./ fs
    f_est = 1 / median(periods)
    println(rpad(name, 22), lpad(length(edges), 4), " edges   estimated frequency ",
            round(f_est; digits=3), " Hz   period spread ", round(1000 * std(periods); digits=1), " ms")
end

println("true frequency: $f_true Hz, expected about $(round(Int, 3f_true)) pulses in 3 s")
report("raw threshold", raw_edges(signal))
report("without low-pass", no_filter(signal))
report("full pipeline", detector(signal))

# the stages are ordinary functions: inspect intermediate results
cleaned = (remove_baseline(150) ∘ lowpass(0.1))(signal)
println("cleaned signal: mean ", round(mean(cleaned); digits=3), ", range ", round.(extrema(cleaned); digits=2))
stages = [lowpass(0.1), remove_baseline(150), threshold(0.5), debounce(15)]
s = signal
for (name, st) in zip(["lowpass", "baseline", "threshold", "debounce"], stages)
    global s = st(s)
    println("after ", rpad(name, 10), typeof(s), ", ", length(s), " samples")
end
println(rising_edges(s) == detector(signal))
```

**Stages as values.** Each factory captures its parameters (`α`, `w`, `level`, `k`) in a closure and returns a function of the signal only, so every stage has the same shape, `Vector → Vector`, and stages can be stored in vectors, passed around and composed. None of them modifies its input, so each stage can be tested in isolation and reused in other pipelines.

**The algorithms.** `lowpass` is a first-order IIR filter written as an `accumulate`: the running state `y` is the accumulator, which is exactly what `accumulate` provides. `remove_baseline` subtracts a running **median**, which follows slow drift but ignores the pulses themselves (a running mean would be pulled up by them). `debounce` is the one stage with inherently sequential state (the current state and how long a change has lasted), so it is written as a loop inside the closure: functional style at the pipeline level does not forbid loops inside a stage. `rising_edges` is a comprehension with a filter.

**Composition.** `rising_edges ∘ debounce(15) ∘ threshold(0.5) ∘ remove_baseline(150) ∘ lowpass(0.1)` reads right to left, in the order the stages run. Swapping, adding or removing a stage is a one-word change, which the three pipelines demonstrate: thresholding the raw signal produces over a hundred spurious edges because noise crosses the threshold repeatedly; without the low-pass stage, the noisy flickering defeats the debouncer and most pulses are lost; the full pipeline finds 20 rising edges in 3 seconds (the first pulse starts at t = 0, so it has no rising edge) and estimates the frequency within a fraction of a percent of 7 Hz, using the median period, which is robust against an occasional missed or extra edge.

**Inspection.** Because stages are just functions, intermediate signals can be computed by composing a prefix of the pipeline, or by applying the stages one by one from a vector, which ends with the same edges as the composed detector.
:::
