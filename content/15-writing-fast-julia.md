---
title: Writing Fast Julia
part: Part III · Performance
focus: ★★★ Core
time: 11 h
summary: Measuring correctly (@time, @elapsed, @allocated, @timed, warm-up, minimum of repeats, BenchmarkTools, the profiler); the performance checklist: code in functions, const or passed-in globals, type stability, concrete field and element types, function barriers, avoiding type changes of variables; reading @code_warntype; eliminating allocations with preallocation, in-place operations, views and fused broadcasting; memory-access order; @inbounds, @simd and @fastmath, and when they are safe; small fixed-size vectors as tuples or immutable structs; struct-of-arrays versus array-of-structs. Project: optimising an N-body gravity simulation step by step, from a naive version to a fast one, verifying energy conservation at each step.
---

Julia can match C and Fortran, but only when the compiler has the information it needs. Fast Julia is rarely about clever tricks; it is about a short list of habits that keep code **type-stable** and **allocation-free in inner loops**. This module turns the explanations of Module 14 into that checklist, shows how to find the problem when code is slow, and ends with a complete optimisation of a physics code, measured at every step.

## 15.1 Measuring correctly

Measure before optimising, and measure the right thing:

```julia
function sum_sqrt(v)
    s = 0.0
    for x in v
        s += sqrt(x)
    end
    return s
end

const SINK = Ref{Any}(nothing)
function bench(f, args...; samples=20)
    f(args...)                                   # warm up: compile first
    times = [(@elapsed SINK[] = f(args...)) for _ in 1:samples]
    return minimum(times)                        # the least-disturbed run
end

v = rand(10^6)
@time sum_sqrt(v)                                # first call: includes compilation
@time sum_sqrt(v)                                # time, allocations, GC time
println("allocated: ", @allocated(sum_sqrt(v)), " bytes")
println("minimum of 20 runs: ", round(bench(sum_sqrt, v) * 1e3; digits=3), " ms")
t = @timed sum_sqrt(v)
println(keys(t))
```

- Always **warm up** (call once) before timing, or the first measurement includes compilation.
- Time **functions**, not top-level code, and pass data as arguments: global variables distort measurements (15.2).
- Take the **minimum** (or median) of several runs: the minimum estimates the time without interference from the operating system, other processes and the garbage collector.
- Check **allocations**: in a numerical inner loop, the right number is usually zero. (The 16 bytes reported above for `sum_sqrt` are not allocated inside it: a call made from the top level, with global arguments, returns its `Float64` result in a heap box. Measured from inside a function, `sum_sqrt` allocates nothing.)
- **Use the result.** If a pure function's result is thrown away, the compiler may delete the call and you time nothing; `bench` stores each result in a global `Ref` (`SINK`) for that reason.

The standard tool is **BenchmarkTools.jl**, which does all of this automatically and statistically:

```julia norun
using BenchmarkTools
@btime sum_sqrt($v)          # minimum time and allocations; $ interpolates v as a local value
@benchmark sum_sqrt($v)      # full statistics and a histogram
```

To find *where* time goes in a larger program, use the **profiler** (`using Profile; @profile f(); Profile.print()`, or the graphical `@profview` in VS Code), which samples the call stack periodically and shows which lines are hot.

## 15.2 The performance checklist

1. **Put code in functions.** Top-level code works with global variables, whose types can change at any moment, so the compiler can't specialise it.
2. **Avoid non-constant globals** in hot code. Pass values as arguments, or declare them `const`.
3. **Write type-stable functions**: the type of the output, and of every local variable, should depend only on the argument types.
4. **Use concrete field types** in structs, or type parameters (Module 7).
5. **Use concretely typed containers**: `Vector{Float64}`, not `Vector{Any}` or `Vector{Real}`.
6. **Don't change a variable's type** within a function (`x = 0` then `x = 1.5`).
7. **Use function barriers** to separate type-unstable setup from type-stable kernels (Module 14).
8. **Avoid allocations in inner loops**: preallocate outputs, use in-place functions, views and fused broadcasting.
9. **Access arrays in memory order** (column-major: first index innermost).
10. **Then**, and only for measured hot spots: `@inbounds`, `@simd`, `@fastmath`, small fixed-size vectors, multithreading (Module 18).

