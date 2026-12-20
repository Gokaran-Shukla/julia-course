---
title: Control Flow and Functions
part: Part I · Foundations
focus: ★★★ Core
time: 9 h
summary: Conditionals as expressions (if, ternary, short-circuit && and ||), and why conditions must be Bool; loops over ranges, collections, enumerate and zip, with break and continue; functions in all their forms (long and short definitions, implicit return, multiple return values, optional, keyword and variable arguments, splatting, anonymous functions and do-blocks); functions as values; how arguments are passed (pass by sharing) and the ! convention; scope rules, global and local variables, closures and let; recursion and the call stack. Project: a number-theory toolkit with a sieve, factorisation, twin primes and Goldbach's conjecture.
---

This module covers the statements that make programs do different things for different data (conditionals), do things repeatedly (loops), and break problems into named, reusable pieces (functions). Most of it will look familiar if you know another language; the Julia-specific parts are that **almost everything is an expression with a value**, that conditions must be genuine `Bool`s, that functions have rich argument lists (keywords, defaults, varargs), and that **functions are values** you can pass around, which is the foundation of the rest of the course.

## 3.1 Conditionals

```julia
temperature = 23.5
if temperature < 0
    println("freezing")
elseif temperature < 20
    println("cool")
else
    println("warm")
end

# if is an expression: its value is the value of the branch that ran
label = if temperature > 30 "hot" else "not hot" end
println(label)

# the ternary operator: cond ? a : b
n = 7
println(n, " is ", iseven(n) ? "even" : "odd")
```

Blocks end with `end`; indentation is for the reader, not the compiler (four spaces is the convention). Because `if` produces a value, you can assign its result directly; for short choices the **ternary operator** `cond ? a : b` is more compact. The spaces around `?` and `:` are required.

### Conditions must be Bool

Unlike C, Python and JavaScript, Julia has no "truthiness": `0`, `""`, empty arrays and `nothing` are not false. A condition that is not a `Bool` is an error:

```julia error
items = []
if length(items)          # in Python this would mean "if not empty"
    println("have items")
end
```

Say what you mean instead: `if !isempty(items)`, `if length(items) > 0`, `if x !== nothing`. This catches a whole class of bugs at the point where they happen.

### Short-circuit evaluation

`a && b` evaluates `b` only if `a` is true; `a || b` evaluates `b` only if `a` is false. Besides combining conditions, this gives Julia's idiomatic one-line guards:

```julia
function check_positive(x)
    x > 0 || throw(ArgumentError("x must be positive, got $x"))   # "x > 0, or else throw"
    return sqrt(x)
end

function describe(v)
    isempty(v) && return "empty"                                  # "if empty, return early"
    return "first element $(v[1]) of $(length(v))"
end

println(check_positive(16))
println(describe(Int[]), "; ", describe([3, 1, 2]))
x = 5
println(1 <= x <= 10 && iseven(x))      # chained comparison combined with &&
```

The pattern `cond && action` reads "if cond, then action", and `cond || action` reads "cond, or else action". They are used everywhere in Julia code for argument checks and early returns. (The non-short-circuit operators `&` and `|` are bitwise and/or, and evaluate both sides.)

:::quiz single
What does `f(x) = x > 0 || println("non-positive")` return when called as `f(-1)`?
- [ ] `false`
- [ ] `true`
- [x] `nothing`, after printing "non-positive"
- [ ] it throws an error because `println` doesn't return a `Bool`
> `x > 0` is false, so `||` evaluates its right-hand side, which prints the message and returns `nothing`. The value of `a || b` is the value of whichever side was evaluated last; only the *left* operand (and anything used in an `if` condition) must be a `Bool`. That is why `cond || throw(...)` and `cond && return x` work.
:::

## 3.2 Loops

The `for` loop iterates over anything iterable: ranges, arrays, strings, dictionaries, files, …

