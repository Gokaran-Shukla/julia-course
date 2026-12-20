---
title: Composite Types
part: Part II · The Julia Way
focus: ★★★ Core
time: 9 h
summary: Defining your own types with struct; fields, field types and immutability; mutable struct and when to use it; equality and identity for user types (== versus ===, and why two equal-looking mutable objects are not ==); concrete versus abstract field types and their cost; constructors (default, outer convenience constructors, inner constructors that enforce invariants with new, @kwdef for keyword constructors and defaults); custom printing with show; updating immutable values; memory layout (isbits types stored inline, mutable objects referenced). Project: an ASCII ray tracer built from Vec3, Ray, Sphere, Light and Camera types.
---

So far all data has been numbers, strings and built-in collections. Real programs model *things*: particles, atoms, matrices with structure, measurements with units, simulation states. A **composite type** (a `struct`) groups named fields into a new type. Julia's structs are the foundation of everything in Part II: you define the data with a struct, and the behaviour with functions that **dispatch** on its type (Module 9). Unlike classes in Python, C++ or Java, Julia structs contain **only data**; methods live outside them.

## 7.1 Structs

```julia
struct Point
    x::Float64
    y::Float64
end

p = Point(3.0, 4.0)                  # the default constructor takes the fields in order
println(p, "  ", p.x, "  ", p.y, "  ", typeof(p))
println(fieldnames(Point), "  ", fieldtypes(Point))
distance(a::Point, b::Point) = sqrt((a.x - b.x)^2 + (a.y - b.y)^2)
println(distance(p, Point(0, 0)))    # 0 and 0 are converted to Float64 automatically
q = Point(1, 2)
println(q)
```

- `struct Name … end` defines a type with named, typed fields. By convention type names are `CamelCase`.
- The **default constructor** `Point(x, y)` takes the fields in order and **converts** each argument to the declared field type, so `Point(0, 0)` stores two `Float64` zeros.
- Field access is `p.x`. Functions that work on points are defined *outside* the struct, with type annotations (`a::Point`) that make them apply only to points.

A struct is **immutable** by default: once created, its fields can't change.

```julia error
struct Point
    x::Float64
    y::Float64
end
p = Point(3.0, 4.0)
p.x = 10.0
```

To "change" an immutable value you create a new one: `p = Point(10.0, p.y)`. This sounds wasteful but is usually free: small immutable structs live in registers or directly inside arrays, are never shared, and can't be modified behind your back, which makes them safe and fast. **Make structs immutable unless you have a good reason not to.**

## 7.2 Mutable structs

When an object's state genuinely evolves over time and is shared between parts of a program (a simulation's state, a bank account, a buffer with a write position), use `mutable struct`:

```julia
mutable struct Counter
    name::String
    count::Int
end

c = Counter("clicks", 0)
c.count += 1
c.count += 1
println(c)
d = c                          # a second name for the same object
d.count = 100
println(c.count)               # 100: c and d are the same object

function reset!(c::Counter)
    c.count = 0
    return c
end
reset!(c)
println(d)
```

Mutable objects are allocated on the heap and referred to by reference, exactly like arrays: assignment shares, and functions can modify them (hence `reset!` with a `!`). A single field of a mutable struct can be declared `const` (Julia 1.8+) to make just that field unchangeable: `mutable struct Account; const id::Int; balance::Float64; end`.

### Equality and identity

For your own types, `==` defaults to `===` (identity). For **immutable** structs, `===` compares the field values, so equal-looking values are equal. For **mutable** structs, `===` means "the same object in memory", so two separately created objects with identical contents are **not** `==`:

```julia
struct ImmPoint
    x::Int
    y::Int
end
mutable struct MutPoint
    x::Int
    y::Int
end
println(ImmPoint(1, 2) == ImmPoint(1, 2), "  ", ImmPoint(1, 2) === ImmPoint(1, 2))
println(MutPoint(1, 2) == MutPoint(1, 2), "  ", MutPoint(1, 2) === MutPoint(1, 2))
m = MutPoint(1, 2)
println(m == m)

Base.:(==)(a::MutPoint, b::MutPoint) = a.x == b.x && a.y == b.y   # define equality by value
Base.hash(p::MutPoint, h::UInt) = hash((p.x, p.y), h)              # keep hash consistent with ==
println(MutPoint(1, 2) == MutPoint(1, 2), "  ", MutPoint(1, 2) in [MutPoint(1, 2)])
```