Items 1 and 2 in numbers:

```julia
data = rand(10^6)
total = 0.0
t_global = @elapsed for x in data
    global total += x                   # top-level loop over globals
end

function sum_arg(v)                     # the same loop inside a function
    s = 0.0
    for x in v
        s += x
    end
    return s
end
scale = 2.0                             # non-constant global
sum_scaled_global(v) = sum(x -> x * scale, v)
const SCALE = 2.0
sum_scaled_const(v) = sum(x -> x * SCALE, v)
sum_scaled_arg(v, s) = sum(x -> x * s, v)

sum_arg(data); sum_scaled_global(data); sum_scaled_const(data); sum_scaled_arg(data, 2.0)
println("top-level loop:      ", round(t_global * 1e3; digits=2), " ms")
println("function:            ", round(@elapsed(sum_arg(data)) * 1e3; digits=2), " ms")
println("non-const global:    ", round(@elapsed(sum_scaled_global(data)) * 1e3; digits=2), " ms")
println("const global:        ", round(@elapsed(sum_scaled_const(data)) * 1e3; digits=2), " ms")
println("passed as argument:  ", round(@elapsed(sum_scaled_arg(data, 2.0)) * 1e3; digits=2), " ms")
```

## 15.3 Reading @code_warntype

`@code_warntype f(args...)` prints the typed code of a method instance with the type of every variable. In a terminal, non-concrete types are highlighted in red; here, look for `Any`, `Union{…}` and abstract types such as `Real`:

```julia
using InteractiveUtils
function unstable(n)
    x = 0                    # an Int …
    for i in 1:n
        x += i / 2           # … becomes a Float64
    end
    return x
end
@code_warntype unstable(10)
```

The `Locals` section shows `x::Union{Float64, Int64}`, and the body is full of `Union` annotations: every `+=` must check which type `x` currently has. The fix is to start with the right type, `x = 0.0`, or, generically, `x = zero(n / 2)`:

```julia
using InteractiveUtils
function stable(n)
    x = 0.0
    for i in 1:n
        x += i / 2
    end
    return x
end
@code_warntype stable(10)
println(stable(10^7))
```

Everything is now `Float64` or `Int64`. Make a habit of running `@code_warntype` on any function that is slower than expected: it finds most problems in seconds. (In VS Code, the package Cthulhu.jl lets you descend interactively into the callees to find where an instability originates.)

:::quiz multi
`@code_warntype f(x)` shows `Body::Any`, and a local variable `y::Any`. Which of these could be the cause? (Select all that apply.)
- [x] `y` is read from a non-constant global variable
- [x] `y` is a field of a struct declared without a type (`struct S; y; end`)
- [x] `y` is an element of a `Vector{Any}`
- [ ] `y` is assigned from a call to a function that is type-stable for these argument types
- [x] `y` is a captured variable that a closure reassigns
> Non-constant globals, untyped fields, abstract containers and boxed captured variables all hide the type from the compiler, and the `Any` then spreads to everything computed from `y`. A call to a type-stable function with concrete argument types returns a concrete type.
:::

## 15.4 Eliminating allocations

Heap allocation is cheap in Julia (a few nanoseconds), but in an inner loop it adds up, and every allocated object must later be found and freed by the **garbage collector**. The techniques of Module 6 are the cure:

```julia
using LinearAlgebra
function relax_alloc(u, iters)
    for _ in 1:iters
        u = [u[1]; (u[1:end-2] + u[3:end]) / 2; u[end]]          # 4 new arrays per iteration
    end
    return u
end

function relax_inplace!(u, iters)
    tmp = similar(u)
    for _ in 1:iters
        tmp[1], tmp[end] = u[1], u[end]
        @views @. tmp[2:end-1] = (u[1:end-2] + u[3:end]) / 2    # fused, in place, views
        u, tmp = tmp, u
    end
    return u
end

function relax_loop!(u, iters)
    tmp = similar(u)
    n = length(u)
    for _ in 1:iters
        tmp[1], tmp[n] = u[1], u[n]
        @inbounds for i in 2:n-1
            tmp[i] = (u[i-1] + u[i+1]) / 2
        end
        u, tmp = tmp, u
    end
    return u
end

u0 = [i == 1 ? 1.0 : 0.0 for i in 1:2000]
for f in (relax_alloc, relax_inplace!, relax_loop!)
    f(copy(u0), 2)
    a = @allocated f(copy(u0), 500)
    t = @elapsed r = f(copy(u0), 500)
    println(rpad(string(f), 16), round(t * 1e3; digits=2), " ms, ", a ÷ 1024, " KiB allocated, u[2] = ", round(r[2]; digits=6))
end
```

