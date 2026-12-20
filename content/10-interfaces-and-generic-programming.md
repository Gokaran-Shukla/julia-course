---
title: Interfaces and Generic Programming
part: Part II · The Julia Way
focus: ★★★ Core
time: 9 h
summary: Informal interfaces and duck typing; the iteration interface (iterate, length, eltype, IteratorSize) and making your own types work with for-loops, collect, sum, zip and generators; the indexing interface (getindex, setindex!, firstindex, lastindex); the AbstractArray interface (size, getindex, IndexStyle) and everything a new array type gets for free (printing, broadcasting, reductions, linear algebra); other common interfaces (show, ==/hash, isless, copy, callable objects); traits and the Holy-traits pattern; when to subtype an abstract type and when to rely on duck typing. Project: a symmetric tridiagonal matrix type with an O(n) solver, used for the 1-D Poisson equation.
---

Module 9 showed that a generic function such as `sum` works for any type that provides the methods it uses (`+`, `zero`, iteration). Julia formalises this idea as **interfaces**: documented sets of methods that, once implemented for your type, make it work with a large body of existing code. There are no `interface` declarations in the language; an interface is a convention, and **duck typing** ("if it iterates like a collection, it is one") does the rest. This module covers the interfaces you will implement most often, and the **traits** pattern used to make generic code choose fast paths.

## 10.1 The iteration interface

Anything that can be used in a `for` loop implements one function, `iterate`:

- `iterate(x)` returns `(first_element, state)` or `nothing` if `x` is empty;
- `iterate(x, state)` returns `(next_element, next_state)` or `nothing` when done.

A `for` loop is just syntax for calling it:

```julia norun
for item in x            # is lowered to:
    body                  #     next = iterate(x)
end                       #     while next !== nothing
                          #         (item, state) = next
                          #         body
                          #         next = iterate(x, state)
                          #     end
```

Here is an iterator over the Fibonacci numbers below a limit:

```julia
struct Fibs
    limit::Int
end

Base.iterate(f::Fibs) = f.limit < 1 ? nothing : (1, (1, 1))        # first element, state = (current, next)
function Base.iterate(f::Fibs, state)
    a, b = state
    b > f.limit && return nothing
    return (b, (b, a + b))
end
Base.IteratorSize(::Type{Fibs}) = Base.SizeUnknown()   # length not known in advance
Base.eltype(::Type{Fibs}) = Int

for x in Fibs(50)
    print(x, " ")
end
println()
println(collect(Fibs(100)))
println(sum(Fibs(4_000_000)), " ", count(iseven, Fibs(1000)), " ", maximum(Fibs(10^6)))
println([x^2 for x in Fibs(20)], " ", first(Fibs(1000), 5))
for (i, f) in zip(1:3, Fibs(10^9))
    print("F", i, "=", f, " ")
end
println()
```

Two methods turned `Fibs` into a first-class collection: `collect`, `sum`, `count`, `maximum`, comprehensions, `zip`, `first(itr, n)` and everything else built on iteration now work with it. The optional traits `IteratorSize` and `eltype` tell generic code how to allocate results: `SizeUnknown()` makes `collect` grow its array as it goes, while `HasLength()` (the default) requires a `length` method and lets `collect` allocate the exact size up front.

The state can be anything you like (here a tuple of the last two numbers); the iterator object itself is immutable and can be iterated any number of times, even simultaneously by nested loops, because all progress is kept in the state.

## 10.2 The indexing interface

Square-bracket syntax is also just function calls: `x[i]` is `getindex(x, i)`, `x[i] = v` is `setindex!(x, v, i)`, and `end` inside brackets becomes `lastindex(x)`:

```julia
struct Polyline
    xs::Vector{Float64}
    ys::Vector{Float64}
end
Base.getindex(p::Polyline, i::Int) = (p.xs[i], p.ys[i])         # p[i] is the i-th vertex
Base.firstindex(p::Polyline) = 1
Base.lastindex(p::Polyline) = length(p.xs)
Base.length(p::Polyline) = length(p.xs)
Base.iterate(p::Polyline, i=1) = i > length(p) ? nothing : (p[i], i + 1)   # a default state

p = Polyline([0, 3, 3, 0], [0, 0, 4, 4])
println(p[2], " ", p[end], " ", p[begin])
perimeter(p) = sum(hypot(p[i+1][1] - p[i][1], p[i+1][2] - p[i][2]) for i in 1:length(p)-1)
println(perimeter(p), "  ", collect(p))
```

`Base.iterate(p::Polyline, i=1)` uses a **default argument** for the state, defining both `iterate(p)` and `iterate(p, i)` in one method: a common idiom for index-based iteration.

:::quiz single
A type defines only `Base.iterate(x::T)` and `Base.iterate(x::T, state)`. Which of these will fail?
- [ ] `for v in x … end`
- [ ] `sum(x)`
- [x] `collect(x)`, unless `length` is defined or `IteratorSize` says the size is unknown
- [ ] `[f(v) for v in x]` always works but `map(f, x)` never does
> The default `IteratorSize` is `HasLength()`, which promises a `length` method; `collect` calls it to allocate the result and fails with a `MethodError` if it is missing. Either define `Base.length`, or declare `Base.IteratorSize(::Type{T}) = Base.SizeUnknown()`. `for` loops and reductions such as `sum` only need `iterate`.
:::

## 10.3 The AbstractArray interface

The most powerful interface in Julia is `AbstractArray`. A new array type needs to subtype `AbstractArray{T,N}` and implement only **`size`** and **`getindex`** (plus `setindex!` if it is mutable); everything else (printing, iteration, broadcasting, reductions, slicing, comparison, `*` with other arrays, many linear-algebra functions) then works automatically, through generic fallbacks written in terms of those methods.

```julia
"A matrix whose entries depend only on i - j (constant along diagonals)."
struct Toeplitz{T} <: AbstractMatrix{T}
    c::Vector{T}        # first column: entries for i - j = 0, 1, 2, …
    r::Vector{T}        # first row:    entries for j - i = 0, 1, 2, … (r[1] == c[1])
end
Base.size(A::Toeplitz) = (length(A.c), length(A.r))
Base.getindex(A::Toeplitz, i::Int, j::Int) = i >= j ? A.c[i-j+1] : A.r[j-i+1]

A = Toeplitz([4.0, 1.0, 0.5, 0.25], [4.0, -1.0, 0.0, 0.0])
display(A)                                       # printing comes for free
println(A[2, 1], " ", A[1, 2], " ", A[3, 3], " ", size(A))
x = [1.0, 2.0, 3.0, 4.0]
println(A * x)                                   # matrix-vector product: generic fallback
println(sum(A), " ", maximum(A), " ", A[2, :], " ", A[:, end])
println((2 .* A)[1, :], " ", typeof(2 .* A))     # broadcasting returns an ordinary Matrix
using LinearAlgebra
println(round(det(A); digits=4), " ", round.(A \ x; digits=4), " ", issymmetric(A))
println(Matrix(A) == collect(A))
```

With nine lines of code, `Toeplitz` stores n + m numbers instead of n·m, yet it prints, multiplies, broadcasts, slices, and even works with `det` and `\` (which convert it to a dense matrix internally). Where a generic fallback is too slow, you add a **specialised method**: for example a fast `*` using the FFT, or, as in this module's project, an O(n) solver for tridiagonal systems. Generic correctness first, specialised speed where it matters: this is the standard Julia workflow.

For arrays whose elements are cheap to reach by a single linear index (like a `Vector` wrapper), also declare `Base.IndexStyle(::Type{<:MyArray}) = IndexLinear()` and implement `getindex(A, i::Int)`; generic code then iterates with one integer instead of Cartesian indices.

| Method | Required? | Purpose |
|---|---|---|
| `size(A)` | yes | dimensions |
| `getindex(A, i::Int...)` | yes | read an element (`IndexCartesian`, N indices) or `getindex(A, i::Int)` with `IndexLinear` |
| `setindex!(A, v, i::Int...)` | if mutable | write an element |
| `IndexStyle(::Type)` | optional | `IndexLinear()` if one integer index is efficient |
| `similar(A, ::Type{S}, dims)` | optional | what kind of array to allocate for results |
| `axes(A)` | optional | for arrays not indexed from 1 |

:::quiz multi
After defining a type `MyVec{T} <: AbstractVector{T}` with only `size` and `getindex`, which operations work? (Select all that apply.)
- [x] `for x in v … end`
- [x] `sum(v)` and `maximum(v)`
- [x] `v .+ 1`
- [ ] `v[2] = 10`
- [x] `v' * v` (the dot product via the adjoint)
> Iteration, reductions, broadcasting and linear-algebra fallbacks are all written against the `AbstractArray` interface, so they only need `size` and `getindex`. Assignment calls `setindex!`, which isn't defined, so `v[2] = 10` throws an error (which is correct for a read-only array type).
:::