To give a mutable type value semantics, add a method to `==` (and to `hash`, so that the type works correctly as a dictionary key or in a `Set`). Adding methods to functions such as `Base.:(==)` is ordinary multiple dispatch, covered in Module 9.

:::quiz multi
Given `struct A; v::Vector{Int}; end`, which statements are true? (Select all that apply.)
- [x] `a = A([1, 2]); a.v[1] = 10` is allowed
- [ ] `a = A([1, 2]); a.v = [3, 4]` is allowed
- [x] `A([1, 2]) == A([1, 2])` is `false` by default
- [ ] declaring the struct `mutable` would make `A([1, 2]) == A([1, 2])` true
> The struct is immutable, so its field `v` can't be rebound to a new array, but the array it refers to is itself mutable, so its elements can change. The default `==` is `===`, which for an immutable struct compares the fields with `===`; two separately created arrays are different objects, so the structs are not `==`. Making the struct mutable only makes identity stricter. Define `Base.:(==)` to compare contents.
:::

## 7.3 Field types and performance

Field types should be **concrete** (`Float64`, `Vector{Int}`, `String`), not abstract (`Real`, `AbstractVector`, `Any`), or left out (which means `Any`). With concrete field types, the compiler knows the exact layout and type of every field; with abstract ones, every access must look up the actual type at run time.

```julia
struct FastBox
    x::Float64
end
struct SlowBox
    x::Real                 # abstract: could be any kind of real number
end
struct UntypedBox
    x                       # no annotation means ::Any
end

function total(boxes)
    s = 0.0
    for b in boxes
        s += b.x
    end
    return s
end

fast = [FastBox(i) for i in 1.0:1e6]
slow = [SlowBox(i) for i in 1.0:1e6]
untyped = [UntypedBox(i) for i in 1.0:1e6]
for v in (fast, slow, untyped)
    total(v)
    t = @elapsed total(v)
    println(rpad(string(eltype(v)), 11), round(t * 1000; digits=2), " ms   isbits: ", isbitstype(eltype(v)))
end
```

`FastBox` is an **isbits** type (plain data with no references), so a `Vector{FastBox}` stores the numbers inline and the loop is as fast as summing a `Vector{Float64}`. `SlowBox` and `UntypedBox` must store their field as a pointer to a boxed value, and every `b.x` involves a type check and a dynamic dispatch: much slower. When a field must be able to hold different types, make the struct **parametric** instead, `struct Box{T<:Real}; x::T; end`, so that each concrete `T` gets its own fast layout (Module 8).

## 7.4 Constructors

### Outer constructors

An **outer constructor** is just another method of the type's name, defined outside the struct, usually for convenience:

```julia
struct Particle
    mass::Float64
    position::NTuple{3,Float64}      # a tuple of exactly three Float64
    velocity::NTuple{3,Float64}
end

Particle(mass) = Particle(mass, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0))        # at rest at the origin
Particle(mass, x, y, z) = Particle(mass, (x, y, z), (0.0, 0.0, 0.0))

p1 = Particle(2.0)
p2 = Particle(1.5, 1, 2, 3)
println(p1)
println(p2.position, " ", p2.velocity)
kinetic(p::Particle) = p.mass * sum(abs2, p.velocity) / 2
println(kinetic(Particle(2.0, (0.0, 0.0, 0.0), (3.0, 4.0, 0.0))))
```

### Inner constructors and invariants

An **inner constructor**, written inside the struct, *replaces* the default constructor. It is the place to **validate** arguments and enforce **invariants**: properties every value of the type must satisfy. Inside it, the special function `new` creates the object:

```julia
struct Interval
    lo::Float64
    hi::Float64
    function Interval(lo, hi)
        lo <= hi || throw(ArgumentError("empty interval: lo = $lo > hi = $hi"))
        return new(lo, hi)
    end
end

width(i::Interval) = i.hi - i.lo
Base.in(x::Real, i::Interval) = i.lo <= x <= i.hi       # makes `x in i` work
i = Interval(1, 3)
println(i, "  width ", width(i), "  ", 2.5 in i, " ", 4 in i)
```

