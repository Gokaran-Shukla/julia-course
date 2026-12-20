---
title: Multiple Dispatch
part: Part II · The Julia Way
focus: ★★★ Core
time: 10 h
summary: Generic functions and methods; dispatch on the types of all arguments, compared with single dispatch in object-oriented languages; inspecting method tables with methods and @which; specificity rules and how Julia picks the most specific method; method ambiguities and how to resolve them; extending Base functions for your own types (and why type piracy is a bad idea); conversion and promotion rules so that your types mix with built-in numbers; dispatching on values with Val; how dispatch costs nothing when types are known; designing with dispatch and the expression problem. Project: a symbolic differentiator whose derivative and simplification rules are methods.
---

**Multiple dispatch** is the central idea of Julia, the one that the type system, the performance model and the package ecosystem are all built around. A function in Julia is a *generic function*: a name with a collection of **methods**, each defined for particular argument types. When you call the function, Julia looks at the types of **all** the arguments and runs the most specific method that applies. That sounds like a small variation on function overloading, but it changes how programs are designed: behaviour is attached to *combinations* of types, any package can add methods to any function for its own types, and independently written packages compose without knowing about each other.

## 9.1 Functions and methods

```julia
describe(x) = "something"                         # a fallback for any type
describe(x::Number) = "a number"
describe(x::Integer) = "an integer"
describe(x::AbstractString) = "a string of length $(length(x))"
describe(x::Integer, y::Integer) = "two integers"
describe(x::Number, y::Number) = "two numbers"

println(describe(:sym), " | ", describe(2.5), " | ", describe(7), " | ", describe("hi"))
println(describe(1, 2), " | ", describe(1, 2.0), " | ", describe(1.0, 2.0))
println(methods(describe))
```

Each `describe(…) = …` line adds a **method** to the single generic function `describe`; `methods` lists them. For each call, Julia considers every method whose signature matches the argument types and picks the most specific: `7` matches `Any`, `Number` and `Integer`, and `Integer` is the most specific. The number of arguments is part of the signature too.

### Dispatch on all arguments

In object-oriented languages, `a.collide(b)` chooses the method by the type of `a` only (**single dispatch**); handling the type of `b` requires extra machinery (the visitor pattern, or `instanceof` checks). Julia chooses on all arguments at once, so interactions between pairs of types are expressed directly:

```julia
abstract type Body end
struct Asteroid <: Body; mass::Float64; end
struct Ship <: Body; name::String; end
struct Planet <: Body; name::String; end

collide(a::Body, b::Body) = "$(nameof(typeof(a))) and $(nameof(typeof(b))) bounce off each other"
collide(a::Asteroid, b::Ship) = "the asteroid damages $(b.name)"
collide(a::Ship, b::Asteroid) = collide(b, a)                 # symmetric
collide(a::Asteroid, b::Asteroid) = "the asteroids merge into one of mass $(a.mass + b.mass)"
collide(a::Body, b::Planet) = "$(nameof(typeof(a))) crashes on $(b.name)"
collide(a::Planet, b::Body) = collide(b, a)
collide(a::Planet, b::Planet) = "a planetary catastrophe"

objects = [Asteroid(1e12), Ship("Rocinante"), Planet("Ceres"), Asteroid(5e11)]
for i in eachindex(objects), j in i+1:length(objects)
    println(collide(objects[i], objects[j]))
end
```

Each rule is one method, and adding a new kind of body or a new interaction means adding methods, not editing a growing `if typeof(a) == … && typeof(b) == …` chain.

## 9.2 Specificity and ambiguity

When several methods match, Julia chooses the one whose signature is **more specific in every argument** (a type is more specific than its supertypes). If no single method is at least as specific as all the others, the call is **ambiguous** and Julia refuses to guess:

```julia norun
g(x::Int, y) = "Int first"
g(x, y::Int) = "Int second"
println(g(1, 2.0))
println(g(1.0, 2))
println(g(1, 2))          # both match, neither is more specific
```

```text
Int first
Int second
ERROR: MethodError: g(::Int64, ::Int64) is ambiguous.

Candidates:
  g(x, y::Int64)
    @ Main main.jl:2
  g(x::Int64, y)
    @ Main main.jl:1

Possible fix, define
  g(::Int64, ::Int64)
```

(This example is shown rather than run: printing an ambiguity error takes Julia longer than the online runner allows. Paste it into your own REPL.)

The fix is to add a method for the overlap, which is more specific than both:

