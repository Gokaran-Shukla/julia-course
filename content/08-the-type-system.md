---
title: The Type System
part: Part II · The Julia Way
focus: ★★★ Core
time: 10 h
summary: Types as values (DataType, Type{T}); the type graph, isa and <:; declaring abstract types and building hierarchies, and why Julia has no inheritance of fields; parametric types (Point{T}), constraints (T<:Real) and parameter inference; invariance (Vector{Int} is not a Vector{Real}) and how to write Vector{<:Real}; UnionAll types and where clauses; parametric methods and diagonal dispatch; tuple and NamedTuple types, NTuple and Vararg; Union types, Nothing and the Union{T,Nothing} pattern, missing values and three-valued logic; type aliases; the bottom type Union{}. Project: a units-of-measurement system where dimensions are type parameters and dimensional mistakes become method errors.
---

Every value in Julia has a concrete type, and types themselves form a rich graph that the language uses to choose which method of a function runs (Module 9) and to compile specialised code (Module 14). Julia's type system is **dynamic** (types are checked when the program runs, and variables don't have fixed types) but **expressive**: you can describe "a vector of any real numbers", "two arguments of the same type" or "an integer or nothing" precisely, and the compiler uses these descriptions to generate fast code. This module is the vocabulary for the rest of the course.

## 8.1 Types are values

Types are ordinary values that you can inspect, compare, store and pass to functions:

```julia
T = typeof(1.5)
println(T, "  ", typeof(T), "  ", T === Float64)
println(supertype(Float64), " → ", supertype(AbstractFloat), " → ", supertype(Real), " → ", supertype(Number))
println(1.5 isa Float64, " ", 1.5 isa Real, " ", 1.5 isa Integer)   # isa: is this value of that type?
println(Float64 <: Real, " ", Int <: Real, " ", String <: Real)       # <: : is this a subtype?
println(Any, " is the top: ", Float64 <: Any, " ", Vector <: Any)
println(Union{}, " is the bottom: ", Union{} <: Int, " ", Union{} <: String)
println(isabstracttype(Real), " ", isconcretetype(Float64), " ", isconcretetype(Vector))
zero_of(T) = zero(T)                    # functions can take types as arguments
println(zero_of(Float32), " ", zero_of(Int8), " ", zero_of(Rational{Int}))
```

- **`isa`** asks about a value, **`<:`** about two types. `x isa T` is the same as `typeof(x) <: T`.
- **`Any`** is the top of the graph: every type is a subtype of it. **`Union{}`** is the bottom: the type with no values, a subtype of everything (it is the inferred type of an expression that always throws).
- Only **concrete** types (`Float64`, `Vector{Int}`, `String`) have values. **Abstract** types (`Real`, `AbstractVector`, `Any`) exist to organise concrete types into families. In Julia, concrete types are always leaves: you cannot subtype `Float64`.

## 8.2 Abstract types and hierarchies

You declare your own abstract types with `abstract type`, and place structs under them with `<:`:

```julia
abstract type Shape end
abstract type Polygon <: Shape end

struct Circle <: Shape
    r::Float64
end
struct Rectangle <: Polygon
    w::Float64
    h::Float64
end
struct Triangle <: Polygon
    a::Float64
    b::Float64
    c::Float64
end

area(c::Circle) = π * c.r^2
area(r::Rectangle) = r.w * r.h
function area(t::Triangle)                       # Heron's formula
    s = (t.a + t.b + t.c) / 2
    return sqrt(s * (s - t.a) * (s - t.b) * (s - t.c))
end
describe(s::Shape) = "a $(nameof(typeof(s))) with area $(round(area(s); digits=3))"
nsides(::Polygon) = "some sides"                 # default for any polygon
nsides(::Triangle) = 3                           # more specific: wins for triangles

shapes = Shape[Circle(1), Rectangle(2, 3), Triangle(3, 4, 5)]
for s in shapes
    println(describe(s), ";  polygon? ", s isa Polygon, ";  sides: ", s isa Polygon ? nsides(s) : "none")
end
println(sum(area, shapes))
```