## 10.4 Other common interfaces

A few more method families make a type behave like a native one:

```julia
struct Version
    major::Int
    minor::Int
    patch::Int
end
Version(s::AbstractString) = Version(parse.(Int, split(s, '.'))...)

Base.show(io::IO, v::Version) = print(io, "v", v.major, ".", v.minor, ".", v.patch)
Base.isless(a::Version, b::Version) = (a.major, a.minor, a.patch) < (b.major, b.minor, b.patch)

vs = Version.(["1.10.2", "1.9.4", "1.11.0", "0.7.0", "1.10.10"])
println(sort(vs))                                   # sort uses isless
println(maximum(vs), " ", Version("1.9.4") < Version("1.10.0"))   # < falls back to isless
println(Version("2.0.0") in vs, " ", Version("1.9.4") in vs)        # == is structural (immutable)
println(Dict(v => v.major for v in vs)[Version("0.7.0")])          # usable as a dictionary key
```

| You want… | Define |
|---|---|
| nice printing | `Base.show(io::IO, x::T)` (and `show(io, ::MIME"text/plain", x)` for the REPL) |
| sorting, `min`, `max`, `<` | `Base.isless(a::T, b::T)` |
| value equality for a mutable type | `Base.:(==)` **and** `Base.hash(x::T, h::UInt)` |
| `copy(x)` | `Base.copy(x::T)` |
| `length`, `isempty`, `in` | `Base.length`, `Base.isempty`, `Base.in(item, x::T)` |
| calling the object like a function | `(obj::T)(args...) = …` (a **functor**) |
| conversion and mixing with numbers | `Base.convert`, `Base.promote_rule` (Module 9) |

Note how `Version` gets `==` and hashing for free because it is an immutable struct of integers (structural equality), so it works in `in` and as a `Dict` key without extra code; only the ordering had to be defined. String comparison would put "1.10" before "1.9", which is the bug this type avoids.

## 10.5 Traits

Sometimes generic code needs to choose an algorithm based on a **property** of a type rather than on its place in the type hierarchy: "can this array be indexed efficiently by a single integer?", "does this iterator know its length?". Julia's answer is the **trait** pattern (also called *Holy traits*, after Tim Holy): a function maps a type to a trait value, and dispatch on that value selects the implementation.

```julia
abstract type Shape end
struct Square <: Shape; side::Float64; end
struct Disk <: Shape; r::Float64; end
struct Polygon <: Shape; xs::Vector{Float64}; ys::Vector{Float64}; end

# the trait: does a shape have an exact closed-form area?
abstract type AreaStyle end
struct ClosedForm <: AreaStyle end
struct Numerical <: AreaStyle end
AreaStyle(::Type{<:Shape}) = Numerical()           # the default
AreaStyle(::Type{Square}) = ClosedForm()
AreaStyle(::Type{Disk}) = ClosedForm()

# the generic entry point dispatches on the trait of the argument's type
area(s::Shape) = area(AreaStyle(typeof(s)), s)
area(::ClosedForm, s::Square) = s.side^2
area(::ClosedForm, d::Disk) = π * d.r^2
function area(::Numerical, p::Polygon)           # shoelace formula
    n = length(p.xs)
    return abs(sum(p.xs[i] * p.ys[mod1(i + 1, n)] - p.xs[mod1(i + 1, n)] * p.ys[i] for i in 1:n)) / 2
end

for s in (Square(2), Disk(1), Polygon([0, 4, 4, 0], [0, 0, 3, 3]))
    println(rpad(string(nameof(typeof(s))), 8), rpad(string(nameof(typeof(AreaStyle(typeof(s))))), 11), area(s))
end
println(Base.IndexStyle(Vector{Int}), " ", Base.IndexStyle(typeof(view(rand(3, 3), 1:2, 1:2))))
println(Base.IteratorSize(1:10), " ", Base.IteratorSize(Iterators.filter(isodd, 1:10)))
```