```julia
g(x::Int, y) = "Int first"
g(x, y::Int) = "Int second"
g(x::Int, y::Int) = "both Int"
println(g(1, 2.0), " | ", g(1.0, 2), " | ", g(1, 2))
using InteractiveUtils
println(@which g(1, 2))              # which method would this call use?
println(@which g(1, 2.0))
println(@which 1 + 2.0)               # works for any function, including Base's
```

`@which` shows the method that a call dispatches to, with its file and line: invaluable when you are not sure which code runs. Ambiguities are rare in practice when methods are designed around a clear hierarchy, and `Test.detect_ambiguities(MyModule)` finds them in a package.

:::quiz single
Given `h(x::Real, y::Real) = 1`, `h(x::Integer, y::Real) = 2` and `h(x::Real, y::Integer) = 3`, what does `h(1, 2)` do?
- [ ] returns 1
- [ ] returns 2, because the first argument is checked first
- [x] throws a `MethodError` reporting an ambiguity
- [ ] returns 3, because the last definition wins
> Methods 2 and 3 both match `(Int, Int)` and both are more specific than method 1, but neither is more specific than the other: method 2 is more specific in the first argument and method 3 in the second. Julia never prefers one argument position over another, so the call is ambiguous until you define `h(x::Integer, y::Integer)`.
:::

## 9.3 Extending functions for your own types

The functions in Julia's standard library are generic functions like any other, so you can add methods for your own types. This is how a user-defined type becomes a first-class citizen: it prints nicely, works with `+`, can be iterated, sorted, used as a dictionary key, and so on.

```julia
struct Vec2
    x::Float64
    y::Float64
end

Base.:+(a::Vec2, b::Vec2) = Vec2(a.x + b.x, a.y + b.y)       # operators are functions: :+ quotes the name
Base.:-(a::Vec2, b::Vec2) = Vec2(a.x - b.x, a.y - b.y)
Base.:*(s::Real, a::Vec2) = Vec2(s * a.x, s * a.y)
Base.:*(a::Vec2, s::Real) = s * a
Base.zero(::Type{Vec2}) = Vec2(0, 0)
Base.abs(a::Vec2) = hypot(a.x, a.y)
Base.show(io::IO, a::Vec2) = print(io, "⟨", a.x, ", ", a.y, "⟩")

vs = [Vec2(1, 0), Vec2(0, 2), Vec2(3, 3)]
println(vs[1] + vs[2], "  ", 2vs[3], "  ", abs(vs[3] - vs[1]))
println(sum(vs))                          # Base's sum just works: it uses +
```

`sum(vs)` works without any extra code: the generic `sum` in Base uses `+` (and `zero` for empty collections), and we provided methods for both. This is the payoff of generic functions: **code written once against an interface works for types its author never saw.** What doesn't work yet is `sum(vs) / 3`, because we never defined `/` for a `Vec2` and a number; that is one more line, `Base.:/(a::Vec2, s::Real) = Vec2(a.x / s, a.y / s)`.

Two ways to extend a Base function:

- qualify the name: `Base.show(io::IO, a::Vec2) = …`, `Base.:+(a::Vec2, b::Vec2) = …` (recommended: every extension is visibly marked);
- or `import Base: show, +` once, and then define `show(…)` and `+(…)` directly.

Without either, `show(io, a::Vec2) = …` would create a **new** function called `show` in your module, unrelated to Base's, and printing would not use it.

:::warn Type piracy
Only add methods to a function if you own the function **or** at least one of the argument types. Defining `Base.:+(a::String, b::String) = a * b` (neither `+` nor `String` is yours) changes the behaviour of every other package that uses `+` with strings. This is called **type piracy**, and it is the one rule of thumb about dispatch that the Julia community treats as nearly absolute.
:::

## 9.4 Conversion and promotion

Built-in numbers mix freely (`1 + 2.5`, `1//2 + 1`) because of **promotion** (Module 2). The mechanism is ordinary Julia code that your types can join. Here is a type for integers modulo `N`, where the modulus is a type parameter:

```julia
struct Mod{N} <: Number
    val::Int
    Mod{N}(x::Integer) where {N} = new(mod(x, N))
end

Base.:+(a::Mod{N}, b::Mod{N}) where {N} = Mod{N}(a.val + b.val)
Base.:-(a::Mod{N}, b::Mod{N}) where {N} = Mod{N}(a.val - b.val)
Base.:*(a::Mod{N}, b::Mod{N}) where {N} = Mod{N}(a.val * b.val)
Base.show(io::IO, a::Mod{N}) where {N} = print(io, a.val, " (mod ", N, ")")

# teach Julia how to mix Mod{N} with ordinary integers:
Base.convert(::Type{Mod{N}}, x::Integer) where {N} = Mod{N}(x)
Base.promote_rule(::Type{Mod{N}}, ::Type{<:Integer}) where {N} = Mod{N}

a = Mod{7}(10)
println(a, "   ", a + Mod{7}(5), "   ", a * a)
println(a + 4, "   ", 3 * a, "   ", a - 20)       # mixed arithmetic now works via promotion
println(a^100)                                     # generic power-by-squaring from Base
println(sum(Mod{7}(k) for k in 1:10), "   ", prod(Mod{13}.(1:12)))   # Wilson's theorem: (p-1)! ≡ -1
```