```julia error
struct Interval
    lo::Float64
    hi::Float64
    function Interval(lo, hi)
        lo <= hi || throw(ArgumentError("empty interval: lo = $lo > hi = $hi"))
        return new(lo, hi)
    end
end
Interval(5, 2)
```

Because the inner constructor is the *only* way to create an `Interval`, and the struct is immutable, **every `Interval` in the program is guaranteed valid**: functions receiving one never need to check `lo <= hi` again. This is the main reason for inner constructors; for convenience methods, prefer outer constructors.

:::quiz single
A struct `Temperature` has a single field `kelvin::Float64` and an inner constructor that throws if `kelvin < 0`. A colleague adds the outer constructor `Temperature(c::Celsius) = Temperature(c.value + 273.15)`. Can this outer constructor create a `Temperature` with a negative `kelvin` field?
- [ ] yes, because outer constructors bypass inner constructors
- [x] no: it calls `Temperature(x)`, which runs the inner constructor and its check
- [ ] yes, if it calls `new` directly
- [ ] only if the struct is mutable
> Once a struct has an inner constructor, it replaces the default one, and `new` is available **only inside** the struct definition. Every outer constructor must therefore go through an inner constructor, so the invariant holds for every value of the type. (A *mutable* struct could still be modified after construction.)
:::

### Keyword constructors and defaults: @kwdef

Types with many fields, such as simulation parameters, are easier to construct by name with defaults. `Base.@kwdef` generates a keyword constructor:

```julia
Base.@kwdef struct SimulationParams
    n_particles::Int = 1000
    dt::Float64 = 1e-3
    t_end::Float64 = 10.0
    temperature::Float64 = 300.0
    seed::Int = 42
    integrator::Symbol = :verlet
end

p = SimulationParams()                                   # all defaults
q = SimulationParams(temperature=77.0, dt=5e-4)           # override some by name
println(p.n_particles, " ", p.integrator)
println(q.temperature, " ", q.dt, " steps: ", round(Int, q.t_end / q.dt))
r = SimulationParams(1, 0.1, 1.0, 10.0, 0, :euler)        # the positional constructor still exists
println(r)
```

## 7.5 Custom printing

By default a struct prints as `TypeName(field1, field2, …)`. To control how values appear, add a method to `Base.show`:

```julia
struct Money
    cents::Int
    currency::Symbol
end

Base.show(io::IO, m::Money) = print(io, m.cents ÷ 100, ".", lpad(m.cents % 100, 2, '0'), " ", m.currency)

price = Money(1999, :EUR)
println(price)                         # println calls show
println("total: $(Money(250, :USD))")  # so does interpolation
println([Money(5, :EUR), Money(12345, :EUR)])
```

`show(io, x)` should print a compact, one-line representation, ideally valid Julia code or something close to it. For a richer multi-line display in the REPL, also define the three-argument form `Base.show(io::IO, ::MIME"text/plain", x)`; the REPL and `display` use it when available.

## 7.6 Updating immutable values

Since immutable structs can't be modified, updates create new values. For a handful of fields, call the constructor; for many fields, a small helper keeps the code readable:

```julia
struct State
    t::Float64
    x::Float64
    v::Float64
end

function advance(s::State, dt, a)
    v = s.v + a * dt
    return State(s.t + dt, s.x + v * dt, v)       # a brand-new State
end

s = State(0.0, 0.0, 10.0)
for _ in 1:3
    global s = advance(s, 0.1, -9.81)
end
println(s)

with(s::State; t=s.t, x=s.x, v=s.v) = State(t, x, v)   # copy with some fields changed
println(with(s; v=0.0))
```

The package **Accessors.jl** generalises `with`: `@set s.v = 0.0` returns a copy of `s` with one field changed, even in nested structs. Working with immutable values like this makes code easier to reason about (a value never changes once you have it), and the compiler keeps such small structs in registers, so it is not slower than mutation.

## 7.7 Memory layout

Whether a type is immutable and contains only plain data decides how it is stored, and this has large performance effects:

:::mem An array of an isbits struct stores the fields inline; an array of mutable structs stores references
```julia
struct P; x::Float64; y::Float64; end
mutable struct M; x::Float64; y::Float64; end
ps = [P(1, 2), P(3, 4)]
ms = [M(1, 2), M(3, 4)]
```
@ 3 | P is immutable and isbits: the array holds the four numbers contiguously
stack Main
  ps : Vector{P} -> #p *