An abstract type is a **name for a family**: functions written for `Shape` (`describe`) work for every shape, and functions written for a specific type (`area(::Circle)`) provide the specific behaviour. When several methods apply, Julia picks the **most specific** one: `nsides(::Triangle)` beats `nsides(::Polygon)`.

What abstract types do **not** have is fields. There is no inheritance of data: `Circle` and `Rectangle` share nothing but their supertype. If several types need the same fields, put those fields in a separate struct and include it in each (**composition**), or write accessor functions that each type implements. This sounds limiting if you come from C++ or Java, but it avoids the fragile base class problem and, combined with multiple dispatch, turns out to be more flexible (Module 10).

:::flow The shape hierarchy: abstract types (rounded) organise the concrete structs at the leaves
Shape -> Polygon -> Rectangle
Polygon -> Triangle
Shape -> Circle
:::

## 8.3 Parametric types

A **parametric type** takes types (or other values) as parameters. You have already used many: `Vector{Float64}`, `Dict{String,Int}`, `Complex{Int}`, `Rational{Int64}`. You can define your own:

```julia
struct Point{T}
    x::T
    y::T
end

p = Point(1.0, 2.0)              # T inferred as Float64
q = Point(1, 2)                  # T = Int64
r = Point{Float32}(1, 2)         # T given explicitly; the arguments are converted
println(typeof(p), " ", typeof(q), " ", typeof(r))
println(Point{Float64} <: Point, " ", isconcretetype(Point{Float64}), " ", isconcretetype(Point))
norm2(p::Point) = sqrt(p.x^2 + p.y^2)
println(norm2(p), " ", norm2(q), " ", norm2(Point(3//1, 4//1)))
println(isbitstype(Point{Float64}), " ", sizeof(Point{Float64}), " ", sizeof(Point{Int8}))
```

`Point` by itself is not a concrete type; it is the set of all `Point{T}`. Each `Point{T}` is a separate concrete type with fields of type `T`, so `Point{Float64}` is as compact and fast as a hand-written `struct Point64; x::Float64; y::Float64; end`, and `Point{Int8}` takes two bytes. This is how one definition serves every number type without sacrificing performance.

`Point(1, 2.5)` fails because no single `T` fits both arguments (the default constructor requires both fields to have the same `T`):

```julia error
struct Point{T}
    x::T
    y::T
end
Point(1, 2.5)
```

Add an outer constructor that promotes, `Point(x, y) = Point(promote(x, y)...)`, to make such calls work, or constrain the parameter so only sensible types are allowed:

```julia
struct Vec2{T<:Real}             # T must be a subtype of Real
    x::T
    y::T
end
Vec2(x::Real, y::Real) = Vec2(promote(x, y)...)
println(Vec2(1, 2.5), " ", typeof(Vec2(1, 2.5)))
println(Vec2(1//2, 3), " ", typeof(Vec2(1//2, 3)))
```

```julia error
struct Vec2{T<:Real}
    x::T
    y::T
end
Vec2("a", "b")                   # String is not <: Real
```

Parameters don't have to be types: integers, symbols, tuples and other plain values are allowed too. `Array{T,N}` has the element type and the number of dimensions as parameters; `NTuple{3,Float64}` is a tuple of exactly three floats. Module 9 uses value parameters for dispatch, and the project of this module puts physical dimensions in a type parameter.

### Invariance: Vector{Int} is not a Vector{Real}

This is the single most surprising rule of the type system. Even though `Int <: Real`, a `Vector{Int}` is **not** a `Vector{Real}`:

```julia
println(Int <: Real)
println(Vector{Int} <: Vector{Real})          # false: parametric types are invariant
println(Vector{Int} <: Vector{<:Real})        # true: "a vector of some subtype of Real"
println(Vector{Int} <: AbstractVector{<:Real})
v = Real[1, 2.5, 3//4]                        # a genuine Vector{Real}: may hold mixed reals
println(typeof(v), " ", typeof.(v))
```