`promote_rule(Mod{N}, Integer) = Mod{N}` declares that the common type of a `Mod{N}` and any integer is `Mod{N}`, and `convert` says how to turn an integer into one. Base's fallback `+(x::Number, y::Number) = +(promote(x, y)...)` then does the rest: `a + 4` promotes `4` to `Mod{7}(4)` and calls our `+`. Because `Mod{N} <: Number`, many generic functions (`^`, `sum`, `prod`, `one`, comparisons via promotion) work immediately; `a^100` uses Base's repeated-squaring algorithm with our `*`. Notice that `Mod{7}` and `Mod{5}` are different types with no promotion between them, so `Mod{7}(1) + Mod{5}(1)` is an error, as it should be.

## 9.5 Dispatching on values

Dispatch works on types, but any plain value (a number, a symbol, a tuple of them) can be lifted into a type with **`Val`**, which allows dispatch on values that are known when the code is written:

```julia
integrate(f, a, b, ::Val{:midpoint}; n=100) = (h = (b - a) / n; h * sum(f(a + (i - 0.5)h) for i in 1:n))
integrate(f, a, b, ::Val{:simpson}; n=100) = begin
    h = (b - a) / n
    s = f(a) + f(b) + sum((isodd(i) ? 4 : 2) * f(a + i * h) for i in 1:n-1)
    h / 3 * s
end
integrate(f, a, b, method::Symbol=:simpson; kw...) = integrate(f, a, b, Val(method); kw...)

println(integrate(sin, 0, π, :midpoint), "  ", integrate(sin, 0, π, :simpson))
println(typeof(Val(:simpson)), "  ", Val(3) isa Val{3})
```

`Val(:simpson)` is an instance of the type `Val{:simpson}`, so a method declared `::Val{:simpson}` is selected for it. This replaces a run-time `if method == :simpson` with a method table; it is most useful when the value is a compile-time constant (then the dispatch is resolved by the compiler), and it is how many packages select algorithms: `solve(problem, Tsit5())` in DifferentialEquations.jl dispatches on the algorithm's type. Don't overuse it: dispatching on a value that is only known at run time costs a dynamic dispatch, often slower than the `if`.

## 9.6 Why dispatch is fast

Dispatch sounds expensive (searching a method table on every call), but in well-written code it **costs nothing**. When the compiler compiles a function, it knows the types of the arguments (Module 1: each function is compiled for specific types), and type inference usually determines the types of everything inside, so it resolves which method each call will use **at compile time**, and can then inline it:

```julia
using InteractiveUtils
struct Celsius; t::Float64; end
struct Fahrenheit; t::Float64; end
kelvin(c::Celsius) = c.t + 273.15
kelvin(f::Fahrenheit) = (f.t - 32) * 5 / 9 + 273.15
average_kelvin(a, b) = (kelvin(a) + kelvin(b)) / 2
println(average_kelvin(Celsius(20), Fahrenheit(68)))
display(@code_typed debuginfo=:none average_kelvin(Celsius(20), Fahrenheit(68)))
```

The typed code contains no calls to `kelvin` at all: both methods were chosen during compilation and inlined into plain floating-point arithmetic. Dynamic dispatch (a run-time method lookup) happens only when the compiler can't infer the types, for example when iterating over a `Vector{Any}` or a `Vector{Shape}` with an abstract element type. Even then it is a fast hash lookup, but it prevents inlining. Module 15 shows how to spot it with `@code_warntype`.

:::quiz multi
Which statements about multiple dispatch in Julia are true? (Select all that apply.)
- [x] The method is chosen using the types of all arguments, not just the first
- [ ] Methods are chosen using the declared types of the variables passed in, as in C++ overloading
- [x] When argument types are known at compile time, the method is selected during compilation and can be inlined
- [x] Adding a method for your own type to `Base.show` changes how values of your type print everywhere
- [ ] Defining `Base.:*(a::String, b::Int)` in your package is good style, since it is a useful operation
> Julia dispatches on the **run-time** types of all arguments (variables have no declared types to use), but when the compiler can infer those types, the choice is made at compile time at zero cost. Extending `Base.show` for your own type is exactly how printing is customised. Adding methods to a Base function for Base types only (`String`, `Int`) is type piracy.
:::