```julia
for i in 1:5                 # the range 1, 2, 3, 4, 5 (both ends included)
    print(i, " ")
end
println()
for i in 10:-3:0             # start:step:stop
    print(i, " ")
end
println()
for x in [2.5, 1.0, 4.0]     # the elements of an array
    print(x^2, " ")
end
println()
for c in "héllo"             # the characters of a string
    print(uppercase(c), ".")
end
println()
for (i, x) in enumerate(["a", "b", "c"])     # index and element together
    print(i, "=", x, " ")
end
println()
for (name, mass) in zip(["H", "He", "Li"], [1.008, 4.0026, 6.94])   # two collections in step
    println(rpad(name, 3), mass)
end
for i in 1:2, j in 1:3       # nested loops in one line: j varies fastest
    print("($i,$j) ")
end
println()
```

- A **range** `a:b` or `a:step:b` is not an array: it stores only its endpoints and step, so `1:10^9` takes no memory. `collect(1:5)` turns it into an array.
- `enumerate` and `zip` are **iterators**: they produce pairs on demand without building anything.
- To iterate over the *indices* of an array, use `eachindex(v)` rather than `1:length(v)`: it works for any array, including ones whose indices don't start at 1, and lets Julia skip bounds checks.

`while` loops run as long as a condition holds; `break` leaves the innermost loop and `continue` skips to its next iteration:

```julia
function collatz_demo(n)
    steps = 0
    while n != 1
        n = iseven(n) ? n ÷ 2 : 3n + 1
        steps += 1
    end
    return steps
end
println("27 reaches 1 after $(collatz_demo(27)) Collatz steps")

for k in 1:20
    k % 3 == 0 && continue          # skip multiples of 3
    k > 10 && break                 # stop after 10
    print(k, " ")
end
println()
```

The `while` loop is inside a function on purpose: a loop at the top level of a file that *assigns* to variables defined outside it runs into Julia's scope rules, which section 3.5 explains. Inside functions, loops simply work.

## 3.3 Functions

A function is defined with `function … end`, or in one line with `name(args) = expression`. The value of the **last expression** is returned automatically; `return` exits early.

```julia
function hypotenuse(a, b)
    c2 = a^2 + b^2
    sqrt(c2)                      # the last value is returned
end

area(r) = π * r^2                 # one-line ("assignment form") definition

function sign_word(x)
    x > 0 && return "positive"
    x < 0 && return "negative"
    return "zero"
end

println(hypotenuse(3, 4), "  ", area(1.0), "  ", sign_word(-2))
```

Use the long form for anything that doesn't fit on one line, and an explicit `return` when it helps the reader. Functions that are meant to return nothing end with `return nothing` or just `nothing` (or return whatever their last expression is, usually harmless).

### Several return values

Return a **tuple**; the caller unpacks it (this is called *destructuring*):

```julia
function minmax_mean(v)
    lo, hi = extrema(v)            # extrema returns a tuple (min, max)
    return lo, hi, sum(v) / length(v)
end

lo, hi, m = minmax_mean([3.0, 9.0, 4.5, 1.5])
println("min $lo, max $hi, mean $m")
r = minmax_mean([1, 2])
println(r, " is a ", typeof(r))
```

For results with more than two or three parts, return a **named tuple**, `(min=lo, max=hi, mean=m)`, so callers can write `r.mean` (Module 5).

### Optional, keyword and variable arguments

```julia
# optional (positional) arguments have defaults
function greet(name, greeting="Hello", punctuation="!")
    return "$greeting, $name$punctuation"
end
println(greet("Ada"), " ", greet("Ada", "Hi"), " ", greet("Ada", "Hi", "."))

# keyword arguments come after a semicolon, and are passed by name
function integrate(f, a, b; n=1000, method=:midpoint)
    h = (b - a) / n
    if method === :midpoint
        return h * sum(f(a + (i - 0.5) * h) for i in 1:n)
    elseif method === :trapezoid
        return h * (f(a) / 2 + sum(f(a + i * h) for i in 1:n-1) + f(b) / 2)
    else
        throw(ArgumentError("unknown method $method"))
    end
end
println(integrate(sin, 0, π))
println(integrate(sin, 0, π; n=10, method=:trapezoid))
println(integrate(x -> x^2, 0, 1, n=4))          # the ; is optional at the call site

# varargs: any number of arguments, collected into a tuple
function average(xs...)
    return sum(xs) / length(xs)
end
println(average(1, 2, 3, 4))
v = [10, 20, 30]
println(average(v...))                            # "splat" an array into separate arguments
```