Traits are orthogonal to the type hierarchy: a type can have many traits, and new types can declare a trait without changing their supertype. Because `AreaStyle(typeof(s))` is computed from the type alone, the compiler evaluates it during compilation and the extra dispatch costs nothing. Base uses traits for `IndexStyle`, `IteratorSize`, `IteratorEltype`, broadcasting styles and more.

## 10.6 Subtyping or duck typing?

When should a new type subtype an abstract type such as `AbstractVector`, `Number` or your own `Shape`, and when should it just implement the methods?

- **Subtype** when the abstract type comes with an interface and useful fallbacks that you want (`AbstractArray`, `AbstractDict`, `AbstractString`, `Number`, `IO`), or when your own functions dispatch on the abstract type to provide shared behaviour.
- **Rely on duck typing** when you only need a few generic functions to work (iteration for `sum`, `+` and `*` for a generic algorithm). A type can only have one supertype, so don't spend it on a weak relationship.
- **Use traits** for properties that cut across the hierarchy.

In all cases, write your own functions **generically**: annotate arguments with the abstract interface they need (`::AbstractVector`, `::Real`), or not at all, and use `eltype`, `similar`, `zero(T)`, `axes` and `eachindex` instead of assuming `Vector{Float64}` and `1:n`. Generic code is what lets a function written for `Vector{Float64}` run on `Float32` GPU arrays, dual numbers for automatic differentiation, or arrays with units, without modification.

## Exercises

:::exercise A Collatz iterator
Write a type `Collatz` with one field `start::Int` that iterates over the Collatz sequence starting at `start` and ending with 1 (inclusive): `collect(Collatz(6)) == [6, 3, 10, 5, 16, 8, 4, 2, 1]`. Implement `Base.iterate` (both methods), declare the length unknown with `Base.IteratorSize`, set `Base.eltype` to `Int`, and throw an `ArgumentError` from the iteration if `start < 1`.

```julia starter
struct Collatz
    start::Int
end
Base.iterate(c::Collatz) = nothing
```

```julia solution
struct Collatz
    start::Int
end

function Base.iterate(c::Collatz)
    c.start >= 1 || throw(ArgumentError("start must be ≥ 1, got $(c.start)"))
    return (c.start, c.start)          # the element, and the state (the current value)
end

function Base.iterate(c::Collatz, n)
    n == 1 && return nothing
    next = iseven(n) ? n ÷ 2 : 3n + 1
    return (next, next)
end

Base.IteratorSize(::Type{Collatz}) = Base.SizeUnknown()
Base.eltype(::Type{Collatz}) = Int
```

```julia tests
@check_eq collect(Collatz(6)) [6, 3, 10, 5, 16, 8, 4, 2, 1]
@check_eq collect(Collatz(1)) [1]
@check_eq maximum(Collatz(27)) 9232
@check_eq count(_ -> true, Collatz(27)) 112
@check collect(Collatz(7)) isa Vector{Int}
@check_eq sum(Collatz(3)) 3 + 10 + 5 + 16 + 8 + 4 + 2 + 1
@check_eq [x for x in Collatz(4)] [4, 2, 1]
@check_throws ArgumentError collect(Collatz(0))
@check_eq first(Collatz(97), 3) [97, 292, 146]
check_done()
```