All three compute the same thing; the allocating version creates four temporary arrays per iteration, about 64 KB each time. The in-place versions allocate one scratch array (plus the `copy` of the input) and swap buffers. Note also `x .= …` versus `x = …`: the first writes into the existing array, the second creates a new one and rebinds the name.

Other common sources of hidden allocation: slicing without `@views`; `vcat`/`hcat` in loops; `push!` without `sizehint!`; creating small `Vector`s (e.g. 3-element position vectors) in inner loops (use tuples or immutable structs, 15.6); string interpolation and `println` in hot code; and closures with boxed captured variables (Module 13).

## 15.5 @inbounds, @simd and @fastmath

Once a loop is type-stable and allocation-free, three macros can help further, each trading safety for speed:

```julia
function dot_plain(x, y)
    s = zero(eltype(x))
    for i in eachindex(x, y)
        s += x[i] * y[i]
    end
    return s
end
function dot_simd(x, y)
    s = zero(eltype(x))
    @inbounds @simd for i in eachindex(x, y)
        s += x[i] * y[i]
    end
    return s
end
x, y = rand(10^6), rand(10^6)
dot_plain(x, y); dot_simd(x, y)
tp = minimum(@elapsed(dot_plain(x, y)) for _ in 1:20)
ts = minimum(@elapsed(dot_simd(x, y)) for _ in 1:20)
println("plain: ", round(tp * 1e3; digits=3), " ms   @inbounds @simd: ", round(ts * 1e3; digits=3), " ms")
println(dot_plain(x, y) ≈ dot_simd(x, y), "  (results differ in the last bits: ", dot_plain(x, y) - dot_simd(x, y), ")")
```