heap
  #p : Vector{P} = x=1.0 | y=2.0 | x=3.0 | y=4.0 *
@ 4 | M is mutable: each element is a separate heap object; the array holds pointers
stack Main
  ps : Vector{P} -> #p
  ms : Vector{M} -> #m *
heap
  #p : Vector{P} = x=1.0 | y=2.0 | x=3.0 | y=4.0
  #m : Vector{M} = ->#m1 | ->#m2 *
  #m1 : M = x=1.0 | y=2.0 *
  #m2 : M = x=3.0 | y=4.0 *
:::

```julia
struct P
    x::Float64
    y::Float64
end
mutable struct M
    x::Float64
    y::Float64
end
println(isbitstype(P), " ", isbitstype(M), " ", sizeof(P))
ps = [P(i, i) for i in 1:200_000]
ms = [M(i, i) for i in 1:200_000]
println("Vector{P}: ", Base.summarysize(ps) ÷ 1024, " KiB;  Vector{M}: ", Base.summarysize(ms) ÷ 1024, " KiB")
sumx(v) = sum(e -> e.x, v)
sumx(ps); sumx(ms)
println("sum over Vector{P}: ", round(@elapsed(sumx(ps)) * 1000; digits=2), " ms")
println("sum over Vector{M}: ", round(@elapsed(sumx(ms)) * 1000; digits=2), " ms")
v = reinterpret(Float64, ps)          # view the same memory as plain Float64s: x1 y1 x2 y2 …
println(v[1:4])
```

A `Vector{P}` is a single block of numbers (16 bytes per element) that the processor streams through; a `Vector{M}` is an array of 8-byte pointers plus 200 000 separate small objects, each with a header, scattered across memory. `reinterpret` shows that the isbits array really is just consecutive numbers. This is why numerical code in Julia favours **small immutable structs** (points, vectors, complex numbers, dual numbers, colours): they behave like built-in numbers.

## Exercises

:::exercise A validated interval type
Define an immutable type `Iv` (an interval of real numbers) with fields `lo::Float64` and `hi::Float64` and an **inner constructor** that throws an `ArgumentError` if `lo > hi` or if either bound is `NaN`. Add an outer constructor `Iv(x)` for the degenerate interval `[x, x]`. Then write:

- `width(a::Iv)` and `midpoint(a::Iv)`;
- `overlap(a::Iv, b::Iv)`: the intersection as an `Iv`, or `nothing` if the intervals are disjoint (touching endpoints count as overlapping);
- `hull(a::Iv, b::Iv)`: the smallest interval containing both;
- a `Base.show` method printing `[lo, hi]`, e.g. `[1.0, 2.5]`.

```julia starter
struct Iv
    lo::Float64
    hi::Float64
end
width(a::Iv) = 0.0
midpoint(a::Iv) = 0.0
overlap(a::Iv, b::Iv) = nothing
hull(a::Iv, b::Iv) = a
```

```julia solution
struct Iv
    lo::Float64
    hi::Float64
    function Iv(lo, hi)
        (isnan(lo) || isnan(hi)) && throw(ArgumentError("interval bounds must not be NaN"))
        lo <= hi || throw(ArgumentError("lo = $lo is greater than hi = $hi"))
        return new(lo, hi)
    end
end
Iv(x) = Iv(x, x)

width(a::Iv) = a.hi - a.lo
midpoint(a::Iv) = (a.lo + a.hi) / 2

function overlap(a::Iv, b::Iv)
    lo, hi = max(a.lo, b.lo), min(a.hi, b.hi)
    return lo <= hi ? Iv(lo, hi) : nothing
end

hull(a::Iv, b::Iv) = Iv(min(a.lo, b.lo), max(a.hi, b.hi))

Base.show(io::IO, a::Iv) = print(io, "[", a.lo, ", ", a.hi, "]")
```