**Line by line.** The first `iterate` validates the start and returns the first element together with the state, which is simply the current value of the sequence. The second computes the next value from the state and stops after emitting 1. Because each call returns both the element and the new state, the `Collatz` object itself never changes and can be iterated repeatedly. Declaring `SizeUnknown()` lets `collect` work without a `length` method, and `eltype` makes it produce a `Vector{Int}` rather than a `Vector{Any}`. The sequence from 27 has 112 elements (111 steps plus the start) and climbs to 9232 before falling to 1.
:::

:::exercise A one-hot vector
A **one-hot vector** of length `n` has a single `true` at position `k` and `false` everywhere else; it is used for categorical data and basis vectors. Define `struct OneHot <: AbstractVector{Bool}` with fields `n::Int` and `k::Int` and an inner constructor that checks `1 <= k <= n` (throw `ArgumentError`). Implement only `Base.size` and `Base.getindex(v::OneHot, i::Int)` (with bounds checking: throw `BoundsError(v, i)` for an invalid `i`), then use the generic machinery. Finally write `decode(v::AbstractVector{Bool})` that returns the position of the single `true` using a generic function (`findfirst`).

```julia starter
struct OneHot <: AbstractVector{Bool}
    n::Int
    k::Int
end
Base.size(v::OneHot) = (0,)
Base.getindex(v::OneHot, i::Int) = false
decode(v) = 0
```

```julia solution
struct OneHot <: AbstractVector{Bool}
    n::Int
    k::Int
    function OneHot(n, k)
        1 <= k <= n || throw(ArgumentError("hot index $k is outside 1:$n"))
        return new(n, k)
    end
end
Base.size(v::OneHot) = (v.n,)
function Base.getindex(v::OneHot, i::Int)
    checkbounds(v, i)            # throws BoundsError(v, i) when i is outside 1:n
    return i == v.k
end
decode(v::AbstractVector{Bool}) = findfirst(v)
```

```julia tests
v = OneHot(5, 3)
@check_eq collect(v) [false, false, true, false, false]
@check_eq length(v) 5
@check_eq sum(v) 1
@check_eq decode(v) 3
@check_eq decode(OneHot(1, 1)) 1
@check_eq [10, 20, 30, 40, 50]' * v 30
@check_eq v .+ 1 [1, 1, 2, 1, 1]
@check_eq findall(v) [3]
@check_throws BoundsError v[6]
@check_throws ArgumentError OneHot(3, 4)
@check v == [false, false, true, false, false]
check_done()
```

**Line by line.** `size` returns a one-element tuple for a vector. `getindex` calls `checkbounds(v, i)`, the standard helper that uses `size` (via `axes`) to throw the proper `BoundsError`, and then compares the index with the hot position; no array of booleans is ever stored, so a one-hot vector of length 10⁹ costs 16 bytes. Everything in the tests beyond `size` and `getindex` comes from generic `AbstractArray` code: `collect`, `length`, `sum`, `findfirst`, `findall`, the adjoint-times-vector product (a dot product that picks out the 3rd element), broadcasting (which returns an ordinary `Vector{Int}`) and `==` against a plain vector. `decode` is written for any `AbstractVector{Bool}`, so it works for `OneHot`, `BitVector` and `Vector{Bool}` alike.
:::

## Challenge questions

**1.** Why does Julia's `iterate` return the state explicitly instead of storing the position inside the iterator object (as Python's `__next__` does)?

:::answer Answer
Keeping the state outside the object makes iterators **immutable and re-entrant**: the same iterator can be traversed several times, by nested loops (`for a in x, b in x`), or from several threads, without interference, and iterating doesn't mutate anything, which the compiler can optimise well (states are usually small isbits values kept in registers). Python's design requires a separate iterator object per traversal (`iter(x)` creates one), and exhausted iterators are a common source of bugs. Julia also gets the "rewindable" behaviour for free: start again by calling `iterate(x)`.
:::

**2.** A `Toeplitz` matrix multiplies a vector correctly through the generic fallback, but slowly. Why, and how do you add a fast version without breaking anything else?