- **Keyword arguments** make calls self-documenting (`integrate(f, 0, 1; n=10_000)`) and let you add options without breaking existing callers. Use them for settings; use positional arguments for the data the function operates on.
- `:midpoint` is a **Symbol**, an interned name, compared with `===`; symbols are the idiomatic way to pass "one of a few named choices".
- `xs...` in a definition collects extra arguments into a tuple; `v...` in a call **splats** a collection into separate arguments.
- `sum(f(x) for x in …)` uses a **generator**, which computes the terms on the fly without building an array (Module 5).

### Anonymous functions and do-blocks

`x -> x^2` is a function without a name. Functions are ordinary values: they can be stored in variables, passed to other functions and returned from them.

```julia
square = x -> x^2
println(square(7))
println(map(x -> 2x + 1, [1, 2, 3]))
println(filter(iseven, 1:10))                        # pass a named function: no parentheses
println(sum(abs2, [3, 4]), "  ", maximum(length, ["a", "abc", "ab"]))
compose_twice(f) = x -> f(f(x))                      # a function that returns a function
add3 = x -> x + 3
println(compose_twice(add3)(10))
op = rand(Bool) ? (+) : (*)                          # operators are functions too
println(op(6, 7) in (13, 42))
```

When the function argument is long, Julia's **do-block** syntax passes it as the *first* argument of the call, written after it:

```julia
result = map([1, 2, 3, 4]) do x
    if iseven(x)
        x^2
    else
        -x
    end
end
println(result)

# the same mechanism is used for resources that must be cleaned up, e.g. files (Module 25):
# open("data.txt") do io
#     for line in eachline(io) … end
# end                                   # the file is closed here, even after an error
```

`map(xs) do x … end` means exactly `map(x -> …, xs)`. You will see do-blocks for opening files, timing, and anything that runs a function in a managed context.

:::quiz multi
Given `f(a, b=2; c=3) = a + b + c`, which calls return `10`? (Select all that apply.)
- [x] `f(5)`
- [x] `f(1, 6)`
- [ ] `f(1, 2, 7)`
- [x] `f(2; c=6)`
- [x] `f(1, c=7)`
> `b` is an optional *positional* argument and `c` a *keyword* argument. `f(5)` is 5 + 2 + 3; `f(1, 6)` is 1 + 6 + 3; `f(2; c=6)` is 2 + 2 + 6; and `f(1, c=7)` is 1 + 2 + 7, since the semicolon at the call site is optional. `f(1, 2, 7)` is a `MethodError`: a keyword argument can only be passed by name.
:::

## 3.4 How arguments are passed

Julia passes arguments by **sharing**: the parameter inside the function is a new name bound to the *same object* the caller passed. Nothing is copied. Two consequences follow, and this diagram shows both:

:::mem Arguments are shared, not copied: mutation is visible to the caller, rebinding is not
```julia
function modify!(v, x)
    v[1] = 0
    x = 100
    v = [7, 7]
end
data = [1, 2, 3]
n = 5
modify!(data, n)
```
@ 6 | before the call: data is bound to an array, n to the integer 5
stack Main
  data : Vector{Int64} -> #a1 *
  n : Int64 = 5 *
heap
  #a1 : Vector{Int64} = 1 | 2 | 3 *
@ 2 | inside modify!: v and x are new names for the caller's objects
stack Main
  data : Vector{Int64} -> #a1
  n : Int64 = 5
stack modify!
  v : Vector{Int64} -> #a1 *
  x : Int64 = 5 *
heap
  #a1 : Vector{Int64} = 1 | 2 | 3
@ 2 | v[1] = 0 mutates the shared array: the caller will see this
stack Main
  data : Vector{Int64} -> #a1
  n : Int64 = 5
stack modify!
  v : Vector{Int64} -> #a1
  x : Int64 = 5
heap
  #a1 : Vector{Int64} = 0 | 2 | 3 *
@ 3 | x = 100 only rebinds the local name x; n is unaffected
stack Main
  data : Vector{Int64} -> #a1
  n : Int64 = 5