```julia tests
a = Iv(1, 4); b = Iv(3, 6.5)
@check_eq width(a) 3.0
@check_eq midpoint(b) 4.75
@check_eq overlap(a, b) Iv(3, 4)
@check_eq overlap(a, Iv(5, 6)) nothing
@check_eq overlap(a, Iv(4, 9)) Iv(4)
@check_eq hull(a, Iv(-2, 0)) Iv(-2, 4)
@check_throws ArgumentError Iv(2, 1)
@check_throws ArgumentError Iv(NaN, 1)
@check_eq sprint(show, Iv(1, 2.5)) "[1.0, 2.5]"
@check_eq string(Iv(3)) "[3.0, 3.0]"
check_done()
```

**Line by line.** The inner constructor is the only way to build an `Iv`, so its two checks establish the invariant once for the whole program. NaN needs its own test because every comparison with NaN is false: `NaN <= 1` is false, which would be caught, but `1 <= NaN` is also false, and an explicit `isnan` check gives a clearer message. `new(lo, hi)` converts the arguments to the field types, so `Iv(1, 4)` stores `1.0` and `4.0`. The outer constructor `Iv(x)` simply calls the inner one. `overlap` takes the larger lower bound and the smaller upper bound; if they cross, there is no intersection, and otherwise constructing the result through `Iv` can't fail. Equality of results works out of the box (`overlap(a, b) == Iv(3, 4)`) because `Iv` is immutable and its fields are plain numbers. `Base.show` makes `println`, `string` and interpolation print intervals readably.
:::

:::exercise A bank account with history
Define a `mutable struct Account` with fields `owner::String`, `balance::Int` (in cents) and `history::Vector{Int}` (every deposit as a positive number and every withdrawal as a negative number). Provide a constructor `Account(owner)` that starts empty. Write:

- `deposit!(acc, amount)`: adds a positive amount (throw `ArgumentError` for `amount <= 0`) and returns the account;
- `withdraw!(acc, amount)`: subtracts a positive amount, throwing an `ErrorException` (via `error`) with the message `"insufficient funds"` if the balance would go negative, and leaving the account unchanged in that case;
- `transfer!(from, to, amount)`: moves money between accounts, atomically: if the withdrawal fails, neither account changes.

```julia starter
mutable struct Account
    owner::String
    balance::Int
    history::Vector{Int}
end
Account(owner) = Account(owner, 0, Int[])
deposit!(acc, amount) = acc
withdraw!(acc, amount) = acc
transfer!(from, to, amount) = nothing
```

```julia solution
mutable struct Account
    owner::String
    balance::Int
    history::Vector{Int}
end
Account(owner) = Account(owner, 0, Int[])

function deposit!(acc::Account, amount::Integer)
    amount > 0 || throw(ArgumentError("deposit must be positive, got $amount"))
    acc.balance += amount
    push!(acc.history, amount)
    return acc
end

function withdraw!(acc::Account, amount::Integer)
    amount > 0 || throw(ArgumentError("withdrawal must be positive, got $amount"))
    acc.balance >= amount || error("insufficient funds")
    acc.balance -= amount
    push!(acc.history, -amount)
    return acc
end

function transfer!(from::Account, to::Account, amount::Integer)
    withdraw!(from, amount)            # throws before anything changes if funds are short
    deposit!(to, amount)
    return nothing
end
```

```julia tests
a = Account("Ada"); b = Account("Bob")
@check deposit!(a, 1000) === a
withdraw!(a, 300)
@check_eq a.balance 700
@check_eq a.history [1000, -300]
@check_throws ArgumentError deposit!(a, 0)
@check_throws ErrorException withdraw!(a, 701)
@check_eq a.balance 700
@check_eq a.history [1000, -300]
transfer!(a, b, 200)
@check_eq (a.balance, b.balance) (500, 200)
@check_throws ErrorException transfer!(b, a, 1000)
@check_eq (a.balance, b.balance) (500, 200)
@check_eq b.history [200]
check_done()
```

**Line by line.** The struct is `mutable` because an account's balance changes over time and every part of the program holding the account must see the same balance. The functions end in `!` because they modify their arguments, and `deposit!` returns the account so calls can be chained. Each function **checks before it modifies**: `withdraw!` tests the balance first, so a failed withdrawal leaves both the balance and the history untouched, which the tests verify. `transfer!` gets atomicity for free from that ordering: the withdrawal is the only step that can fail, and it happens first. (In a concurrent program you would also need a lock, Module 18.) Storing money as integer cents avoids the rounding errors of binary floating point (Module 2).
:::