:::answer Answer
The generic `*` for an `AbstractMatrix` computes each output element by calling `getindex` n times, which for `Toeplitz` is an O(n²) algorithm with a branch in every element access, and it can't use BLAS. Add a more specific method, `Base.:*(A::Toeplitz, x::AbstractVector)`, implementing a better algorithm (for example embedding the Toeplitz matrix in a circulant one and multiplying with FFTs in O(n log n)). Dispatch picks the specialised method automatically for `Toeplitz` arguments, and every other operation keeps using the generic fallbacks, so nothing else changes.
:::

**3.** What is the difference between dispatching on a trait (`area(AreaStyle(typeof(s)), s)`) and adding an abstract type `ClosedFormShape` to the hierarchy?

:::answer Answer
A type has exactly one supertype, so a hierarchy can express only one classification; a shape might also need classifying as convex or not, as 2-D or 3-D, as mutable or not. Traits are independent functions of the type, so any number of them can coexist, and a type can be given a trait after the fact (even by another package, for its own trait) without changing its definition. The cost is nothing at run time, since the trait function is evaluated at compile time from the type.
:::

## Module project: a tridiagonal matrix type

**Goal.** Symmetric tridiagonal matrices (nonzero only on the main diagonal and the first off-diagonals) appear everywhere in computational physics: finite-difference Laplacians, tight-binding chains, spline interpolation. Implement:

1. `SymTridiag{T} <: AbstractMatrix{T}` storing only the diagonal `d` (length n) and off-diagonal `e` (length n − 1), with an inner constructor checking the lengths;
2. the `AbstractArray` interface (`size`, `getindex`), so that it prints and works with generic code;
3. a specialised O(n) matrix–vector product `*`;
4. a specialised O(n) solver `\` using the **Thomas algorithm** (Gaussian elimination without pivoting for tridiagonal systems);
5. a test: solve the 1-D Poisson problem −u″ = π² sin(πx) on [0, 1] with u(0) = u(1) = 0 on grids of increasing size, compare with the exact solution u = sin(πx), show second-order convergence, and compare the time with a dense solve.

:::answer Full solution with line-by-line explanation
```julia
using LinearAlgebra, Printf

struct SymTridiag{T} <: AbstractMatrix{T}
    d::Vector{T}     # main diagonal, length n
    e::Vector{T}     # off-diagonal, length n - 1
    function SymTridiag(d::Vector{T}, e::Vector{T}) where {T}
        length(e) == length(d) - 1 || throw(DimensionMismatch("need length(e) == length(d) - 1"))
        return new{T}(d, e)
    end
end

Base.size(A::SymTridiag) = (length(A.d), length(A.d))
function Base.getindex(A::SymTridiag{T}, i::Int, j::Int) where {T}
    checkbounds(A, i, j)
    i == j && return A.d[i]
    abs(i - j) == 1 && return A.e[min(i, j)]
    return zero(T)
end

function Base.:*(A::SymTridiag, x::AbstractVector)
    n = size(A, 1)
    length(x) == n || throw(DimensionMismatch("matrix is $n×$n, vector has length $(length(x))"))
    y = similar(x, promote_type(eltype(A), eltype(x)))
    for i in 1:n
        s = A.d[i] * x[i]
        i > 1 && (s += A.e[i-1] * x[i-1])
        i < n && (s += A.e[i] * x[i+1])
        y[i] = s
    end
    return y
end

# Thomas algorithm: forward elimination, then back substitution. O(n), no pivoting
# (safe for diagonally dominant or symmetric positive-definite matrices).
function Base.:\(A::SymTridiag, b::AbstractVector)
    n = size(A, 1)
    T = promote_type(eltype(A), eltype(b))
    c′ = Vector{T}(undef, n)     # modified super-diagonal
    x = Vector{T}(undef, n)      # starts as the modified right-hand side
    c′[1] = n > 1 ? A.e[1] / A.d[1] : zero(T)
    x[1] = b[1] / A.d[1]
    for i in 2:n
        denom = A.d[i] - A.e[i-1] * c′[i-1]
        c′[i] = i < n ? A.e[i] / denom : zero(T)
        x[i] = (b[i] - A.e[i-1] * x[i-1]) / denom
    end
    for i in n-1:-1:1
        x[i] -= c′[i] * x[i+1]
    end
    return x