The reason is the memory layout. A `Vector{Real}` is a container that can hold *any* real numbers mixed together, so it stores pointers to boxed values; a `Vector{Int}` stores the integers themselves, and you can't put a `Float64` into it. They are different kinds of objects, and neither can stand in for the other. So **don't write `f(v::Vector{Real})`**: that method would accept only actual `Vector{Real}` objects, which almost nobody has. Write one of:

```julia
mean1(v::Vector{<:Real}) = sum(v) / length(v)                    # any Vector whose element type is <: Real
mean2(v::AbstractVector{T}) where {T<:Real} = sum(v) / length(v) # the same, naming the parameter
mean3(v) = sum(v) / length(v)                                    # no annotation at all: duck typing
println(mean1([1, 2, 3]), " ", mean2(1:4), " ", mean3((2.0, 4.0)))
```

`Vector{<:Real}` is shorthand for `Vector{T} where T<:Real`, a **UnionAll** type: the union of `Vector{T}` over all `T` satisfying the constraint. Tuples are the one exception to invariance: they are **covariant**, so `Tuple{Int,Float64} <: Tuple{Real,Real}` is true, because tuples are immutable and their layout is chosen per value.

:::quiz multi
Which of these are `true`? (Select all that apply.)
- [ ] `Vector{Float64} <: Vector{Real}`
- [x] `Vector{Float64} <: Vector{<:Real}`
- [x] `Vector{Float64} <: AbstractArray{Float64,1}`
- [x] `Tuple{Int,String} <: Tuple{Integer,AbstractString}`
- [ ] `Point{Int} <: Point{Real}` for `struct Point{T}; x::T; end`
> Parametric types are **invariant**: `Vector{Float64}` and `Vector{Real}` are unrelated, as are `Point{Int}` and `Point{Real}`. The UnionAll `Vector{<:Real}` contains every `Vector{T}` with `T <: Real`. `Vector{Float64}` is `Array{Float64,1}`, which is a subtype of `AbstractArray{Float64,1}`. Tuple types are covariant in their parameters.
:::

## 8.4 Parametric methods

Methods can have type parameters too, introduced with `where`. They let a method talk about the types of its arguments:

```julia
first_type(v::AbstractVector{T}) where {T} = T              # extract a parameter
println(first_type([1, 2]), " ", first_type(["a"]), " ", first_type(1.0:2.0))

same_type(a::T, b::T) where {T} = "both are $T"             # "diagonal" dispatch: one T for both
same_type(a, b) = "different types: $(typeof(a)) and $(typeof(b))"
println(same_type(1, 2), " | ", same_type(1, 2.0), " | ", same_type("x", "y"))

function fill_with(::Type{T}, n) where {T<:Number}          # a type as an argument
    return [one(T) * k for k in 1:n]
end
println(fill_with(Float32, 3), " ", fill_with(Rational{Int}, 2), " ", fill_with(ComplexF64, 2))

widen_sum(v::AbstractVector{T}) where {T<:Integer} = sum(widen, v)   # sum in a wider type
println(widen_sum(Int8[100, 100, 100]), " vs ", reduce(+, Int8[100, 100, 100]), " (Int8 arithmetic wraps around)")
```

- `where {T}` introduces `T`, which the method can use in its body: here `first_type` returns it.
- In `same_type(a::T, b::T) where {T}`, both arguments must have **the same** type. This "diagonal" pattern is how you require matching types without listing every combination.
- `::Type{T}` matches the type object `T` itself, so `fill_with(Float32, 3)` dispatches with `T = Float32`. This is how functions like `zero(Float64)`, `parse(Int, s)` and `zeros(Float32, n)` work.

## 8.5 Tuple and NamedTuple types

Tuple types list the types of their elements, and a few constructors describe families of them:

```julia
t = (1, 2.0, "three")
println(typeof(t))
println(typeof((1.0, 2.0, 3.0)), " == NTuple{3,Float64}: ", typeof((1.0, 2.0, 3.0)) == NTuple{3,Float64})
println((1, 2, 3) isa Tuple{Vararg{Int}})          # any number of Ints
println((1, "a") isa Tuple{Integer,Any})
nt = (name = "Fe", Z = 26)
println(typeof(nt))
println(nt isa NamedTuple{(:name, :Z)})
sumall(xs::Vararg{Real}) = sum(xs)                 # same as sumall(xs::Real...)
println(sumall(1, 2.5, 3//2))
```

`NTuple{N,T}` (a tuple of `N` values of type `T`) is the standard way to store small fixed-size vectors, such as 3-D coordinates, in a struct field. `Vararg{T}` is what `xs::T...` means in a method signature.

## 8.6 Union types, nothing and missing

A **Union** type means "one of these types". Its most common use is a value that may be absent:

```julia
function find_index(v, x)::Union{Int,Nothing}      # the return type is documented and enforced
    for (i, y) in enumerate(v)
        y == x && return i
    end
    return nothing
end
println(find_index([3, 5, 7], 5), " ", find_index([3, 5, 7], 4))
println(typeof(nothing), " ", Nothing <: Union{Int,Nothing}, " ", 5 isa Union{Int,Nothing})
i = find_index([3, 5, 7], 4)
println(i === nothing ? "not found" : "found at $i")
println(something(find_index([1], 9), 0))          # the first argument that isn't nothing
const MaybeFloat = Union{Float64,Nothing}          # a type alias
println(MaybeFloat)
```

`nothing` (the only value of type `Nothing`) means "no value here": a function that has nothing to return, a search that found nothing, an optional argument that wasn't given. Test for it with `x === nothing` or `isnothing(x)`. Julia's compiler handles small unions such as `Union{Int,Nothing}` efficiently: the value is stored inline with a type tag, and code that branches on `=== nothing` compiles to a simple check.

**`missing`** is different: it represents a **missing data value**, like `NA` in R or `NULL` in SQL. It *propagates* through arithmetic, and comparisons with it give `missing`:

```julia
using Statistics
temps = [21.5, missing, 23.0, 22.1, missing]
println(typeof(temps))
println(sum(temps), " ", ismissing(temps[2]))
println(sum(skipmissing(temps)), " ", mean(skipmissing(temps)))
println(missing + 1, " ", missing > 3, " ", missing == missing)
println(true || missing, " ", false || missing, " ", false && missing)   # three-valued logic
println(coalesce.(temps, NaN))                    # replace missing by a default
println(count(ismissing, temps), " missing of ", length(temps))
```

```julia error
x = missing
if x > 3                     # the condition is missing, not true or false
    println("big")
end
```

Use **`nothing`** for "there is no value" in program logic, and **`missing`** for "there is a value in the real world, but we don't know it" in data. Three-valued logic gives `missing` only when the answer genuinely depends on the unknown value: `true || missing` is `true` whatever the missing value is, but `false || missing` is unknown.

:::quiz single
What does `sum([1, missing, 3])` return, and why?
- [ ] `4`, because `missing` values are skipped
- [x] `missing`, because any arithmetic with `missing` is `missing`
- [ ] `nothing`
- [ ] it throws a `MethodError`
> `missing` propagates: 1 + missing is missing, so the sum is missing. This is deliberate, so that missing data can't silently bias a result. Use `sum(skipmissing(v))` to ignore missing values explicitly, or `coalesce.(v, 0)` to replace them.
:::

## 8.7 Type annotations, declarations and aliases

Type annotations appear in three places, with different meanings:

```julia
# 1. In method signatures: which arguments this method accepts (dispatch, Module 9)
double(x::Number) = 2x

# 2. On a variable inside a function: a declaration; every assignment converts to that type
function accumulate_floats(v)
    total::Float64 = 0              # 0 is converted to 0.0, and total stays a Float64
    for x in v
        total += x
    end
    return total
end

# 3. On an expression: an assertion, checked at run time
f(x) = (x * 2)::Int

println(double(3), " ", double(1.5), " ", accumulate_floats([1, 2, 3]))
println(f(4))
const Coord = NTuple{3,Float64}    # 4. an alias: just another name for a type
dist(a::Coord, b::Coord) = sqrt(sum((a .- b) .^ 2))
println(dist((0.0, 0.0, 0.0), (1.0, 2.0, 2.0)))
```