## Challenge questions

**1.** Why does Julia make structs immutable by default, when most object-oriented languages make objects mutable?

:::answer Answer
Immutability enables both correctness and speed. An immutable value can be shared freely without anyone modifying it behind your back, can be used safely as a dictionary key, and makes reasoning and threading simpler. For the compiler, an immutable isbits struct has no identity, so it can be copied, kept in registers, stored inline in arrays and passed without heap allocation, exactly like a number; a mutable object must live at a fixed heap address so that all references see its changes. Since most small data types (points, complex numbers, intervals, colours, parameters) are naturally values, immutability is the better default, with `mutable struct` available when state really must change in place.
:::

**2.** A struct is declared `struct Spectrum; energies::AbstractVector; intensities::AbstractVector; end`. Why is this slow, and what are two ways to fix it?

:::answer Answer
`AbstractVector` is an abstract type, so the compiler doesn't know the concrete type of the fields: every access returns a value of unknown type, and loops over them use dynamic dispatch. Fix 1: use concrete types, `Vector{Float64}`, if that is all you need. Fix 2: make the struct parametric, `struct Spectrum{V<:AbstractVector}; energies::V; intensities::V; end` (or two parameters if the two vectors can differ), so that each instance has concrete field types while the struct still accepts ranges, views or GPU arrays (Module 8).
:::

**3.** Inner constructors can enforce invariants for immutable types. Why is this weaker for mutable types, and what can you do about it?

:::answer Answer
For a mutable struct, any code can assign to the fields after construction (`acc.balance = -5`), bypassing the constructor's checks. Options: keep the struct immutable and create new values; mark fields that must never change as `const` (Julia 1.8+); provide mutating functions (`deposit!`, `withdraw!`) that maintain the invariant and treat direct field assignment as private by convention; or overload `Base.setproperty!` for the type to validate assignments, which intercepts `x.field = value`.
:::

## Module project: an ASCII ray tracer

**Goal.** Render a small 3-D scene as ASCII art using **ray tracing**: for every character cell, shoot a ray from a camera through the cell, find the nearest sphere it hits, and choose a character from the brightness at that point. Build it from small immutable types:

1. `Vec3` with `+`, `-`, scalar `*`, `dot`, `norm` and `normalize`;
2. `Ray` (origin and unit direction), `Sphere` (centre, radius, albedo), `Light` (direction and intensity) and `Camera` (position and field of view);
3. ray–sphere intersection by solving the quadratic |o + t d − c|² = r²;
4. Lambertian (diffuse) shading with an ambient term and **shadows** (a shadow ray towards the light);
5. a `render` function that returns a vector of strings, and a scene with a ground sphere and three spheres.