## 9.7 Designing with dispatch

Multiple dispatch makes it easy to extend a program in *both* directions that matter:

| You want to add… | In OOP (single dispatch) | With multiple dispatch |
|---|---|---|
| a new type that works with existing operations | easy: a new subclass | easy: a new type plus methods |
| a new operation on existing types | hard: edit every class, or the visitor pattern | easy: a new function with methods |
| an operation specific to a pair of types | awkward (double dispatch) | natural: a method for the pair |

This is the classic **expression problem**, and multiple dispatch solves it. It is also why Julia packages compose so well: a package defining a new number type (dual numbers, intervals, units, measurements with uncertainties) and a package defining a generic algorithm (an ODE solver, a linear solver, an optimiser) never need to know about each other; as long as both use the generic functions `+`, `*`, `zero`, `one`, …, the algorithm runs on the new numbers. Here is a small demonstration with a generic Newton solver and a number type that carries an uncertainty:

```julia
struct Measured <: Number
    val::Float64
    err::Float64
end
Base.:+(a::Measured, b::Measured) = Measured(a.val + b.val, hypot(a.err, b.err))
Base.:-(a::Measured, b::Measured) = Measured(a.val - b.val, hypot(a.err, b.err))
Base.:*(a::Measured, b::Measured) = Measured(a.val * b.val, abs(a.val * b.val) * hypot(a.err / a.val, b.err / b.val))
Base.:/(a::Measured, b::Measured) = Measured(a.val / b.val, abs(a.val / b.val) * hypot(a.err / a.val, b.err / b.val))
Base.convert(::Type{Measured}, x::Real) = Measured(x, 0.0)
Base.promote_rule(::Type{Measured}, ::Type{<:Real}) = Measured
Base.show(io::IO, m::Measured) = print(io, round(m.val; sigdigits=5), " ± ", round(m.err; sigdigits=2))

# a generic algorithm, written knowing nothing about Measured:
function heron_sqrt(a; iters=6)
    x = a
    for _ in 1:iters
        x = (x + a / x) / 2          # Newton's method for x² = a
    end
    return x
end
println(heron_sqrt(2.0))
println(heron_sqrt(Measured(2.0, 0.1)))       # uncertainty propagated through the algorithm
L = Measured(1.20, 0.01); g = Measured(9.81, 0.02)
println("pendulum period 2π√(L/g) = ", 2π * heron_sqrt(L / g))
```

`heron_sqrt` was written for ordinary numbers, yet it runs unchanged on values with uncertainties, because every operation it performs dispatches to `Measured`'s methods (with `2` promoted to a `Measured` with zero error). Our tiny type is too naive, though: it treats every operand as independent, while inside the iteration `x` and `a` are strongly correlated, so it reports ±0.05 for √(2 ± 0.1) where the correct linear propagation gives 0.1/(2√2) ≈ ±0.035, and it overestimates the pendulum's uncertainty in the same way. The registered package Measurements.jl tracks correlations and gets both right; it works with DifferentialEquations.jl to propagate uncertainties through entire ODE solutions. The point stands: the *algorithm* needed no changes at all.

## Exercises

:::exercise Rock, paper, scissors by dispatch
Define an abstract type `Move` with three concrete subtypes `Rock`, `Paper` and `Scissors` (structs without fields). Write a function `play(a::Move, b::Move)` that returns `:first`, `:second` or `:draw`, implemented **only with methods**, without any `if` or comparison of types:

- a method for each winning pair (e.g. `play(::Rock, ::Scissors) = :first`);
- one method that makes the losing pairs symmetric;
- one method for draws that uses diagonal dispatch (`play(::T, ::T) where {T<:Move}`).

Also write `beats(m::Move)` returning the move that `m` beats (`beats(Rock()) == Scissors()`).

```julia starter
abstract type Move end
struct Rock <: Move end
struct Paper <: Move end
struct Scissors <: Move end
play(a::Move, b::Move) = :draw
beats(m::Move) = m
```

```julia solution
abstract type Move end
struct Rock <: Move end
struct Paper <: Move end
struct Scissors <: Move end

play(::Rock, ::Scissors) = :first
play(::Scissors, ::Paper) = :first
play(::Paper, ::Rock) = :first
play(::T, ::T) where {T<:Move} = :draw
function play(a::Move, b::Move)                # any other pair: b beats a
    return play(b, a) === :first ? :second : error("no rule for $a vs $b")
end

beats(::Rock) = Scissors()
beats(::Scissors) = Paper()
beats(::Paper) = Rock()
```