- **`@inbounds`** removes bounds checks. Only use it when the indices are guaranteed valid; an out-of-bounds access then reads or corrupts arbitrary memory instead of throwing. `eachindex(x, y)` both guarantees valid indices and checks that the arrays have matching axes, which often lets the compiler remove the bounds checks by itself.
- **`@simd`** allows the compiler to reorder floating-point additions in the loop so that it can use SIMD instructions that process 4 or 8 numbers at once. The result changes in the last bits (floating-point addition isn't associative), which is why the compiler won't do it on its own for floats.
- **`@fastmath`** allows algebraic rewrites that IEEE arithmetic forbids (assuming no NaN or Inf, reassociating everything). It can speed up some kernels, but it can also break code that relies on NaN checks or careful rounding (such as Kahan summation, Module 2). Use it locally and test.

The library functions (`sum`, `dot` from LinearAlgebra, broadcasting) already use these techniques internally, so they are usually as fast as a hand-tuned loop.

## 15.6 Small fixed-size vectors

Physics codes are full of 3-vectors: positions, velocities, forces. Storing each as a `Vector{Float64}` is slow: every vector is a heap allocation with a header and a pointer, and its length isn't known to the compiler. An immutable struct (or a tuple) of three numbers is stored inline, lives in registers, and its operations unroll completely:

```julia
struct V3
    x::Float64
    y::Float64
    z::Float64
end
Base.:+(a::V3, b::V3) = V3(a.x + b.x, a.y + b.y, a.z + b.z)
Base.:-(a::V3, b::V3) = V3(a.x - b.x, a.y - b.y, a.z - b.z)
Base.:*(s::Real, a::V3) = V3(s * a.x, s * a.y, s * a.z)
norm2(a::V3) = a.x^2 + a.y^2 + a.z^2

function centroid_vec(ps::Vector{Vector{Float64}})
    c = zeros(3)
    for p in ps
        c = c + p                   # allocates a new 3-element Vector every iteration
    end
    return c / length(ps)
end
function centroid_v3(ps::Vector{V3})
    c = V3(0, 0, 0)
    for p in ps
        c = c + p                   # no allocation: V3 lives in registers
    end
    return (1 / length(ps)) * c
end

pv = [rand(3) for _ in 1:10^5]
p3 = [V3(p...) for p in pv]
centroid_vec(pv); centroid_v3(p3)
println("Vector{Vector}: ", round(minimum(@elapsed(centroid_vec(pv)) for _ in 1:5) * 1e3; digits=2), " ms, ",
        @allocated(centroid_vec(pv)) ÷ 1024, " KiB")
println("Vector{V3}:     ", round(minimum(@elapsed(centroid_v3(p3)) for _ in 1:5) * 1e3; digits=3), " ms, ",
        @allocated(centroid_v3(p3)), " bytes")
println(centroid_vec(pv) ≈ [centroid_v3(p3).x, centroid_v3(p3).y, centroid_v3(p3).z])
```

The package **StaticArrays.jl** provides `SVector{3,Float64}` and `SMatrix{3,3,Float64}`: fixed-size vectors and matrices with the full array interface (indexing, broadcasting, linear algebra) and exactly this performance. It is one of the most widely used Julia packages in simulation codes.

### Struct of arrays versus array of structs

How you lay out a collection of records matters too. An **array of structs** (`Vector{Particle}`) keeps each particle's fields together; a **struct of arrays** (one vector per field) keeps each field contiguous. If a loop uses only some fields, the struct-of-arrays layout reads only the memory it needs and vectorises better:

```julia
struct Particle
    x::Float64; y::Float64; z::Float64
    vx::Float64; vy::Float64; vz::Float64
    mass::Float64; charge::Float64
end
total_mass_aos(ps) = sum(p -> p.mass, ps)
total_mass_soa(masses) = sum(masses)

n = 10^6
ps = [Particle(rand(8)...) for _ in 1:n]
masses = [p.mass for p in ps]
total_mass_aos(ps); total_mass_soa(masses)
ta = minimum(@elapsed(total_mass_aos(ps)) for _ in 1:10)
ts = minimum(@elapsed(total_mass_soa(masses)) for _ in 1:10)
println("array of structs: ", round(ta * 1e3; digits=3), " ms   struct of arrays: ", round(ts * 1e3; digits=3), " ms")
```

Summing the masses from the array of structs reads all 64 bytes of each particle to use 8; the separate vector reads only the masses. The package StructArrays.jl gives a struct-of-arrays layout with an array-of-structs interface.

:::quiz single
A hot loop creates `dx = pos[i] - pos[j]` where `pos` is a `Vector{Vector{Float64}}`. What is the most effective first fix?
- [ ] add `@fastmath` to the loop
- [ ] add type annotations `dx::Vector{Float64}`
- [x] store positions as small immutable vectors (tuples, a `struct`, or `SVector`) so the difference needs no heap allocation
- [ ] call `GC.gc()` before the loop
> Each subtraction of two `Vector`s allocates a new heap array, which dominates the cost. Fixed-size immutable vectors make the operation allocation-free and let the compiler keep everything in registers. Annotations don't remove the allocation, `@fastmath` doesn't address it, and forcing a garbage collection only adds work.
:::

## Exercises

:::exercise An allocation-free pairwise energy
The total Lennard-Jones energy of `n` particles is E = Σ_{i<j} 4(r⁻¹² − r⁻⁶), with r the distance between particles i and j (reduced units). Positions are given as a `3 × n` matrix `X` (one particle per column). Write `lj_energy(X)` that:

- computes the energy with nested loops over `i < j` and explicit coordinate differences (no slices, no temporary vectors);
- allocates **nothing** (the tests check `@allocated` after a warm-up call; a few bytes of measurement overhead are tolerated);
- is type-stable for `Matrix{Float64}`.

```julia starter
function lj_energy(X)
    n = size(X, 2)
    E = 0
    for i in 1:n, j in 1:n
        i < j || continue
        d = X[:, i] - X[:, j]
        r2 = sum(d .^ 2)
        E += 4 * (r2^-6 - r2^-3)
    end
    return E
end
```

```julia solution
function lj_energy(X::AbstractMatrix{T}) where {T<:AbstractFloat}
    n = size(X, 2)
    E = zero(T)
    @inbounds for j in 2:n, i in 1:j-1
        dx = X[1, i] - X[1, j]
        dy = X[2, i] - X[2, j]
        dz = X[3, i] - X[3, j]
        r2 = dx * dx + dy * dy + dz * dz
        ir6 = 1 / (r2 * r2 * r2)
        E += 4 * (ir6 * ir6 - ir6)
    end
    return E
end
```

```julia tests
X2 = [0.0 2^(1/6); 0.0 0.0; 0.0 0.0]           # two particles at the potential minimum
@check_close lj_energy(X2) -1.0 1e-12
X3 = [0.0 1.0 0.0; 0.0 0.0 1.0; 0.0 0.0 0.0]
@check_close lj_energy(X3) 4 * (1 - 1) * 2 + 4 * (2.0^-6 - 2.0^-3) 1e-12
Y = rand(3, 300) .* 10
allocs(f, x) = (f(x); @allocated f(x))          # measured inside a function, after a warm-up call
@check allocs(lj_energy, Y) < 64
@check_eq only(Base.return_types(lj_energy, (Matrix{Float64},))) Float64
ref = sum(4 * (norm2^-6 - norm2^-3) for (i, j) in ((i, j) for j in 1:300 for i in 1:j-1)
          for norm2 in (sum(abs2, Y[:, i] - Y[:, j]),))
@check_close lj_energy(Y) ref 1e-6 * abs(ref) + 1e-9
check_done()
```

**Line by line.** The loops run `j` outside and `i` inside over `i < j` only (half the pairs, no `continue`), and with column-major storage the three coordinates of each particle are adjacent in memory. Writing out `dx`, `dy`, `dz` avoids the two temporary vectors per pair that `X[:, i] - X[:, j]` creates (300 particles means 44 850 pairs, so the starter allocates about 90 000 arrays). r⁻⁶ is computed from r² with two multiplications and one division, and r⁻¹² as its square, avoiding `^` with negative exponents. The accumulator starts as `zero(T)`, so the function is type-stable for any floating-point type, and `@inbounds` is safe because the loop bounds come from `size(X, 2)` and the first dimension is assumed to be 3 (a robust version would check `size(X, 1) == 3` once at the top). For two particles at r = 2^{1/6} the energy is exactly −1, the depth of the potential well.
:::

:::exercise A zero-allocation integrator step
Write the velocity-Verlet step for a harmonic oscillator array (each element an independent oscillator with acceleration a = −ω² x), updating `x` and `v` **in place**:

1. `v .+= (dt / 2) .* a(x)`, 2. `x .+= dt .* v`, 3. `v .+= (dt / 2) .* a(x)`,

as a function `verlet_step!(x, v, ω2, dt)` that allocates nothing (fused broadcasting, no temporary `a(x)` arrays), and `run!(x, v, ω2, dt, nsteps)` that calls it repeatedly. The tests check accuracy (energy conservation) and zero allocation.

```julia starter
function verlet_step!(x, v, ω2, dt)
    a = -ω2 .* x
    v = v + dt / 2 * a
    x = x + dt * v
    a = -ω2 .* x
    v = v + dt / 2 * a
    return nothing
end
function run!(x, v, ω2, dt, nsteps)
    for _ in 1:nsteps
        verlet_step!(x, v, ω2, dt)
    end
end
```

```julia solution
function verlet_step!(x, v, ω2, dt)
    @. v -= (dt / 2) * ω2 * x
    @. x += dt * v
    @. v -= (dt / 2) * ω2 * x
    return nothing
end
function run!(x, v, ω2, dt, nsteps)
    for _ in 1:nsteps
        verlet_step!(x, v, ω2, dt)
    end
    return nothing
end
```

```julia tests
n = 1000
ω2 = collect(range(0.5, 4.0; length=n))
x = ones(n); v = zeros(n)
energy(x, v) = sum(@. v^2 / 2 + ω2 * x^2 / 2)
E0 = energy(x, v)
run!(x, v, ω2, 0.01, 10)
@check abs(energy(x, v) - E0) / E0 < 1e-4
@check x != ones(n)
x2 = ones(n); v2 = zeros(n)
allocs(f, args...) = (f(args...); @allocated f(args...))
@check_eq allocs(run!, x2, v2, ω2, 0.01, 1000) 0
x3 = [1.0]; v3 = [0.0]
run!(x3, v3, [1.0], 2π / 1000, 1000)                      # one full period of ω = 1
@check_close x3[1] 1.0 1e-4
@check_close v3[1] 0.0 1e-3
check_done()
```

**Line by line.** Each `@.` line is a single fused loop that reads and writes the existing arrays, so nothing is allocated; the acceleration −ω²x is computed inside the loop instead of being stored in a temporary array. The starter's `v = v + …` and `x = x + …` create new arrays and **rebind the local names**, so the caller's arrays are never updated at all, a bug the tests catch along with the allocations. Velocity Verlet is symplectic: energy is not exactly conserved but oscillates within a bound of order (ω dt)², which is why the relative energy error stays tiny, and one full period of the ω = 1 oscillator returns it to its starting point. `run!` returns `nothing` explicitly, as mutating functions without a natural result conventionally do.
:::

## Challenge questions

**1.** Why does `@code_warntype` matter more than the function's return type alone?

:::answer Answer
A function can return a concrete type while its *internals* are type-unstable: a variable that switches between `Int` and `Float64`, a value read from a global or an `Any` container and converted at the end, a boxed captured variable. Every operation on such variables is dynamically dispatched and may allocate, so the function is slow even though callers see a stable result. `@code_warntype` shows the types of all locals and intermediate values, which is where these problems are visible.
:::

**2.** Explain why `@simd` is needed for the compiler to vectorise a floating-point sum, but not an integer sum.

:::answer Answer
Vectorising a sum means keeping several partial sums (one per SIMD lane) and combining them at the end, which changes the order of additions. Integer addition is associative (even with wrap-around), so the reordering doesn't change the result and the compiler does it automatically. Floating-point addition is not associative, so reordering can change the rounding, and the compiler must preserve the program's exact semantics unless told otherwise; `@simd` (or `@fastmath`) grants permission to reassociate. `sum` on arrays uses a pairwise, SIMD-friendly order by design.
:::

**3.** When is `@inbounds` dangerous, and how can you often get the same speed without it?

:::answer Answer
It is dangerous whenever an index could be out of range: with checks removed, a bad index reads garbage or corrupts memory silently (possibly crashing much later), especially in generic code that might receive arrays with unusual axes (OffsetArrays) or of mismatched sizes. Often the compiler can prove indices are in range by itself if you iterate with `eachindex(x, y)` or `axes(A, d)` and check sizes once before the loop (`length(x) == length(y) || throw(DimensionMismatch())`), so the bounds checks are hoisted or eliminated without `@inbounds`. Measure before adding it.
:::

## Module project: optimising an N-body simulation

**Goal.** Simulate N gravitating bodies (G = 1, softened potential, leapfrog integration) and make it fast in measured steps, verifying that every version gives the same answer and conserves energy:

1. **v1, naive:** positions and velocities as `Vector{Vector{Float64}}`, accelerations computed with vector arithmetic and a fresh array per step.
2. **v2, matrices:** `3 × N` matrices, in-place updates, loops instead of temporaries.
3. **v3, symmetry and SIMD-friendly loops:** use Newton's third law (compute each pair once), hoist constants, `@inbounds`.
4. **v4, immutable 3-vectors:** a `Vector` of a small immutable `struct`, so every 3-vector operation happens in registers.

Report the time per step, the speed-up over v1, the allocations, and the relative energy drift after the run.

:::answer Full solution with line-by-line explanation
```julia
using Random, Printf

const ε2 = 0.01                         # softening length squared

# ---------- v1: naive ----------
function accel_v1(pos, m)
    n = length(pos)
    acc = [zeros(3) for _ in 1:n]
    for i in 1:n, j in 1:n
        i == j && continue
        d = pos[j] - pos[i]                              # allocates
        r2 = sum(d .^ 2) + ε2                            # allocates
        acc[i] += m[j] * d / r2^1.5                      # allocates twice
    end
    return acc
end
function step_v1!(pos, vel, m, dt)
    a = accel_v1(pos, m)
    for i in eachindex(pos)
        vel[i] += dt / 2 * a[i]
        pos[i] += dt * vel[i]
    end
    a = accel_v1(pos, m)
    for i in eachindex(pos)
        vel[i] += dt / 2 * a[i]
    end
end

# ---------- v2: 3×N matrices, in place ----------
function accel_v2!(acc, X, m)
    fill!(acc, 0.0)
    n = size(X, 2)
    for i in 1:n, j in 1:n
        i == j && continue
        dx = X[1, j] - X[1, i]; dy = X[2, j] - X[2, i]; dz = X[3, j] - X[3, i]
        r2 = dx^2 + dy^2 + dz^2 + ε2
        f = m[j] / (r2 * sqrt(r2))
        acc[1, i] += f * dx; acc[2, i] += f * dy; acc[3, i] += f * dz
    end
    return acc
end
function step_v2!(X, V, A, m, dt)
    accel_v2!(A, X, m)
    @. V += dt / 2 * A
    @. X += dt * V
    accel_v2!(A, X, m)
    @. V += dt / 2 * A
end

# ---------- v3: each pair once, @inbounds ----------
function accel_v3!(acc, X, m)
    fill!(acc, 0.0)
    n = size(X, 2)
    @inbounds for j in 2:n
        xj, yj, zj, mj = X[1, j], X[2, j], X[3, j], m[j]
        ax = ay = az = 0.0
        for i in 1:j-1
            dx = X[1, i] - xj; dy = X[2, i] - yj; dz = X[3, i] - zj
            r2 = dx * dx + dy * dy + dz * dz + ε2
            inv_r3 = 1 / (r2 * sqrt(r2))
            ax += m[i] * inv_r3 * dx; ay += m[i] * inv_r3 * dy; az += m[i] * inv_r3 * dz
            acc[1, i] -= mj * inv_r3 * dx; acc[2, i] -= mj * inv_r3 * dy; acc[3, i] -= mj * inv_r3 * dz
        end
        acc[1, j] += ax; acc[2, j] += ay; acc[3, j] += az
    end
    return acc
end
function step_v3!(X, V, A, m, dt)
    accel_v3!(A, X, m)
    @. V += dt / 2 * A
    @. X += dt * V
    accel_v3!(A, X, m)
    @. V += dt / 2 * A
end

# ---------- v4: immutable 3-vectors ----------
struct V3
    x::Float64; y::Float64; z::Float64
end
Base.:+(a::V3, b::V3) = V3(a.x + b.x, a.y + b.y, a.z + b.z)
Base.:-(a::V3, b::V3) = V3(a.x - b.x, a.y - b.y, a.z - b.z)
Base.:*(s::Float64, a::V3) = V3(s * a.x, s * a.y, s * a.z)
dot3(a::V3, b::V3) = a.x * b.x + a.y * b.y + a.z * b.z
const ZERO3 = V3(0.0, 0.0, 0.0)

function accel_v4!(acc::Vector{V3}, P::Vector{V3}, m)
    fill!(acc, ZERO3)
    n = length(P)
    @inbounds for j in 2:n
        pj, mj = P[j], m[j]
        aj = ZERO3
        for i in 1:j-1
            d = P[i] - pj
            r2 = dot3(d, d) + ε2
            inv_r3 = 1 / (r2 * sqrt(r2))
            aj += (m[i] * inv_r3) * d
            acc[i] -= (mj * inv_r3) * d
        end
        acc[j] += aj
    end
    return acc
end
function step_v4!(P, Vl, A, m, dt)
    accel_v4!(A, P, m)
    @. Vl = Vl + (dt / 2) * A
    @. P = P + dt * Vl
    accel_v4!(A, P, m)
    @. Vl = Vl + (dt / 2) * A
end

# ---------- energy (for checking) ----------
function energy(X, V, m)
    n = size(X, 2)
    ke = sum(m[i] * (V[1, i]^2 + V[2, i]^2 + V[3, i]^2) / 2 for i in 1:n)
    pe = 0.0
    for j in 2:n, i in 1:j-1
        r2 = (X[1, i] - X[1, j])^2 + (X[2, i] - X[2, j])^2 + (X[3, i] - X[3, j])^2 + ε2
        pe -= m[i] * m[j] / sqrt(r2)
    end
    return ke + pe
end
tomat(vs) = reduce(hcat, vs)
tomat3(vs::Vector{V3}) = [getfield(v, k) for k in 1:3, v in vs]

# ---------- set-up and timing ----------
rng = MersenneTwister(1)
N, dt, steps = 150, 1e-3, 40
X0 = randn(rng, 3, N); V0 = 0.3 .* randn(rng, 3, N); m = fill(1.0 / N, N)
E0 = energy(X0, V0, m)

function run_version(k)
    if k == 1
        pos = [X0[:, i] for i in 1:N]; vel = [V0[:, i] for i in 1:N]
        step_v1!(pos, vel, m, dt)                                     # warm up
        pos = [X0[:, i] for i in 1:N]; vel = [V0[:, i] for i in 1:N]
        a = @allocated step_v1!(pos, vel, m, dt)
        t = @elapsed for _ in 2:steps; step_v1!(pos, vel, m, dt); end
        return t / (steps - 1), a, tomat(pos), tomat(vel)
    elseif k in (2, 3)
        stepf! = k == 2 ? step_v2! : step_v3!
        X, V, A = copy(X0), copy(V0), similar(X0)
        stepf!(copy(X0), copy(V0), A, m, dt)
        a = @allocated stepf!(X, V, A, m, dt)
        t = @elapsed for _ in 2:steps; stepf!(X, V, A, m, dt); end
        return t / (steps - 1), a, X, V
    else
        P = [V3(X0[:, i]...) for i in 1:N]; Vl = [V3(V0[:, i]...) for i in 1:N]; A = similar(P)
        step_v4!(copy(P), copy(Vl), A, m, dt)
        a = @allocated step_v4!(P, Vl, A, m, dt)
        t = @elapsed for _ in 2:steps; step_v4!(P, Vl, A, m, dt); end
        return t / (steps - 1), a, tomat3(P), tomat3(Vl)
    end
end

results = [run_version(k) for k in 1:4]
Xref = results[1][3]
labels = ["v1 naive", "v2 matrices", "v3 symmetric", "v4 immutable V3"]
@printf("N = %d bodies, %d leapfrog steps\n", N, steps)
for (k, (t, a, X, V)) in enumerate(results)
    drift = abs(energy(X, V, m) - E0) / abs(E0)
    @printf("%-16s %9.3f ms/step  ×%6.1f  alloc/step %9d B  energy drift %.1e  max |Δx| vs v1 %.1e\n",
            labels[k], 1e3t, results[1][1] / t, a, drift, maximum(abs.(X .- Xref)))
end
```

**v1** is written the way one might write it in MATLAB or NumPy: each body's position is a small `Vector`, and every vector expression (`pos[j] - pos[i]`, `d .^ 2`, `m[j] * d / …`) allocates a new array, about six per pair per force evaluation. Time per step is dominated by allocation and garbage collection.

**v2** stores the system in `3 × N` matrices and writes the coordinate arithmetic out explicitly. The force loop allocates nothing, and the leapfrog updates are fused in-place broadcasts. This alone typically gives one to two orders of magnitude.

**v3** uses **Newton's third law**: the force of j on i is minus the force of i on j, so each pair is computed once and applied to both bodies, halving the work. The quantities for body `j` are loaded once into local variables (`xj, yj, zj, mj`) and its acceleration is accumulated in registers, written back once per `j`. `r⁻³` is computed with one `sqrt` and one division. `@inbounds` is safe because the loop bounds are derived from the matrix sizes.

**v4** expresses the same algorithm with an immutable `V3` struct: the code reads like vector mathematics (`P[i] - pj`, `aj += s * d`) yet allocates nothing, because `V3` values are kept in registers and stored inline in the vectors. This is the StaticArrays.jl style of Julia simulation code: as fast as v3, much more readable.

**Verification.** All versions start from the same random state; the table shows that their positions agree with v1 to rounding error (the pair-symmetric versions add forces in a different order) and that the relative energy drift of the leapfrog integrator is tiny. Speed-ups of 50–200× from v1 to v3/v4 are typical; beyond this point the next steps are multithreading (Module 18) and, for large N, tree codes such as Barnes–Hut (O(N log N)) or the fast multipole method.
:::