stack modify!
  v : Vector{Int64} -> #a1
  x : Int64 = 100 *
heap
  #a1 : Vector{Int64} = 0 | 2 | 3
@ 4 | v = [7, 7] rebinds the local v to a new array; data still refers to the old one
stack Main
  data : Vector{Int64} -> #a1
  n : Int64 = 5
stack modify!
  v : Vector{Int64} -> #a2 *
  x : Int64 = 100
heap
  #a1 : Vector{Int64} = 0 | 2 | 3
  #a2 : Vector{Int64} = 7 | 7 *
@ 9 | after the call: the local names are gone, #a2 is garbage; data shows the mutation only
stack Main
  data : Vector{Int64} -> #a1
  n : Int64 = 5
heap
  #a1 : Vector{Int64} = 0 | 2 | 3
  #a2 (freed) : Vector{Int64} = 7 | 7
:::

```julia
function modify!(v, x)
    v[1] = 0          # mutation: visible to the caller
    x = 100           # rebinding a local name: invisible
    v = [7, 7]        # rebinding again: invisible
end
data = [1, 2, 3]
n = 5
modify!(data, n)
println(data, "  ", n)
```

So a function **can modify a mutable argument** (an array, a dictionary, a mutable struct) but **cannot make the caller's variable refer to something else**. This is the same model as Python and Java, and it means passing a huge array to a function costs nothing.

Because mutation is visible to the caller, Julia uses a naming convention: **functions that modify one or more of their arguments end in `!`**. `sort(v)` returns a sorted copy; `sort!(v)` sorts `v` in place. By convention the modified argument comes first.

```julia
v = [3, 1, 2]
w = sort(v)
println(v, " ", w)       # v unchanged
sort!(v)
println(v)               # v sorted in place
push!(v, 10)             # push! adds to the end: modifies v
println(v)

function normalise!(x)
    s = sqrt(sum(abs2, x))
    x ./= s              # ./= divides every element in place (Module 6)
    return x
end
u = [3.0, 4.0]
normalise!(u)
println(u)
```

## 3.5 Scope

The **scope** of a variable is the region of code where its name is visible. Julia has a single **global scope** per module (for your scripts, the module `Main`) and **local scopes** introduced by functions, loops (`for`, `while`), comprehensions, `let` blocks and `try` blocks. `if` and `begin … end` blocks do *not* introduce a scope.

Inside a **function**, the rules are simple: a variable assigned in the function is local to it, and a loop inside the function can read and update the function's local variables freely.

```julia
function total(v)
    s = 0
    for x in v
        s += x            # s is the function's local variable: fine
    end
    return s
end
println(total(1:100))

function where_is_y()
    for i in 1:3
        y = i^2           # y is local to the loop body: a fresh y each iteration
    end
    # y doesn't exist here
    return @isdefined(y)
end
println(where_is_y())
```

At the **top level of a file** it is different. A `for` loop there introduces a local scope, and assigning to a global variable inside it is ambiguous: did you mean the global, or a new local? Julia warns, treats it as a new local, and the `+=` then fails because the local has no value yet:

```julia error
s = 0
for i in 1:3
    s += i
end
println(s)
```

Three fixes, in increasing order of good style:

1. declare the global: `global s += i` inside the loop (Module 1 used this);
2. wrap the code in a `let` block, which gives it a local scope of its own;
3. put the code in a **function**, which is what real programs do anyway, and which is also much faster (globals can't be specialised: Module 15).

In the **REPL** (and in Jupyter notebooks) the "soft scope" rule is relaxed, so the snippet above works there without `global`: interactive experimentation stays convenient, while files stay unambiguous.

```julia
let s = 0                 # let creates a new local scope with its own variables
    for i in 1:3
        s += i
    end
    println("let: ", s)
end
```

### Closures

A function defined inside another function can use the outer function's local variables. It **captures** them (the variables themselves, not copies of their values), creating a **closure**:

```julia
function make_counter()
    count = 0
    increment() = (count += 1)          # captures count
    return increment
end
c1 = make_counter()
c2 = make_counter()
c1(); c1()
println(c1(), " ", c2())                 # each counter has its own count

function make_polynomial(coeffs)
    return x -> sum(c * x^(k - 1) for (k, c) in enumerate(coeffs))
end
p = make_polynomial([1, 0, 2])            # 1 + 2x²
println(p(3), " ", map(p, 0:3))
```

Closures are how you create a function "configured" with some data: an integrand with parameters, an objective function for an optimiser, a callback that accumulates results. Module 13 uses them heavily.

:::quiz single
In a file (not the REPL), what happens when this runs?
```julia norun
total = 0
for x in [1, 2, 3]
    total = total + x
end
```
- [ ] `total` becomes 6
- [ ] `total` stays 0, silently
- [x] Julia warns that the assignment in soft scope is ambiguous, then throws `UndefVarError` because the local `total` has no value
- [ ] it is a syntax error
> In a file, a top-level `for` loop is a local scope, and assigning `total = …` inside it creates a *new local* `total` (with a warning, because it shadows a global of the same name). Reading `total + x` then refers to that local, which has no value yet: `UndefVarError`. In the REPL the same code works. Use `global total`, a `let` block, or better, a function.
:::

## 3.6 Recursion and the call stack

A function can call itself. Each call gets its own set of local variables, kept in a **frame** on the **call stack** until the call returns:

:::mem Calling factorial(3): every active call has its own frame
```julia
function fact(n)
    n <= 1 && return 1
    rest = fact(n - 1)
    return n * rest
end
r = fact(3)
```
@ 6 | the top level calls fact(3)
stack Main
  r : Int64 = ? *
@ 2 | fact(3) starts: a frame with its own n
stack Main
  r : Int64 = ?
stack fact
  n : Int64 = 3 *
  rest : Int64 = ? *
@ 3 | fact(3) calls fact(2): another frame on top
stack Main
  r : Int64 = ?
stack fact
  n : Int64 = 3
  rest : Int64 = ?
stack fact
  n : Int64 = 2 *
  rest : Int64 = ? *
@ 2 | fact(2) calls fact(1), which returns 1 immediately (the base case)
stack Main
  r : Int64 = ?
stack fact
  n : Int64 = 3
  rest : Int64 = ?
stack fact
  n : Int64 = 2
  rest : Int64 = ?
stack fact
  n : Int64 = 1 *
@ 4 | back in fact(2): rest = 1, returns 2 × 1 = 2; its frame disappears
stack Main
  r : Int64 = ?
stack fact
  n : Int64 = 3
  rest : Int64 = ?
stack fact
  n : Int64 = 2
  rest : Int64 = 1 *
@ 4 | back in fact(3): rest = 2, returns 3 × 2 = 6
stack Main
  r : Int64 = ?
stack fact
  n : Int64 = 3
  rest : Int64 = 2 *
@ 6 | r = 6; only the top-level frame remains
stack Main
  r : Int64 = 6 *
:::

Every recursive function needs a **base case** that stops the recursion. Without one, the stack grows until it overflows:

```julia error
countdown(n) = countdown(n - 1)     # no base case
countdown(10)
```

Recursion is natural for recursive structures (trees, nested data, divide-and-conquer algorithms), but each call costs a frame, and naive recursion can redo the same work exponentially often:

```julia
fib_slow(n) = n <= 2 ? 1 : fib_slow(n - 1) + fib_slow(n - 2)

function fib_fast(n)
    a, b = 1, 1
    for _ in 3:n
        a, b = b, a + b           # tuple assignment: both right-hand sides are computed first
    end
    return b
end

fib_slow(5); fib_fast(5)          # compile both before timing
n = 30                            # a variable, so that the compiler can't precompute the answer
println(fib_slow(n), " in ", @elapsed(fib_slow(n)), " s")
println(fib_fast(n), " in ", @elapsed(fib_fast(n)), " s")
println(fib_fast(90))
```

`fib_slow(30)` makes over a million calls (the call count grows like 1.618ⁿ), while the loop needs 28 steps. `a, b = b, a + b` swaps and updates in one statement because the right-hand side is evaluated completely before anything is assigned. Julia does **not** perform tail-call optimisation, so deep recursion (hundreds of thousands of levels) should be written as a loop.

## Exercises

:::exercise Collatz sequences
The Collatz map sends `n` to `n ÷ 2` if `n` is even and to `3n + 1` if it is odd. Write:

- `collatz_steps(n)`: the number of steps needed to reach 1 from `n >= 1` (`collatz_steps(1) == 0`, `collatz_steps(6) == 8`). Throw an `ArgumentError` if `n < 1`.
- `longest_collatz(limit)`: return a tuple `(start, steps)` for the starting value `1 <= start < limit` with the most steps (the smallest such start if there is a tie).

```julia starter
function collatz_steps(n)
    steps = 0
    while n > 1
        n = n ÷ 2
        steps += 1
    end
    return steps
end

longest_collatz(limit) = (1, 0)
```

```julia solution
function collatz_steps(n)
    n >= 1 || throw(ArgumentError("n must be at least 1, got $n"))
    steps = 0
    while n != 1
        n = iseven(n) ? n ÷ 2 : 3n + 1
        steps += 1
    end
    return steps
end

function longest_collatz(limit)
    best_start, best_steps = 1, 0
    for start in 1:limit-1
        s = collatz_steps(start)
        if s > best_steps
            best_start, best_steps = start, s
        end
    end
    return best_start, best_steps
end
```

```julia tests
@check_eq collatz_steps(1) 0
@check_eq collatz_steps(6) 8
@check_eq collatz_steps(27) 111
@check_eq collatz_steps(97) 118
@check_throws ArgumentError collatz_steps(0)
@check_eq longest_collatz(10) (9, 19)
@check_eq longest_collatz(100) (97, 118)
@check_eq longest_collatz(10_000) (6171, 261)
check_done()
```

**Line by line.** `n >= 1 || throw(...)` is the guard idiom: if the condition is false, the right side runs. The loop applies the map until `n` reaches 1; `iseven(n) ? n ÷ 2 : 3n + 1` is one expression choosing the next value. Note that `n` is a *local* name for the caller's integer, so modifying it inside the function doesn't affect the caller (integers are immutable; the parameter is simply rebound). `longest_collatz` keeps the best start so far and replaces it only on a **strictly** greater count, which keeps the smallest start in case of ties. Values along the way can climb far above the starting value (27 peaks at 9232), but for starts below 10 000 they fit easily in an `Int`.
:::

:::exercise Bisection with keyword arguments
Write `bisect(f, a, b; tol=1e-10, maxiter=200)` that finds a root of the continuous function `f` in the interval `[a, b]` by **bisection**: if `f(a)` and `f(b)` have opposite signs, the midpoint `m` replaces whichever endpoint has the same sign as `f(m)`, halving the interval each time. Stop when `b - a < tol` (or `f(m) == 0`) and return the midpoint. Throw an `ArgumentError` if `f(a)` and `f(b)` have the same sign, and an `ErrorException` (with `error("…")`) if `maxiter` iterations are not enough.

```julia starter
function bisect(f, a, b; tol=1e-10, maxiter=200)
    return (a + b) / 2
end
```

```julia solution
function bisect(f, a, b; tol=1e-10, maxiter=200)
    fa, fb = f(a), f(b)
    fa * fb <= 0 || throw(ArgumentError("f(a) and f(b) must have opposite signs"))
    fa == 0 && return float(a)
    fb == 0 && return float(b)
    for _ in 1:maxiter
        m = (a + b) / 2
        fm = f(m)
        (fm == 0 || b - a < tol) && return m
        if sign(fm) == sign(fa)
            a, fa = m, fm
        else
            b, fb = m, fm
        end
    end
    error("bisect did not converge in $maxiter iterations")
end
```

```julia tests
@check_close bisect(x -> x^2 - 2, 0, 2) sqrt(2) 1e-9
@check_close bisect(cos, 0, 3) π/2 1e-9
@check_close bisect(x -> x^3 - x - 2, 1, 2; tol=1e-12) 1.5213797068045676 1e-11
@check_close bisect(x -> x - 1, 1, 5) 1.0
@check_throws ArgumentError bisect(x -> x^2 + 1, -1, 1)
@check_throws ErrorException bisect(x -> x^2 - 2, 0, 2; tol=1e-12, maxiter=5)
@check abs(bisect(x -> exp(x) - 10, 0.0, 5.0; tol=1e-3) - log(10)) < 1e-3
check_done()
```

**Line by line.** `f` is an ordinary argument that happens to be a function; the tests pass anonymous functions and also `cos` itself. `fa * fb <= 0` is true when the signs differ (or one endpoint is already a root, handled next and returned with `float` so the result type is always floating point). Each iteration evaluates `f` once at the midpoint and keeps the half-interval whose endpoints still bracket the root, comparing *signs* rather than the product `fm * fa`, which could underflow to zero for tiny values. The interval halves every time, so reaching `tol` from width `w` takes about log₂(w/tol) iterations, 35 for the first test: bisection is slow but **guaranteed** to converge, which is why robust root finders (Brent's method, Module 20) fall back on it. The keyword arguments have defaults, so most callers never mention them, while the tests override them by name.
:::

## Challenge questions

**1.** Why does Julia refuse `if 1 … end` when C, Python and JavaScript accept it?

:::answer Answer
Implicit truthiness is a frequent source of bugs: in Python `if x:` is false for `0`, `0.0`, `""`, `[]`, `None` and empty containers, so a legitimate value of zero is easily confused with "missing". Requiring a `Bool` forces the programmer to state the intended test (`!isempty(v)`, `x !== nothing`, `x != 0`), and it also helps the compiler: a condition is always a single `Bool`, never a value of unknown type that needs converting.
:::

**2.** A function `scale!(v, a)` multiplies a vector by `a` in place, and a caller writes `w = scale!(copy(v), 2)`. Why might this caller have chosen `copy`, and what should `scale!` return so that this pattern works?

:::answer Answer
The caller wants a scaled version without modifying `v`, and there is no non-mutating `scale`. By copying first, only the copy is modified. For `w = scale!(copy(v), 2)` to work, `scale!` must **return the modified array** (not `nothing`), which is the convention in Julia's standard library (`sort!`, `push!`, `fill!` all return their first argument). A library typically then offers the non-mutating version as a one-liner: `scale(v, a) = scale!(copy(v), a)`.
:::

**3.** What does this print, and why? `fs = [() -> i for i in 1:3]; println([f() for f in fs])`

:::answer Answer
`[1, 2, 3]`. Each iteration of a comprehension (like each iteration of a `for` loop) has a **fresh** binding of `i`, so each closure captures a different variable. In languages where the loop variable is a single variable shared by all iterations (old JavaScript `var`, Python), the equivalent code gives `[3, 3, 3]`. Julia's behaviour is the one you almost always want.
:::

## Module project: a number-theory toolkit

**Goal.** A program that reads a limit `N` from standard input and reports, using small functions with clear names:

1. the number of primes up to `N`, computed with the **sieve of Eratosthenes**, and the largest one;
2. the number of **twin-prime pairs** `(p, p + 2)` up to `N`, and the largest pair;
3. a check of **Goldbach's conjecture** (every even number 4 ≤ n ≤ N is the sum of two primes), reporting the even number whose smallest such prime is largest;
4. the **prime factorisation** of a few numbers, printed like `360 = 2^3 × 3^2 × 5`, and Euler's **totient** φ(n) computed from it;
5. the sum and count of primes in a range, using a function that takes the sieve and a range.

:::answer Full solution with line-by-line explanation
```julia
"""
    sieve(n)

Return a vector `isprime` of length `n` with `isprime[k] == true` exactly when `k` is prime.
"""
function sieve(n)
    isprime = trues(n)            # a BitVector: one bit per entry
    n >= 1 && (isprime[1] = false)
    for p in 2:isqrt(n)
        isprime[p] || continue
        for multiple in p*p:p:n   # smaller multiples were crossed out by smaller primes
            isprime[multiple] = false
        end
    end
    return isprime
end

primes_upto(isprime) = findall(isprime)

function twin_primes(isprime)
    pairs = Tuple{Int,Int}[]
    for p in 3:length(isprime)-2
        isprime[p] && isprime[p+2] && push!(pairs, (p, p + 2))
    end
    return pairs
end

function goldbach_hardest(isprime)
    worst_n, worst_p = 0, 0
    for n in 4:2:length(isprime)
        p = 2
        while !(isprime[p] && isprime[n-p])
            p += 1
            p > n ÷ 2 && error("Goldbach fails for $n!")   # never happens, as far as anyone knows
        end
        if p > worst_p
            worst_n, worst_p = n, p
        end
    end
    return worst_n, worst_p
end

function factorize(n)
    n >= 2 || throw(ArgumentError("factorize needs n ≥ 2"))
    factors = Pair{Int,Int}[]      # prime => exponent
    d = 2
    while d * d <= n
        if n % d == 0
            k = 0
            while n % d == 0
                n ÷= d
                k += 1
            end
            push!(factors, d => k)
        end
        d += d == 2 ? 1 : 2          # 2, 3, 5, 7, 9, …: skip even candidates
    end
    n > 1 && push!(factors, n => 1)  # what remains is a prime
    return factors
end

format_factors(fs) = join((k == 1 ? "$p" : "$p^$k" for (p, k) in fs), " × ")

totient(n) = n == 1 ? 1 : prod(p^(k - 1) * (p - 1) for (p, k) in factorize(n))

function primes_in(isprime, r::AbstractRange)
    count, total = 0, 0
    for k in r
        if isprime[k]
            count += 1
            total += k
        end
    end
    return (; count, total)          # a named tuple (count = count, total = total)
end

N = parse(Int, readline())
N >= 10 || error("please give N ≥ 10")
isprime = sieve(N)

ps = primes_upto(isprime)
println("primes up to $N: $(length(ps)), the largest is $(last(ps))")

tw = twin_primes(isprime)
println("twin-prime pairs: $(length(tw)), the largest is $(last(tw))")

n, p = goldbach_hardest(isprime)
println("Goldbach holds up to $N; hardest case: $n = $p + $(n - p)")

for m in (360, 1001, 65536, 999_983, 600_851_475_143)
    fs = factorize(m)
    println(lpad(m, 13), " = ", format_factors(fs), "   φ = ", totient(m))
end

r = primes_in(isprime, 1000:2000)
println("primes in 1000:2000: count $(r.count), sum $(r.total)")
```
```stdin
1000000
```

**The sieve.** `trues(n)` creates a `BitVector`, which stores one bit per entry (a million entries take 125 KB). For each prime `p` up to √N, the inner loop crosses out `p², p² + p, …`; smaller multiples `k·p` with `k < p` were already crossed out when processing the prime factors of `k`. The range `p*p:p:n` expresses this directly. `isprime[p] || continue` skips composite `p` with the short-circuit idiom. The text above `sieve` is a **docstring**: in the REPL, `?sieve` would show it (Module 12).

**Finding primes.** `findall(isprime)` returns the indices where the vector is `true`: the primes themselves. `last(ps)` is the largest.

**Twin primes.** The loop pushes `(p, p + 2)` tuples into a vector typed `Tuple{Int,Int}[]`; giving the element type when creating an empty vector keeps it concrete and efficient (Module 15).

**Goldbach.** For each even `n`, the smallest prime `p` with `n - p` also prime is found by trying `p = 2, 3, 4, …` (the sieve answers "is it prime?" in constant time). The hardest case below 10⁶ needs a surprisingly small `p`, which is why the conjecture has been verified up to 4 × 10¹⁸ by computer.

**Factorisation.** Trial division by 2, 3, 5, 7, 9, … (odd numbers after 2) up to √n; each prime factor is divided out completely, counting its exponent, and stored as a **pair** `d => k`. Whatever remains above 1 at the end is a prime larger than √n. `600_851_475_143` (Project Euler's problem 3) factors instantly because its prime factors are small. `format_factors` joins the pieces with " × " using a generator, and `totient` applies φ(pᵏ) = pᵏ⁻¹(p − 1) multiplicatively.

**Named tuples.** `primes_in` returns `(; count, total)`, shorthand for `(count = count, total = total)`, so the caller can write `r.count` and `r.total`. Its second argument is declared `r::AbstractRange`: a **type annotation** saying the function accepts any range; calling it with something else would be a `MethodError` (Module 9).
:::