```julia tests
@check_eq play(Rock(), Scissors()) :first
@check_eq play(Scissors(), Rock()) :second
@check_eq play(Paper(), Rock()) :first
@check_eq play(Rock(), Paper()) :second
@check_eq play(Scissors(), Paper()) :first
@check_eq play(Paper(), Scissors()) :second
@check_eq play(Paper(), Paper()) :draw
@check_eq play(Rock(), Rock()) :draw
@check_eq beats(Rock()) Scissors()
@check all(play(m, beats(m)) === :first for m in (Rock(), Paper(), Scissors()))
check_done()
```

**Line by line.** Field-less structs are **singleton types**: `Rock()` is the only value of type `Rock`, and two `Rock()` values are identical. The three winning rules are the specific methods. `play(::T, ::T) where {T<:Move}` matches exactly when both arguments have the same type, which makes it more specific than the generic `(Move, Move)` fallback for the draw cases. The fallback handles the three remaining (losing) pairs by asking the reversed question: `play(b, a)` dispatches to a winning rule and returns `:first`, so the original call returns `:second`. Specificity guarantees that the fallback never runs for winning pairs or draws, so the `error` branch is unreachable; it is there to make a missing rule obvious if someone adds a fourth move. The last test checks that `beats` and `play` agree.
:::

:::exercise Modular inverse and exponentiation
Using the `Mod{N}` type below (already defined for you in the starter), add:

- `Base.inv(a::Mod{N})`: the multiplicative inverse modulo `N`, computed with the **extended Euclidean algorithm**; throw a `DomainError` if `gcd(a.val, N) != 1`;
- `Base.:/(a::Mod{N}, b::Mod{N})` as `a * inv(b)`;
- `Base.one(::Type{Mod{N}})` and `Base.zero(::Type{Mod{N}})`, so that generic code such as `prod` and `^` work;
- `Base.:(==)(a::Mod{N}, b::Integer)` comparing with an ordinary integer modulo `N`.

```julia starter
struct Mod{N} <: Number
    val::Int
    Mod{N}(x::Integer) where {N} = new(mod(x, N))
end
Base.:+(a::Mod{N}, b::Mod{N}) where {N} = Mod{N}(a.val + b.val)
Base.:*(a::Mod{N}, b::Mod{N}) where {N} = Mod{N}(a.val * b.val)
Base.:-(a::Mod{N}, b::Mod{N}) where {N} = Mod{N}(a.val - b.val)
Base.inv(a::Mod{N}) where {N} = a
```

```julia solution
struct Mod{N} <: Number
    val::Int
    Mod{N}(x::Integer) where {N} = new(mod(x, N))
end
Base.:+(a::Mod{N}, b::Mod{N}) where {N} = Mod{N}(a.val + b.val)
Base.:*(a::Mod{N}, b::Mod{N}) where {N} = Mod{N}(a.val * b.val)
Base.:-(a::Mod{N}, b::Mod{N}) where {N} = Mod{N}(a.val - b.val)

function Base.inv(a::Mod{N}) where {N}
    # extended Euclid: keep r = s*a + t*N, track only s
    r0, r1 = a.val, N
    s0, s1 = 1, 0
    while r1 != 0
        q = r0 ÷ r1
        r0, r1 = r1, r0 - q * r1
        s0, s1 = s1, s0 - q * s1
    end
    r0 == 1 || throw(DomainError(a.val, "$(a.val) has no inverse modulo $N"))
    return Mod{N}(s0)
end
Base.:/(a::Mod{N}, b::Mod{N}) where {N} = a * inv(b)
Base.one(::Type{Mod{N}}) where {N} = Mod{N}(1)
Base.zero(::Type{Mod{N}}) where {N} = Mod{N}(0)
Base.:(==)(a::Mod{N}, b::Integer) where {N} = a.val == mod(b, N)
```

```julia tests
@check_eq inv(Mod{7}(3)).val 5
@check_eq (Mod{11}(7) * inv(Mod{11}(7))).val 1
@check (Mod{13}(5) / Mod{13}(5)) == 1
@check_eq (Mod{97}(10) / Mod{97}(3) * Mod{97}(3)).val 10
@check_throws DomainError inv(Mod{12}(8))
@check Mod{1_000_000_007}(2)^1_000_000_006 == 1
@check prod(Mod{13}(k) for k in 1:12) == -1
@check_eq one(Mod{5}).val 1
@check_eq sum(Mod{5}[]).val 0
@check all(Mod{31}(k) * inv(Mod{31}(k)) == 1 for k in 1:30)
check_done()
```