```julia error
f(x) = (x * 2)::Int
println(f(1.5))                     # 3.0 is not an Int: TypeError
```

Annotations on method arguments are for **dispatch and documentation**, not speed: Julia specialises every function on the actual argument types anyway, so `f(x) = 2x` is exactly as fast as `f(x::Float64) = 2x` when called with a `Float64`. Over-annotating (`f(x::Float64)`) only stops the function working for `Float32`, `Int`, dual numbers or intervals. Annotate arguments to say what a method is *for*, as generally as is correct (`::Real`, `::AbstractVector`, `::AbstractString`).

## Exercises

:::exercise A parametric polynomial type
Define `struct Polynomial{T<:Number}` with a single field `coeffs::Vector{T}` holding the coefficients in increasing order of degree (`[1, 0, 3]` is 1 + 3x²). Then:

- make polynomials **callable**: define `(p::Polynomial)(x)` to evaluate p at `x` with **Horner's method**; it must work for any number type `x` (integers, floats, rationals, complex numbers);
- write `degree(p)` (the index of the highest nonzero coefficient minus one; the zero polynomial has degree 0) and `derivative(p)`, which returns a `Polynomial` with the **same** coefficient type `T`;
- add an outer constructor `Polynomial(coeffs...)` so that `Polynomial(1, 0, 3)` works.

```julia starter
struct Polynomial{T<:Number}
    coeffs::Vector{T}
end
(p::Polynomial)(x) = 0
degree(p::Polynomial) = 0
derivative(p::Polynomial) = p
```

```julia solution
struct Polynomial{T<:Number}
    coeffs::Vector{T}
end
Polynomial(cs::Number...) = Polynomial(collect(promote(cs...)))

function (p::Polynomial)(x)
    result = zero(promote_type(eltype(p.coeffs), typeof(x)))
    for c in reverse(p.coeffs)        # Horner: (((c_n x + c_{n-1}) x + …) x + c_0
        result = result * x + c
    end
    return result
end

function degree(p::Polynomial)
    k = findlast(!iszero, p.coeffs)
    return k === nothing ? 0 : k - 1
end

function derivative(p::Polynomial{T}) where {T}
    n = length(p.coeffs)
    n <= 1 && return Polynomial(T[zero(T)])
    return Polynomial(T[(k - 1) * p.coeffs[k] for k in 2:n])
end
```

```julia tests
p = Polynomial([1, 0, 3])
@check_eq p(2) 13
@check_eq p(0.5) 1.75
@check_eq p(1//3) 4//3
@check_eq p(im) (-2 + 0im)
@check_eq degree(p) 2
@check_eq degree(Polynomial([5, 0, 0])) 0
@check_eq derivative(p).coeffs [0, 6]
@check derivative(p) isa Polynomial{Int}
@check derivative(Polynomial([2.5])) isa Polynomial{Float64}
q = Polynomial(1, 2.5, -1)
@check q isa Polynomial{Float64}
@check_close q(2.0) 2.0
@check_eq derivative(derivative(Polynomial(1, 1, 1, 1))).coeffs [2, 6]
check_done()
```

**Line by line.** `Polynomial{T<:Number}` restricts the coefficients to numbers, and each coefficient type gives a separate concrete type, so `Polynomial{Int}` stores a plain `Vector{Int}`. The outer constructor collects varargs and uses `promote` so `Polynomial(1, 2.5, -1)` becomes a `Polynomial{Float64}`. `(p::Polynomial)(x) = …` defines what happens when a polynomial is **called** like a function: such callable objects are called *functors*. Horner's method evaluates a degree-n polynomial with n multiplications and n additions, and starting from `zero(promote_type(…))` makes the accumulator the right type for any combination of coefficient and argument types, so the same code works for `Int`, `Float64`, `Rational` and `Complex` arguments. `derivative` uses the parameter `T` from the signature `Polynomial{T}` to build a `Vector{T}`, so the result type matches the input exactly.
:::