:::answer Full solution with line-by-line explanation
```julia
struct Vec3
    x::Float64
    y::Float64
    z::Float64
end
Base.:+(a::Vec3, b::Vec3) = Vec3(a.x + b.x, a.y + b.y, a.z + b.z)
Base.:-(a::Vec3, b::Vec3) = Vec3(a.x - b.x, a.y - b.y, a.z - b.z)
Base.:*(s::Real, a::Vec3) = Vec3(s * a.x, s * a.y, s * a.z)
dot(a::Vec3, b::Vec3) = a.x * b.x + a.y * b.y + a.z * b.z
norm(a::Vec3) = sqrt(dot(a, a))
normalize(a::Vec3) = (1 / norm(a)) * a

struct Ray
    origin::Vec3
    dir::Vec3                       # unit length
    Ray(o::Vec3, d::Vec3) = new(o, normalize(d))
end
at(r::Ray, t) = r.origin + t * r.dir

struct Sphere
    center::Vec3
    radius::Float64
    albedo::Float64                 # fraction of light reflected
end

struct Light
    dir::Vec3                       # direction TOWARDS the light, unit length
    intensity::Float64
end

Base.@kwdef struct Camera
    position::Vec3 = Vec3(0, 1, -4)
    fov::Float64 = 60.0             # horizontal field of view in degrees
end

"Smallest positive t with the ray hitting the sphere, or nothing."
function ray_hit(r::Ray, s::Sphere)
    oc = r.origin - s.center
    b = dot(oc, r.dir)              # half the linear coefficient (dir has unit length)
    c = dot(oc, oc) - s.radius^2
    disc = b^2 - c
    disc < 0 && return nothing
    sq = sqrt(disc)
    for t in (-b - sq, -b + sq)     # the nearer root first
        t > 1e-6 && return t
    end
    return nothing
end

function nearest_hit(r::Ray, scene)
    best_t, best_s = Inf, nothing
    for s in scene
        t = ray_hit(r, s)
        if t !== nothing && t < best_t
            best_t, best_s = t, s
        end
    end
    return best_s === nothing ? nothing : (best_t, best_s)
end

function shade(r::Ray, scene, light::Light; ambient=0.08)
    hit = nearest_hit(r, scene)
    hit === nothing && return 0.0                       # background
    t, s = hit
    p = at(r, t)
    n = normalize(p - s.center)
    diffuse = max(dot(n, light.dir), 0.0)
    if diffuse > 0 && nearest_hit(Ray(p + 1e-4 * n, light.dir), scene) !== nothing
        diffuse = 0.0                                   # something blocks the light: shadow
    end
    return s.albedo * (ambient + light.intensity * diffuse)
end

function render(scene, light, cam::Camera; width=72, height=30)
    ramp = " .,:;-=+*#%@"
    aspect = 0.5                                        # terminal characters are about twice as tall as wide
    half = tand(cam.fov / 2)
    lines = String[]
    for row in 1:height
        line = Char[]
        for col in 1:width
            u = (2 * (col - 0.5) / width - 1) * half
            v = (1 - 2 * (row - 0.5) / height) * half * height / width / aspect
            b = shade(Ray(cam.position, Vec3(u, v, 1)), scene, light)
            k = clamp(round(Int, b * (length(ramp) - 1)), 0, length(ramp) - 1)
            push!(line, ramp[k + 1])
        end
        push!(lines, String(line))
    end
    return lines
end

scene = [
    Sphere(Vec3(0, -1000, 0), 1000.0, 0.6),          # the ground: a huge sphere
    Sphere(Vec3(0, 1, 0), 1.0, 0.9),
    Sphere(Vec3(-2.2, 0.7, 1), 0.7, 0.8),
    Sphere(Vec3(1.8, 0.5, -0.8), 0.5, 1.0),
]
light = Light(normalize(Vec3(-1, 2, -1.5)), 1.0)
foreach(println, render(scene, light, Camera()))
```

**Value types.** `Vec3`, `Ray`, `Sphere`, `Light` and `Camera` are all immutable and isbits (or nearly), so creating millions of temporary vectors during rendering costs nothing: they live in registers. `Base.:+(a::Vec3, b::Vec3)` adds a **method** to the built-in `+` function, so `a + b` works for our vectors; Module 9 explains this properly. `Ray` has an inner constructor that normalises the direction, so every ray in the program has a unit direction, an invariant `ray_hit` relies on. `Camera` uses `@kwdef` for defaults.

**Intersection.** Substituting the ray o + t d into |p − c|² = r² gives t² + 2bt + c = 0 with b = (o − c)·d (since |d| = 1) and c = |o − c|² − r². The nearer positive root is the visible hit; the tiny threshold `1e-6` stops a ray from re-hitting the surface it starts on because of rounding. The function returns `nothing` for a miss, and `nearest_hit` keeps the smallest `t` over all spheres.

**Shading.** Lambert's law says a matte surface's brightness is proportional to cos θ = n · l between the surface normal and the light direction. A **shadow ray** from the hit point towards the light checks whether any sphere is in the way; it starts slightly above the surface (`p + 1e-4 n`) to avoid "shadow acne". The ambient term keeps shadows from being pitch black, and the albedo scales the result per sphere.

**Rendering.** Each character cell maps to a point on an image plane at distance 1 in front of the camera; `tand` is the tangent of an angle in degrees. Terminal characters are roughly twice as tall as they are wide, so the vertical coordinate is stretched by `1/aspect`. Brightness is mapped to a ramp of 12 characters from dark to bright. The ground is a sphere of radius 1000, a standard ray-tracing trick: near the camera its surface is practically flat. Try moving the light, adding spheres or changing the camera; real renderers add reflection and refraction by tracing further rays recursively from each hit point.
:::