**Line by line.** The extended Euclidean algorithm runs Euclid's gcd algorithm on `(a, N)` while keeping, for each remainder `r`, a coefficient `s` with `r ≡ s·a (mod N)`. When the remainder sequence reaches the gcd, its coefficient is the inverse, provided the gcd is 1; otherwise no inverse exists (8 and 12 share the factor 4). The constructor's `mod` brings negative coefficients back into range. Defining `one` and `zero` for the **type** (`::Type{Mod{N}}`) is what generic code needs: `prod` of an empty collection and the power algorithm start from `one(T)`, and `sum` of an empty `Mod{5}[]` uses `zero`. With `*` and `one` defined, `a^k` comes from Base's generic power-by-squaring in about 60 multiplications even for k = 10⁹ + 6, which confirms Fermat's little theorem for the prime 10⁹ + 7. The `==` method with an `Integer` lets tests compare with plain numbers, including `-1` (Wilson's theorem: 12! ≡ −1 mod 13).
:::

## Challenge questions

**1.** Why does Julia not let one argument position take priority over another when resolving dispatch (which would make ambiguities impossible)?

:::answer Answer
Prioritising, say, the first argument would make dispatch depend on argument order rather than on meaning, reintroducing the asymmetry of single dispatch: `collide(asteroid, ship)` and `collide(ship, asteroid)` would follow different rules, and a method specific in the second argument could be silently shadowed by a more generic method that happens to be specific in the first. Julia's rule (a method wins only if it is at least as specific in every argument) means the chosen method is always genuinely the best match. Ambiguities are reported instead of resolved arbitrarily, and they are easy to fix by adding the method for the intersection.
:::

**2.** A package defines `struct Money <: Number`. Why might defining `Base.promote_rule(::Type{Money}, ::Type{Float64}) = Money` be a bad idea, while a rule for `Integer` might be fine?

:::answer Answer
Promotion should go to a type that can represent both values without losing meaning. Promoting floats to money means `price * 1.1` becomes `Money` arithmetic on a float conversion, rounding to cents (or worse, an inexact conversion error) at every mixed operation, and it makes `Money + 3.5` legal even though adding a dimensionless float to an amount of money is usually a bug. Multiplying money by a number makes sense, but that is better expressed with explicit methods `*(::Money, ::Real)` than with promotion, which also enables addition. Promotion rules are global statements about how types combine, so they should only be defined when mixing is genuinely meaningful and lossless.
:::

**3.** What is the "expression problem", and how does multiple dispatch address it?

:::answer Answer
The expression problem (Philip Wadler) asks how to add both new data types and new operations to a program without modifying existing code and while keeping type safety. In OOP, new types are easy (subclass) but new operations require editing every class; in functional languages with algebraic data types, new operations are easy (a new function with pattern matching) but new types require editing every function. With multiple dispatch, types and functions are independent: a new type just adds methods to existing functions, and a new function just adds methods for existing types, all from outside the original code, in any package.
:::

## Module project: a symbolic differentiator

**Goal.** Represent mathematical expressions as a tree of small types, and implement **evaluation**, **printing**, **symbolic differentiation** and **simplification**, each as a set of methods dispatched on the node types:

1. Node types: `Const`, `Var`, `Add`, `Mul`, `Pow` (with a constant exponent), and function applications `Sin`, `Cos`, `Exp`, `Log`, all subtypes of an abstract `Sym`.
2. Operator methods so that expressions can be written naturally: `x = Var(:x); f = 3x^2 + sin(x)`.
3. `evaluate(e, env)` with a dictionary of variable values.
4. `derivative(e, v)` using the sum, product, power and chain rules.
5. `simplify` rules as methods: `0 + e → e`, `1 * e → e`, `0 * e → 0`, constant folding, `e^1 → e`, applied bottom-up.
6. `show` with minimal parentheses, and a check of the derivative against a finite difference.

:::answer Full solution with line-by-line explanation
```julia
abstract type Sym end
struct Const <: Sym; v::Float64; end
struct Var <: Sym; name::Symbol; end
struct Add <: Sym; a::Sym; b::Sym; end
struct Mul <: Sym; a::Sym; b::Sym; end
struct Pow <: Sym; base::Sym; n::Float64; end
struct Sin <: Sym; arg::Sym; end
struct Cos <: Sym; arg::Sym; end
struct Exp <: Sym; arg::Sym; end
struct Log <: Sym; arg::Sym; end

# ---- building expressions with ordinary syntax ----
Base.:+(a::Sym, b::Sym) = Add(a, b)
Base.:+(a::Sym, b::Real) = Add(a, Const(b))
Base.:+(a::Real, b::Sym) = Add(Const(a), b)
Base.:*(a::Sym, b::Sym) = Mul(a, b)
Base.:*(a::Sym, b::Real) = Mul(a, Const(b))
Base.:*(a::Real, b::Sym) = Mul(Const(a), b)
Base.:-(a::Sym) = Mul(Const(-1), a)
Base.:-(a::Sym, b::Sym) = Add(a, -b)
Base.:-(a::Sym, b::Real) = Add(a, Const(-b))
Base.:-(a::Real, b::Sym) = Add(Const(a), -b)
Base.:^(a::Sym, n::Real) = Pow(a, n)
Base.:/(a::Sym, b::Sym) = Mul(a, Pow(b, -1))
Base.:/(a::Real, b::Sym) = Mul(Const(a), Pow(b, -1))
Base.sin(a::Sym) = Sin(a); Base.cos(a::Sym) = Cos(a)
Base.exp(a::Sym) = Exp(a); Base.log(a::Sym) = Log(a)

# ---- evaluation ----
evaluate(c::Const, env) = c.v
evaluate(x::Var, env) = env[x.name]
evaluate(e::Add, env) = evaluate(e.a, env) + evaluate(e.b, env)
evaluate(e::Mul, env) = evaluate(e.a, env) * evaluate(e.b, env)
evaluate(e::Pow, env) = evaluate(e.base, env)^e.n
evaluate(e::Sin, env) = sin(evaluate(e.arg, env))
evaluate(e::Cos, env) = cos(evaluate(e.arg, env))
evaluate(e::Exp, env) = exp(evaluate(e.arg, env))
evaluate(e::Log, env) = log(evaluate(e.arg, env))

# ---- differentiation ----
derivative(::Const, v) = Const(0)
derivative(x::Var, v) = Const(x.name == v.name ? 1 : 0)
derivative(e::Add, v) = derivative(e.a, v) + derivative(e.b, v)
derivative(e::Mul, v) = derivative(e.a, v) * e.b + e.a * derivative(e.b, v)    # product rule
derivative(e::Pow, v) = e.n * e.base^(e.n - 1) * derivative(e.base, v)         # power + chain rule
derivative(e::Sin, v) = cos(e.arg) * derivative(e.arg, v)
derivative(e::Cos, v) = -sin(e.arg) * derivative(e.arg, v)
derivative(e::Exp, v) = e * derivative(e.arg, v)
derivative(e::Log, v) = derivative(e.arg, v) / e.arg

# ---- simplification: rules are methods on (operation, operand types) ----
simplify(e::Union{Const,Var}) = e
simplify(e::Add) = simp_add(simplify(e.a), simplify(e.b))
simplify(e::Mul) = simp_mul(simplify(e.a), simplify(e.b))
simplify(e::Pow) = simp_pow(simplify(e.base), e.n)
simplify(e::T) where {T<:Union{Sin,Cos,Exp,Log}} = simp_fun(T, simplify(e.arg))

simp_add(a::Const, b::Const) = Const(a.v + b.v)                  # constant folding
simp_add(a::Const, b::Sym) = a.v == 0 ? b : Add(a, b)
simp_add(a::Sym, b::Const) = simp_add(b, a)                       # constants to the front
simp_add(a::Sym, b::Sym) = a == b ? simp_mul(Const(2), a) : Add(a, b)

simp_mul(a::Const, b::Const) = Const(a.v * b.v)
simp_mul(a::Const, b::Sym) = a.v == 0 ? Const(0) : a.v == 1 ? b : Mul(a, b)
simp_mul(a::Sym, b::Const) = simp_mul(b, a)
simp_mul(a::Const, b::Mul) = b.a isa Const ? simp_mul(Const(a.v * b.a.v), b.b) : (a.v == 0 ? Const(0) : a.v == 1 ? b : Mul(a, b))
simp_mul(a::Sym, b::Sym) = a == b ? Pow(a, 2) : Mul(a, b)

simp_pow(b::Const, n) = Const(b.v^n)
simp_pow(b::Sym, n) = n == 0 ? Const(1) : n == 1 ? b : Pow(b, n)

simp_fun(::Type{T}, a::Const) where {T} = Const(evaluate(T(a), Dict{Symbol,Float64}()))
simp_fun(::Type{T}, a::Sym) where {T} = T(a)

function fixpoint_simplify(e; maxiter=20)
    for _ in 1:maxiter
        s = simplify(e)
        s == e && return s
        e = s
    end
    return e
end

# ---- printing with minimal parentheses ----
prec(::Add) = 1; prec(::Mul) = 2; prec(::Pow) = 3; prec(::Sym) = 4
paren(e, p) = prec(e) < p ? "(" * string(e) * ")" : string(e)
fmt(v::Float64) = isinteger(v) ? string(Int(v)) : string(v)
Base.show(io::IO, c::Const) = print(io, fmt(c.v))
Base.show(io::IO, x::Var) = print(io, x.name)
Base.show(io::IO, e::Add) = e.b isa Mul && e.b.a == Const(-1) ?
    print(io, e.a, " - ", paren(e.b.b, 2)) : print(io, e.a, " + ", e.b)
Base.show(io::IO, e::Mul) = e.a == Const(-1) ? print(io, "-", paren(e.b, 3)) :
    print(io, paren(e.a, 2), e.a isa Const && !(e.b isa Const) ? "" : "*", paren(e.b, 2))
Base.show(io::IO, e::Pow) = print(io, paren(e.base, 4), "^", fmt(e.n))
for (T, name) in ((Sin, "sin"), (Cos, "cos"), (Exp, "exp"), (Log, "log"))
    @eval Base.show(io::IO, e::$T) = print(io, $name, "(", e.arg, ")")
end

# Structural equality for the simplifier (a == b): all node types are immutable, so the default works.

x = Var(:x)
y = Var(:y)
exprs = [3x^2 + sin(x), x * exp(2x), log(x^2 + 1), sin(x) * cos(x), x^3 * y + y^2, 1 / x]
for f in exprs
    df = fixpoint_simplify(derivative(f, x))
    env = Dict(:x => 0.7, :y => -1.3)
    h = 1e-6
    fd = (evaluate(f, Dict(:x => 0.7 + h, :y => -1.3)) - evaluate(f, Dict(:x => 0.7 - h, :y => -1.3))) / 2h
    println(rpad(string(f), 22), "d/dx = ", rpad(string(df), 40),
            "  check: ", abs(evaluate(df, env) - fd) < 1e-6 ? "✓" : "✗ $(evaluate(df, env)) vs $fd")
end
println("∂/∂y of x^3*y + y^2 = ", fixpoint_simplify(derivative(x^3 * y + y^2, y)))
```

**Data.** Each node type is a small immutable struct; `Sym` is the abstract type of all expressions. Fields typed as the abstract `Sym` make each tree node hold references to its children (fine here: the tree is small and the code is not performance-critical).

**Natural syntax.** Methods of `+`, `*`, `-`, `/`, `^`, `sin`, … for `Sym` arguments build tree nodes instead of computing numbers, wrapping plain numbers in `Const`, so `3x^2 + sin(x)` builds `Add(Mul(Const(3), Pow(x, 2)), Sin(x))`. Each operator gets three methods, `(Sym, Sym)`, `(Sym, Real)` and `(Real, Sym)`, rather than one method for `(Union{Sym,Real}, Union{Sym,Real})`: that single method would also cover `(Real, Real)`, which is type piracy on `+` for numbers and creates ambiguities with Base's own methods. Every method we add has at least one `Sym` argument. Likewise `Base.sin(a::Sym)` doesn't affect `sin` for numbers: it is one more method.

**Evaluation and differentiation** are each one method per node type, mirroring the textbook rules: the product rule in `derivative(::Mul)`, the power and chain rules in `derivative(::Pow)`, and the chain rule for each function. Each rule is short because the right-hand sides reuse the operator methods.

**Simplification by dispatch.** `simplify` first simplifies the children (bottom-up), then calls a rule function whose methods are chosen by the *types of the simplified operands*: two constants fold into one (`simp_add(::Const, ::Const)`), a constant and an expression check for the identities 0 + e and 1·e, `simp_mul(::Const, ::Mul)` merges nested constant factors (3·(2·x) → 6·x), and equal operands combine (x + x → 2x, x·x → x²). Function applications of constants are evaluated. `fixpoint_simplify` repeats until nothing changes. This is how real computer-algebra systems written in Julia (Symbolics.jl) organise their rules, with far more of them.

**Printing.** `prec` gives each node type a precedence, and `paren` adds parentheses only when a child binds less tightly than its parent; a few special cases print `x - y` and `-x` and write `3x` instead of `3*x`. The `for … @eval` loop defines four `show` methods from a template (metaprogramming, Module 17).

**Verification.** Each derivative is evaluated at a point and compared with a centred finite difference (f(x+h) − f(x−h))/2h, the standard way to test derivative code, which Module 23 uses again for automatic differentiation.
:::