:::exercise Filling gaps in a time series
A sensor time series is a `Vector{Union{Missing,Float64}}`. Write `fill_gaps(v)` that returns a new `Vector{Float64}` in which every missing value has been replaced:

- a missing value **between** two known values is linearly interpolated between the nearest known neighbours on each side (by index);
- missing values at the **beginning** take the first known value, and those at the **end** the last known value;
- if every value is missing, throw an `ArgumentError`.

Don't modify the input.

```julia starter
fill_gaps(v) = coalesce.(v, 0.0)
```

```julia solution
function fill_gaps(v::AbstractVector{Union{Missing,Float64}})
    known = findall(!ismissing, v)
    isempty(known) && throw(ArgumentError("no known values to interpolate from"))
    out = Vector{Float64}(undef, length(v))
    for i in eachindex(v)
        if !ismissing(v[i])
            out[i] = v[i]
            continue
        end
        k = searchsortedfirst(known, i)          # first known index after i
        if k == 1
            out[i] = v[known[1]]                 # before the first known value
        elseif k > length(known)
            out[i] = v[known[end]]               # after the last known value
        else
            a, b = known[k-1], known[k]
            t = (i - a) / (b - a)
            out[i] = (1 - t) * v[a] + t * v[b]
        end
    end
    return out
end
```

```julia tests
v = [missing, 1.0, missing, missing, 4.0, missing]
r = fill_gaps(v)
@check r isa Vector{Float64}
@check_close r [1.0, 1.0, 2.0, 3.0, 4.0, 4.0]
@check ismissing(v[1])
@check_close fill_gaps(Union{Missing,Float64}[2.0, missing, 3.0]) [2.0, 2.5, 3.0]
@check_close fill_gaps(Union{Missing,Float64}[missing, missing, 5.0]) [5.0, 5.0, 5.0]
@check_close fill_gaps(Union{Missing,Float64}[1.0, 2.0]) [1.0, 2.0]
@check_throws ArgumentError fill_gaps(Union{Missing,Float64}[missing, missing])
check_done()
```