end

# ---- the interface at work ----
A = SymTridiag([2.0, 2.0, 2.0, 2.0], [-1.0, -1.0, -1.0])
display(A)
println("sum = ", sum(A), ", trace = ", tr(A), ", symmetric: ", issymmetric(A))
b = [1.0, 0.0, 0.0, 1.0]
println("A \\ b = ", A \ b, ",  residual ", norm(A * (A \ b) - b))
println("eigenvalues (generic, via dense): ", round.(eigvals(Matrix(A)); digits=4))

# ---- 1-D Poisson: -u'' = f on (0, 1), u(0) = u(1) = 0 ----
function poisson(n)
    h = 1 / (n + 1)
    x = [i * h for i in 1:n]                       # interior points
    A = SymTridiag(fill(2 / h^2, n), fill(-1 / h^2, n - 1))
    f = π^2 .* sin.(π .* x)
    u = A \ f
    return x, u, A, f
end

println("\n     n        h      max error   ratio")
prev = NaN
for n in (10, 20, 40, 80, 160, 320)
    x, u, _, _ = poisson(n)
    err = maximum(abs.(u .- sin.(π .* x)))
    @printf("%6d  %9.5f  %11.3e  %6.2f\n", n, 1 / (n + 1), err, prev / err)
    global prev = err
end

n = 600
x, u, A, f = poisson(n)
dense = Matrix(A)
A \ f; dense \ f                                    # compile both
t_tri = @elapsed u1 = A \ f
t_dense = @elapsed u2 = dense \ f
@printf("\nn = %d:  tridiagonal solve %.3f ms,  dense LU solve %.1f ms,  same answer: %s\n",
        n, 1000t_tri, 1000t_dense, u1 ≈ u2)
@printf("storage: %d numbers instead of %d\n", length(A.d) + length(A.e), n^2)
```

**The type.** `SymTridiag{T}` stores 2n − 1 numbers. Its inner constructor is parametric (`where {T}` and `new{T}`), and checks the lengths once, so every other method can trust them. `getindex` returns the right diagonal entry or `zero(T)`; with `size` that is the entire `AbstractArray` interface, and printing, `sum`, `tr`, `issymmetric`, `Matrix(A)` and `eigvals` (via the dense conversion) work immediately.

**Fast specialisations.** The generic `A * x` would make n² calls to `getindex`; the specialised method uses only the three nonzero diagonals, O(n). `similar(x, promote_type(…))` allocates the result with the right element type, so the method also works with `Float32`, complex or dual-number inputs. The `\` method implements the **Thomas algorithm**: forward elimination removes the sub-diagonal row by row, storing the modified super-diagonal `c′` and right-hand side, then back substitution produces the solution, all in O(n) time and memory. (The names `c′` and `\` illustrate that Unicode identifiers and operator methods are ordinary Julia.) Without pivoting it is safe for diagonally dominant or symmetric positive-definite systems such as this one.

**Physics and numerical analysis.** The second-difference operator (−u_{i−1} + 2u_i − u_{i+1})/h² approximates −u″ with error O(h²). With f = π² sin(πx) the exact solution is sin(πx), and the table shows the maximum error dropping by a factor of about 4 each time h is halved: second-order convergence, the signature of a correct implementation.

**Speed.** For n = 600 the tridiagonal solve takes microseconds, while the dense LU factorisation of the 600 × 600 matrix does about (2/3)n³ ≈ 1.4 × 10⁸ floating-point operations, even with optimised LAPACK, and stores 360 000 numbers instead of 1199. The gap grows like n²: at n = 10⁵ (a modest 1-D grid) the dense matrix would need 80 GB. The standard library's `LinearAlgebra.SymTridiagonal` type is this same idea, used by the eigenvalue solvers in Module 19.
:::