**Line by line.** `findall(!ismissing, v)` returns the sorted indices of the known values; `!ismissing` is the negated predicate. The result is allocated as a concrete `Vector{Float64}`, so downstream code never has to handle `missing`. For each missing position, `searchsortedfirst(known, i)` finds by binary search the first known index greater than `i` (it can't be equal, since `i` is missing), which identifies the neighbours on both sides in O(log n). Interpolation uses the fraction `t` of the way from `a` to `b`. Note how the method's signature documents exactly what it accepts: a vector whose element type is `Union{Missing,Float64}`. Literal vectors such as `[missing, 1.0, missing]` get that element type automatically.
:::

## Challenge questions

**1.** Why is `Vector{Int} <: Vector{Real}` false, when it would seem natural for it to be true? What would go wrong if it were true?

:::answer Answer
If `Vector{Int}` were a subtype of `Vector{Real}`, any function accepting a `Vector{Real}` could legally do `v[1] = 2.5`, which is valid for a `Vector{Real}` but impossible for the `Vector{Int}` actually passed: the memory holds 8-byte integers, not boxed reals. Languages with covariant mutable arrays (Java) must check element types at run time on every store and throw `ArrayStoreException`. Julia instead makes parametric types invariant, keeps the memory layout honest, and offers `Vector{<:Real}` for "a vector of some real type" when you only want to read. Immutable tuples are safely covariant because they can't be written to.
:::

**2.** When should you annotate a function's argument types, and why does over-annotating hurt?

:::answer Answer
Annotate to **dispatch** (choose between different methods, e.g. `area(::Circle)` versus `area(::Rectangle)`), to **document** what a method expects, and to get an early, clear `MethodError` instead of a confusing failure deep inside. Annotations don't make code faster, because Julia compiles a specialised version for the actual argument types anyway. Over-annotating (`f(x::Float64)`, `g(v::Vector{Float64})`) excludes types that would have worked perfectly (Float32, Int, ranges, views, GPU arrays, dual numbers for automatic differentiation, intervals), which destroys the composability that makes the package ecosystem work. Use the most general correct abstract type: `::Real`, `::AbstractVector{<:Real}`, `::AbstractString`.
:::

**3.** What is the difference between `nothing` and `missing`, and why does Julia have both?

:::answer Answer
`nothing` is a software-level "no value": a function that returns nothing, a failed search, an unset option. Operations on it are errors (`nothing + 1` is a `MethodError`), which catches bugs early. `missing` is a statistical "the value exists but is unknown", for data; it propagates through arithmetic and comparisons (`missing + 1 === missing`) and supports three-valued logic, so that results honestly reflect uncertainty, and you opt in to ignoring it with `skipmissing` or `coalesce`. Mixing the two concepts (as Python does with `None`, or R partly with `NULL`/`NA`) either hides bugs or makes data analysis tedious.
:::

## Module project: units of measurement in the type system

**Goal.** Build a small units system in which the **physical dimension** of a quantity is a **type parameter**, so that adding a length to a time is a method error, while multiplying and dividing quantities produces the correct new dimension. Then use it to compute a projectile's range and energies with checked dimensions.

1. `struct Quantity{D,T<:Real}` with a value field; `D` is a tuple of exponents of (length, mass, time), e.g. `(1, 0, -2)` for acceleration.
2. Unit constants `m`, `kg`, `s` and derived units built by multiplication: `N = kg*m/s^2`, `J = N*m`.
3. `+` and `-` only for quantities with the **same** `D`; `*`, `/` and integer powers combine exponents; numbers multiply quantities.
4. A `show` method that prints units, e.g. `9.81 m s⁻²`, and recognises dimensionless results as plain numbers.
5. A projectile calculation; then show that a dimensionally wrong formula fails with a `MethodError`.

:::answer Full solution with line-by-line explanation
```julia
struct Quantity{D,T<:Real}
    value::T
end
Quantity{D}(v::T) where {D,T<:Real} = Quantity{D,T}(v)

const m  = Quantity{(1, 0, 0)}(1.0)
const kg = Quantity{(0, 1, 0)}(1.0)
const s  = Quantity{(0, 0, 1)}(1.0)

# a quantity with all exponents zero is just a number
make(::Val{(0, 0, 0)}, v) = v
make(::Val{D}, v) where {D} = Quantity{D}(v)

# addition and subtraction only between identical dimensions (the same D twice: diagonal dispatch)
Base.:+(a::Quantity{D}, b::Quantity{D}) where {D} = Quantity{D}(a.value + b.value)
Base.:-(a::Quantity{D}, b::Quantity{D}) where {D} = Quantity{D}(a.value - b.value)
Base.:-(a::Quantity{D}) where {D} = Quantity{D}(-a.value)

# multiplication and division add or subtract the exponents
Base.:*(a::Quantity{D1}, b::Quantity{D2}) where {D1,D2} = make(Val(D1 .+ D2), a.value * b.value)
Base.:/(a::Quantity{D1}, b::Quantity{D2}) where {D1,D2} = make(Val(D1 .- D2), a.value / b.value)
Base.:*(x::Real, q::Quantity{D}) where {D} = Quantity{D}(x * q.value)
Base.:*(q::Quantity{D}, x::Real) where {D} = Quantity{D}(q.value * x)
Base.:/(q::Quantity{D}, x::Real) where {D} = Quantity{D}(q.value / x)
Base.:/(x::Real, q::Quantity{D}) where {D} = make(Val(.-D), x / q.value)
Base.:^(q::Quantity{D}, n::Integer) where {D} = make(Val(D .* n), q.value^n)
Base.sqrt(q::Quantity{D}) where {D} =
    all(iseven, D) ? make(Val(D .÷ 2), sqrt(q.value)) : throw(DomainError(D, "odd exponent under sqrt"))
Base.isless(a::Quantity{D}, b::Quantity{D}) where {D} = a.value < b.value

const N = kg * m / s^2
const J = N * m
const W = J / s

const SUPERSCRIPT = Dict(zip("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹"))
superscript(k) = k == 1 ? "" : map(c -> SUPERSCRIPT[c], string(k))

function unit_string(D)
    named = Dict((1, 1, -2) => "N", (2, 1, -2) => "J", (2, 1, -3) => "W")
    haskey(named, D) && return named[D]
    parts = [string(sym, superscript(k)) for (sym, k) in zip(("m", "kg", "s"), D) if k != 0]
    return join(parts, " ")
end
Base.show(io::IO, q::Quantity{D}) where {D} = print(io, round(q.value; sigdigits=6), " ", unit_string(D))

# ---- physics with checked dimensions ----
g = 9.81m / s^2
v0 = 25.0m / s
θ = deg2rad(40)
mass = 0.45kg

t_flight = 2v0 * sin(θ) / g
range_ = v0^2 * sin(2θ) / g
height = (v0 * sin(θ))^2 / (2g)
E_kin = mass * v0^2 / 2
E_pot = mass * g * height
P = E_kin / t_flight

println("g        = ", g)
println("flight   = ", t_flight)
println("range    = ", range_)
println("height   = ", height)
println("E_kin    = ", E_kin)
println("E_pot    = ", E_pot, "  (at the top; E_kin there is ", mass * (v0 * cos(θ))^2 / 2, ")")
println("power    = ", P)
E_top = E_pot + mass * (v0 * cos(θ))^2 / 2
println("energy check: ", isapprox(E_kin.value, E_top.value) ? "conserved" : "broken",
        "   speed from energy: ", sqrt(2E_kin / mass))
println("dimensionless ratio range/height = ", range_ / height, " (", typeof(range_ / height), ")")
println(typeof(g))

try
    bad = v0 + g                     # m/s + m/s²: dimensionally meaningless
catch e
    println("caught: ", typeof(e), " — no method adds ", unit_string((1, 0, -1)), " and ", unit_string((1, 0, -2)))
end
```

**Dimensions as a type parameter.** `Quantity{(1, 0, -2), Float64}` is the type of an acceleration: the tuple `(1, 0, -2)` (metres¹ kilograms⁰ seconds⁻²) is a type parameter, so different dimensions are **different types**. The extra constructor `Quantity{D}(v)` fills in the value type `T` automatically.

**Dimensional analysis by dispatch.** `+` is defined only for `Quantity{D}` and `Quantity{D}` with the *same* `D` (diagonal dispatch from section 8.4), so `v0 + g` has no applicable method and throws a `MethodError`: the units check is done by the method table, with no explicit `if`. Multiplication combines exponents with tuple broadcasting (`D1 .+ D2`) and builds the new type through `make(Val(...), value)`; the method for `Val{(0, 0, 0)}` returns a plain number, so `range_ / height` is an ordinary `Float64`, as a ratio of two lengths should be. `Val(x)` lifts a value into the type domain (Module 9), and since `D1` and `D2` are compile-time constants, the compiler computes the result dimension during compilation, so this code is as fast as arithmetic on plain floats.

**Literals.** `9.81m` is the numeric-literal coefficient syntax from Module 1, here meaning `9.81 * m`, which calls our `*(::Real, ::Quantity)` method: quantities read like formulas. `sqrt` is defined only when every exponent is even, so `sqrt(2E_kin / mass)` correctly returns a speed in m/s.

**Physics.** The flight time is 2v₀ sin θ / g, the range v₀² sin 2θ / g, the maximum height (v₀ sin θ)²/2g. At the top of the trajectory, the potential energy plus the kinetic energy of the remaining horizontal motion equals the initial kinetic energy, a nice check that passes. The registered package **Unitful.jl** implements this idea fully (every SI unit, prefixes, conversions, temperature offsets), with exactly the same zero-overhead design.
:::
