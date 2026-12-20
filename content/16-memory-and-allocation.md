---
title: Memory and Allocation
part: Part III · Performance
focus: ★★ Important
time: 8 h
summary: Where Julia values live (registers and the stack for isbits values, the heap for mutable and boxed ones), boxing and escape; how arrays are stored (Memory, Array, capacity, resize! and sizehint!) and which operations share memory (views, reshape, reinterpret, vec); measuring memory (sizeof, Base.summarysize, @allocated, @allocations, GC statistics); the generational garbage collector, GC pressure and finalizers; patterns for low-allocation code (buffers, reuse, tuples instead of small arrays); pointers and GC.@preserve; the memory hierarchy, cache lines, strides and cache blocking. Project: a streaming statistics engine that processes millions of values in constant memory, compared with the load-everything approach.
---

Module 15 established that allocation in hot loops is the most common reason fast-looking Julia code is slow. This module explains the memory model behind that rule: what is allocated and why, how the garbage collector reclaims it, how arrays are laid out, and how the processor's cache rewards some access patterns and punishes others.

## 16.1 Where values live

A Julia value is stored in one of two ways:

- **Inline** (in a register, on the stack, or directly inside an array or struct): values of **isbits** types, which are immutable and contain no references: numbers, `Char`, `Bool`, tuples and immutable structs of isbits fields. They have no identity, so the compiler can copy them freely and never needs the heap.
- **On the heap**, referred to by a pointer: mutable objects (arrays, `mutable struct`s, `Dict`s), strings, and values whose type isn't known at compile time, which must be **boxed** (wrapped in a heap object that records the type).

```julia
struct Pt; x::Float64; y::Float64; end
mutable struct MPt; x::Float64; y::Float64; end
for T in (Int, Float64, Pt, NTuple{3,Float64}, MPt, Vector{Float64}, String, Any)
    println(rpad(string(T), 20), "isbits: ", rpad(isbitstype(T), 6), " sizeof: ", isconcretetype(T) && T != String ? sizeof(T) : "—")
end
v_any = Any[1.0, 2.0, 3.0]
v_f64 = [1.0, 2.0, 3.0]
println("Vector{Any}:     ", Base.summarysize(v_any), " bytes for 3 numbers")
println("Vector{Float64}: ", Base.summarysize(v_f64), " bytes for 3 numbers")
```

:::mem A Vector{Float64} stores the numbers; a Vector{Any} stores pointers to boxed numbers
```julia
v = [1.0, 2.0]
w = Any[1.0, 2.0]
```
@ 1 | the eight-byte numbers sit side by side inside the array's memory
stack Main
  v : Vector{Float64} -> #v *
heap
  #v : Vector{Float64} = 1.0 | 2.0 *
@ 2 | Vector{Any}: each element is a pointer to a separately allocated box holding a type tag and the number
stack Main
  v : Vector{Float64} -> #v
  w : Vector{Any} -> #w *
heap
  #v : Vector{Float64} = 1.0 | 2.0
  #w : Vector{Any} = ->#b1 | ->#b2 *
  #b1 : boxed Float64 = 1.0 *
  #b2 : boxed Float64 = 2.0 *
:::

A heap-allocated object can also be **elided** by the compiler: if a mutable object is created inside a function, never escapes it (isn't returned, stored elsewhere or passed to an unknown function), and its use can be inlined, Julia's escape analysis and LLVM may keep it entirely in registers. That is why `@allocated` sometimes reports 0 for code that "obviously" creates an object. But you can't rely on it for arrays in loops; write code that doesn't allocate in the first place.

## 16.2 How arrays are stored

Since Julia 1.11, an `Array` is a small object that refers to a **`Memory`** buffer (a fixed-size block of elements) plus the array's dimensions. A `Vector` can be longer in capacity than in length, which makes `push!` amortised O(1):

```julia
v = Int[]
caps = Int[]
for k in 1:100
    push!(v, k)
    c = length(v.ref.mem)                 # capacity of the underlying Memory block
    (isempty(caps) || c != last(caps)) && push!(caps, c)
end
println("capacities as the vector grew: ", caps)
w = Int[]
sizehint!(w, 100)                          # reserve capacity once
println("after sizehint!: capacity ", length(w.ref.mem), ", length ", length(w))
resize!(w, 10); println("after resize!(w, 10): length ", length(w))
empty!(v); println("after empty!: length ", length(v), ", capacity ", length(v.ref.mem))
```

When a vector outgrows its capacity, `push!` allocates a larger block (growing geometrically) and copies the elements over; `sizehint!` avoids the repeated growth when the final size is known. `empty!` keeps the capacity, so reusing a vector across iterations with `empty!` and `push!` doesn't reallocate. (The fields `ref` and `mem` are internal; they are used here only to show the capacity.)

### Operations that share memory

Several operations create a **new array object that shares the same memory**, without copying:

```julia
A = collect(reshape(1.0:12.0, 3, 4))
B = reshape(A, 4, 3)          # same 12 numbers, different shape
c = vec(A)                    # a vector view of all elements
V = view(A, 2, :)             # a SubArray: row 2
R = reinterpret(UInt64, A)    # the same bits, read as unsigned integers
A[1, 1] = 100.0
println(B[1, 1], " ", c[1], " ", V[1] == A[2, 1], " ", R[1] == reinterpret(UInt64, 100.0))
println(Base.mightalias(A, B), " ", Base.mightalias(A, copy(A)))
println(pointer(A) == pointer(B) == pointer(c))
```

Writing through any of them changes the others. This is efficient (O(1) instead of O(n)) and is what makes views and reshapes so useful, but it is also **aliasing**: functions that write to one argument while reading from another may give surprising results if the two share memory, which is why some Base functions check `Base.mightalias` and copy defensively.

## 16.3 Measuring memory

```julia
x = rand(1000)
println("sizeof(x)          = ", sizeof(x), " bytes (the elements only)")
println("summarysize(x)     = ", Base.summarysize(x), " bytes (everything reachable)")
d = Dict(i => string(i) for i in 1:100)
println("summarysize(dict)  = ", Base.summarysize(d), " bytes")
f(v) = sum(v .* 2)                       # allocates a temporary array
g(v) = sum(x -> 2x, v)                   # doesn't
f(x); g(x)
println("@allocated f(x)    = ", @allocated(f(x)), " bytes")
println("@allocations f(x)  = ", @allocations(f(x)), " allocation(s)")
println("@allocated g(x)    = ", @allocated(g(x)), " bytes")
stats = @timed [rand(100) for _ in 1:10_000]
println("10 000 small vectors: ", stats.bytes ÷ 1024, " KiB allocated, GC time ", round(stats.gctime * 1e3; digits=2), " ms")
```

- `sizeof` counts the bytes of the object itself (for an array: its elements); `Base.summarysize` follows references and counts everything reachable.
- `@allocated` (bytes) and `@allocations` (number of objects, Julia 1.10+) measure an expression; call once first to exclude compilation.
- For a whole program, `julia --track-allocation=user` writes the bytes allocated per source line into `.mem` files, and the allocation profiler (`Profile.Allocs.@profile`) records where and what was allocated.

## 16.4 The garbage collector

Julia frees heap memory automatically with a **garbage collector** (GC). It is **generational**: most objects die young (temporaries in a loop), so new objects are collected frequently and cheaply, while objects that survive several collections are promoted to an "old" generation scanned less often. A collection has to find all reachable objects (*mark*) and then reclaim the rest (*sweep*); its cost grows with the number of live objects and with the allocation rate.

```julia
function churn(n)
    s = 0.0
    for i in 1:n
        tmp = [i, i + 1, i + 2]          # a new tiny heap array every iteration
        s += sum(tmp)
    end
    return s
end
function no_churn(n)
    s = 0.0
    for i in 1:n
        tmp = (i, i + 1, i + 2)          # a tuple: no heap allocation
        s += sum(tmp)
    end
    return s
end
churn(10); no_churn(10)
a = @timed churn(2_000_000)
b = @timed no_churn(2_000_000)
println("vectors: ", round(a.time * 1e3; digits=1), " ms, ", a.bytes ÷ 2^20, " MiB, GC ", round(100a.gctime / a.time; digits=1), "% of the time")
println("tuples:  ", round(b.time * 1e3; digits=2), " ms, ", b.bytes, " bytes")
println(a.value == b.value)
```

The allocating version creates two million short-lived arrays: each allocation is fast, but together they trigger many collections. The tuple version keeps everything in registers. **GC pressure** (the rate at which garbage is created) is the thing to reduce in hot code.

A few GC facilities are occasionally useful:

```julia
mutable struct TempFile
    path::String
    function TempFile()
        t = new(tempname())
        write(t.path, "scratch")
        finalizer(t) do obj                  # runs when the GC reclaims obj (at some later time)
            isfile(obj.path) && rm(obj.path)
        end
        return t
    end
end
t = TempFile()
p = t.path
println("exists: ", isfile(p))
t = nothing                                  # drop the only reference
GC.gc()                                      # force a full collection (only for demonstrations)
sleep(0.1)
println("exists after GC: ", isfile(p))
```

A **finalizer** runs when an object is garbage-collected. It is a safety net for releasing external resources (C memory, file handles), not a substitute for deterministic cleanup with `close`, `finally` or do-blocks (Module 11), because you can't know *when* the GC will run. `GC.gc()` forces a collection; outside demonstrations and benchmarks there is rarely a reason to call it.

:::quiz multi
Which statements about memory in Julia are true? (Select all that apply.)
- [x] a `Vector{Float64}` stores its numbers contiguously, with no per-element headers
- [x] `reshape(A, …)` and `vec(A)` share memory with `A`
- [ ] every call to a function allocates a stack frame on the heap
- [x] a value whose type the compiler cannot infer must be boxed on the heap
- [ ] a finalizer runs immediately when the last reference to an object disappears
> Concretely typed arrays of isbits values are stored inline; reshaping and `vec` create new array objects over the same memory; function calls use the machine stack, not the heap; values of unknown type are boxed so that the type can be recorded with them; finalizers run whenever the garbage collector next reclaims the object, which may be much later or at program exit.
:::

## 16.5 Low-allocation patterns

The techniques of Modules 6 and 15 in one place:

```julia
# 1. preallocate outputs and pass them in (the ! convention)
function pairwise_dist!(D, X)
    n = size(X, 2)
    @inbounds for j in 1:n, i in 1:n
        s = 0.0
        for k in axes(X, 1)
            s += (X[k, i] - X[k, j])^2
        end
        D[i, j] = sqrt(s)
    end
    return D
end

# 2. reuse a buffer across calls, kept in a struct
struct Workspace
    tmp::Vector{Float64}
end
function smoothed_max!(ws::Workspace, x)
    t = ws.tmp
    resize!(t, length(x))                    # no allocation once the capacity is large enough
    t[1], t[end] = x[1], x[end]
    @inbounds for i in 2:length(x)-1
        t[i] = (x[i-1] + x[i] + x[i+1]) / 3
    end
    return maximum(t)
end

# 3. small fixed-size data as tuples, computed with ntuple
corners(x, y, h) = ntuple(k -> (x + h * ((k - 1) & 1), y + h * ((k - 1) >> 1)), 4)

X = rand(3, 200); D = zeros(200, 200)
allocs(f, a, b) = (f(a, b); @allocated f(a, b))      # measure inside a function, after a warm-up
println("pairwise_dist! allocations: ", allocs(pairwise_dist!, D, X))
ws = Workspace(Float64[])
smoothed_max!(ws, rand(1000))
println("smoothed_max! allocations (warm buffer): ", allocs(smoothed_max!, ws, rand(1000)))
println(corners(0.0, 0.0, 1.0))
```

Workspaces like this are how numerical libraries (linear solvers, ODE integrators, optimisers) avoid allocating at each iteration: the caller creates the workspace once, and every iteration reuses it.

## 16.6 Pointers

Julia can work with raw pointers when interfacing with C (Module 26) or for low-level tricks. A pointer is only valid while the object it points into is alive, so the object must be protected from the garbage collector with `GC.@preserve` while the pointer is used:

```julia
v = [10, 20, 30, 40]
GC.@preserve v begin
    p = pointer(v)                       # Ptr{Int64} to the first element
    println(unsafe_load(p), " ", unsafe_load(p, 3))      # 1-based: element 3
    unsafe_store!(p, 99, 2)
    q = p + 2 * sizeof(Int)              # pointer arithmetic is in bytes
    println(unsafe_load(q), " ", v)
end
w = unsafe_wrap(Array, pointer(v), 2)    # an Array over existing memory (v must stay alive!)
println(w)
```

Everything named `unsafe_` bypasses Julia's safety guarantees: no bounds checks, no type checks, no protection from use-after-free. Use these only at boundaries with C code, keep the unsafe region small, and preserve the owning objects.

## 16.7 The memory hierarchy

A processor can do arithmetic far faster than main memory can deliver data. Caches bridge the gap: memory moves in **cache lines** of 64 bytes (8 `Float64`s), and recently used lines stay in small, fast caches (L1 ~ 1 ns, L2 ~ 4 ns, L3 ~ 15 ns, main memory ~ 80–100 ns). Code that uses all 8 numbers of each line it loads, and reuses data while it is still cached, runs many times faster than code that doesn't. The widget simulates a tiny cache; compare the traversal orders:

:::widget cachesim
:::

The effect of **stride** (the distance between consecutive accesses) is easy to measure:

```julia
function strided_sum(v, stride)
    s = 0.0
    n = length(v)
    for start in 1:stride, i in start:stride:n      # every element exactly once, in strided order
        @inbounds s += v[i]
    end
    return s
end
v = rand(2^22)                                       # 32 MiB: larger than the caches
for stride in (1, 2, 4, 8, 16, 64, 512)
    strided_sum(v, stride)
    t = minimum(@elapsed(strided_sum(v, stride)) for _ in 1:3)
    println("stride ", lpad(stride, 3), ": ", lpad(round(t * 1e3; digits=1), 6), " ms")
end
```

Every run adds the same 4 million numbers. With stride 1 each cache line is fully used and the hardware prefetcher streams data ahead; as the stride grows past 8, each access needs its own cache line and the time rises severalfold. This is the column-major rule of Module 6 in numbers, and the reason for **cache blocking**: processing a large problem in tiles small enough to stay in cache (the subject of the first exercise).

:::quiz single
A loop reads every element of a 100 MB `Vector{Float64}` once, in order, and a second loop reads the same elements with a stride of 16. Roughly how many cache lines does each loop load from main memory?
- [ ] the same number: each loop reads every element once
- [x] the sequential loop loads each line once (about 1.6 million lines); the strided loop loads a line for almost every element (about 13 million)
- [ ] the strided loop loads fewer lines because it skips elements
- [ ] neither loads lines: the data stay in the L1 cache
> A 64-byte line holds 8 `Float64`s. In order, each line is loaded once and all 8 values are used. With stride 16, consecutive accesses are 128 bytes apart, and by the time the loop returns to a line for its other values the line has long been evicted from cache (100 MB doesn't fit), so nearly every one of the 13 million accesses misses. Same work, up to 8 times the memory traffic.
:::

## Exercises

:::exercise A cache-blocked transpose
Transposing a large matrix naively reads `A` by columns (good) but writes `B` by rows (stride `size(B, 1)`: bad). Processing the matrix in `bs × bs` **blocks** keeps both the source block and the destination block in cache. Write:

- `transpose_naive!(B, A)`: `B[j, i] = A[i, j]` with the loops in column-major order for `A`;
- `transpose_blocked!(B, A, bs)`: the same result, looping over blocks of size `bs` (the last blocks may be smaller), and inside each block over its elements;
- both must check `size(B) == reverse(size(A))` (throw `DimensionMismatch`) and return `B`.

```julia starter
transpose_naive!(B, A) = B
transpose_blocked!(B, A, bs) = B
```

```julia solution
function transpose_naive!(B, A)
    size(B) == reverse(size(A)) || throw(DimensionMismatch("B must be $(reverse(size(A)))"))
    @inbounds for j in axes(A, 2), i in axes(A, 1)
        B[j, i] = A[i, j]
    end
    return B
end

function transpose_blocked!(B, A, bs)
    size(B) == reverse(size(A)) || throw(DimensionMismatch("B must be $(reverse(size(A)))"))
    m, n = size(A)
    @inbounds for jb in 1:bs:n, ib in 1:bs:m
        for j in jb:min(jb + bs - 1, n), i in ib:min(ib + bs - 1, m)
            B[j, i] = A[i, j]
        end
    end
    return B
end
```

```julia tests
A = rand(37, 53)
@check transpose_naive!(zeros(53, 37), A) == permutedims(A)
@check transpose_blocked!(zeros(53, 37), A, 8) == permutedims(A)
@check transpose_blocked!(zeros(53, 37), A, 100) == permutedims(A)
@check transpose_blocked!(zeros(53, 37), A, 1) == permutedims(A)
B = zeros(53, 37)
@check transpose_blocked!(B, A, 16) === B
@check_throws DimensionMismatch transpose_blocked!(zeros(37, 53), A, 8)
@check_throws DimensionMismatch transpose_naive!(zeros(5, 5), A)
M = rand(1024, 1024); T = similar(M)
transpose_naive!(T, M); transpose_blocked!(T, M, 32)
tn = minimum(@elapsed(transpose_naive!(T, M)) for _ in 1:3)
tb = minimum(@elapsed(transpose_blocked!(T, M, 32)) for _ in 1:3)
println("naive ", round(tn * 1e3; digits=1), " ms, blocked ", round(tb * 1e3; digits=1), " ms")
@check T == permutedims(M)
check_done()
```

**Line by line.** In the naive version `A` is read in memory order, but consecutive writes to `B[j, i]` with `i` changing are `size(B, 1)` elements apart, so each write touches a different cache line; for a 2048 × 2048 matrix the destination lines are evicted before they can be reused. The blocked version visits the matrix in `bs × bs` tiles (`1:bs:n` gives each tile's first index; `min(… , n)` handles the ragged last tiles). A 32 × 32 tile of `Float64` is 8 KB for the source and 8 KB for the destination, which fits in the L1 cache, so each destination line is filled completely while it is cached. (The test uses a 1024 × 1024 matrix to stay within the online runner's memory limit; try 4096 × 4096 on your own machine, where the difference is larger.) The tests check correctness for block sizes that don't divide the dimensions, a block size larger than the matrix, and the degenerate `bs = 1`; the timing typically shows a 2–4× gain for the blocked version on large matrices. Base's `permutedims` and `transpose!` use a similar blocked algorithm.
:::

:::exercise An allocation-free ring buffer
A **ring buffer** (circular buffer) stores the last `capacity` items in a fixed array, overwriting the oldest when full: ideal for moving averages over a stream. Write `mutable struct RingBuffer{T}` with fields `data::Vector{T}`, `start::Int` (index of the oldest element) and `len::Int`, a constructor `RingBuffer{T}(capacity)`, and:

- `Base.push!(r::RingBuffer, x)`: append `x`, overwriting the oldest element when full; return `r`;
- `Base.length(r)`, `Base.getindex(r, i)` (1 = oldest; throw `BoundsError(r, i)` outside `1:length(r)`), and `Base.iterate` so that `collect`, `sum` and `for` work;
- `push!` must not allocate.

```julia starter
mutable struct RingBuffer{T}
    data::Vector{T}
    start::Int
    len::Int
end
RingBuffer{T}(capacity::Integer) where {T} = RingBuffer{T}(T[], 1, 0)
Base.push!(r::RingBuffer, x) = (push!(r.data, x); r.len += 1; r)
Base.length(r::RingBuffer) = r.len
Base.getindex(r::RingBuffer, i::Int) = r.data[i]
Base.iterate(r::RingBuffer, i=1) = i > length(r) ? nothing : (r[i], i + 1)
```

```julia solution
mutable struct RingBuffer{T}
    data::Vector{T}
    start::Int
    len::Int
end
RingBuffer{T}(capacity::Integer) where {T} = RingBuffer{T}(Vector{T}(undef, capacity), 1, 0)

function Base.push!(r::RingBuffer, x)
    cap = length(r.data)
    if r.len < cap
        r.data[mod1(r.start + r.len, cap)] = x
        r.len += 1
    else
        r.data[r.start] = x                  # overwrite the oldest …
        r.start = mod1(r.start + 1, cap)     # … which makes the next one the oldest
    end
    return r
end

Base.length(r::RingBuffer) = r.len
Base.eltype(::Type{RingBuffer{T}}) where {T} = T
function Base.getindex(r::RingBuffer, i::Int)
    1 <= i <= r.len || throw(BoundsError(r, i))
    return r.data[mod1(r.start + i - 1, length(r.data))]
end
Base.iterate(r::RingBuffer, i=1) = i > length(r) ? nothing : (r[i], i + 1)
```

```julia tests
r = RingBuffer{Int}(3)
@check_eq length(r) 0
push!(r, 1); push!(r, 2)
@check_eq collect(r) [1, 2]
push!(r, 3); push!(r, 4); push!(r, 5)
@check_eq collect(r) [3, 4, 5]
@check_eq (r[1], r[3], length(r)) (3, 5, 3)
@check_eq sum(r) 12
@check_throws BoundsError r[4]
@check_throws BoundsError r[0]
f = RingBuffer{Float64}(100)
fill_many!(b, n) = (for k in 1:n; push!(b, Float64(k)); end; b)
fill_many!(f, 10)
@check_eq (fill_many!(f, 1000); @allocated fill_many!(f, 1000)) 0
@check_eq f[1] 901.0
@check_close sum(f) / length(f) 950.5
check_done()
```

**Line by line.** The storage is allocated once, with `Vector{T}(undef, capacity)`. While the buffer is filling, the next free slot is `start + len` (wrapped with `mod1`); once full, the new element overwrites the oldest slot and `start` advances, so the buffer always holds the latest `capacity` items in logical order starting at `start`. `getindex` maps a logical index to a physical one with the same wrap-around, after checking it. With `length`, `eltype`, `getindex` and `iterate` defined, `collect`, `sum` and loops work (Module 10). `push!` only writes into existing memory and updates two integers, so pushing a thousand values allocates nothing; the final checks confirm the buffer holds 901…1000 after 1010 pushes into a buffer of capacity 100.
:::

## Challenge questions

**1.** Why can't Julia store a `Vector{Real}` inline the way it stores a `Vector{Float64}`?

:::answer Answer
Inline storage requires every element to have the same known size and layout. `Real` is abstract: the elements may be `Int8` (1 byte), `Float64` (8 bytes), `BigFloat` (a heap object), `Rational{Int}` (16 bytes) and so on, mixed arbitrarily. So the array must store pointers to separately allocated, self-describing (boxed) values. Small isbits unions such as `Union{Missing,Float64}` are the exception: Julia stores them inline with a separate type-tag byte per element.
:::

**2.** A long-running simulation's memory use grows steadily although the program has no obvious leak. Give three possible causes in Julia code.

:::answer Answer
(1) A growing container that is never emptied: a global `Vector` or `Dict` used as a log, cache or history (memoisation caches are a classic case). (2) References kept alive unintentionally: closures capturing large arrays, a `SubArray` view keeping its huge parent alive, or a `SubString` keeping a large file's string alive. (3) External resources released only by finalizers (C buffers, GPU memory), which the GC doesn't feel pressure to collect because the Julia-side objects are small; such resources should be freed explicitly. Allocation profiling and `Base.summarysize` on suspect globals help find the culprit.
:::

**3.** Why does traversing a matrix with the wrong loop order hurt much more for a 4000 × 4000 matrix than for a 40 × 40 one?

:::answer Answer
A 40 × 40 `Float64` matrix is 12.8 KB and fits entirely in the L1 cache: once loaded, every element is a fast cache hit whatever the order. A 4000 × 4000 matrix is 128 MB, far larger than any cache: with the wrong order, consecutive accesses are 32 KB apart, so each touches a new cache line, and by the time the loop comes back to use the other seven values in that line it has been evicted, so almost every access goes to main memory (~100 ns instead of ~1 ns). The prefetcher also can't predict a large stride as well as sequential access.
:::

## Module project: streaming statistics in constant memory

**Goal.** Process a large stream of measurements without ever holding it all in memory. Build a `StreamStats` object that is fed values in chunks and maintains, in O(1) memory:

1. count, mean and variance with **Welford's algorithm** (numerically stable, one pass);
2. minimum and maximum;
3. a fixed-bin **histogram** over a known range, with under- and overflow counters;
4. a reservoir sample of 1000 values (uniform over the whole stream) for later inspection.

Generate 20 million values in chunks of 100 000 with a reusable buffer, feed them, and compare memory and results with the naive approach of collecting everything into one array (done on a smaller stream so it fits).

:::answer Full solution with line-by-line explanation
```julia
using Random, Statistics, Printf

mutable struct StreamStats
    n::Int
    mean::Float64
    m2::Float64                      # sum of squared deviations (Welford)
    min::Float64
    max::Float64
    lo::Float64
    hi::Float64
    counts::Vector{Int}
    under::Int
    over::Int
    reservoir::Vector{Float64}
    rng::Xoshiro
end

StreamStats(lo, hi, nbins; sample=1000, seed=0) =
    StreamStats(0, 0.0, 0.0, Inf, -Inf, lo, hi, zeros(Int, nbins), 0, 0,
                Float64[], Xoshiro(seed))

function update!(s::StreamStats, x::Float64)
    s.n += 1
    δ = x - s.mean
    s.mean += δ / s.n
    s.m2 += δ * (x - s.mean)                       # Welford: uses the old and the new mean
    s.min = min(s.min, x)
    s.max = max(s.max, x)
    if x < s.lo
        s.under += 1
    elseif x >= s.hi
        s.over += 1
    else
        nb = length(s.counts)
        @inbounds s.counts[1 + floor(Int, (x - s.lo) / (s.hi - s.lo) * nb)] += 1
    end
    k = length(s.reservoir)                        # reservoir sampling (Algorithm R)
    if k < 1000
        push!(s.reservoir, x)
    else
        j = rand(s.rng, 1:s.n)
        j <= k && (@inbounds s.reservoir[j] = x)
    end
    return s
end

function update!(s::StreamStats, chunk::AbstractVector{Float64})
    for x in chunk
        update!(s, x)
    end
    return s
end

variance(s::StreamStats) = s.m2 / (s.n - 1)

# ---- a data source that fills a caller-provided buffer ----
function next_chunk!(buf, rng)
    randn!(rng, buf)
    @. buf = 3.0 + 1.5 * buf                      # mean 3, standard deviation 1.5
    return buf
end

function run_streaming(total, chunk; seed=42)
    rng = Xoshiro(seed)
    buf = Vector{Float64}(undef, chunk)          # the only large allocation
    s = StreamStats(-3.0, 9.0, 24)
    for _ in 1:(total ÷ chunk)
        update!(s, next_chunk!(buf, rng))
    end
    return s
end

function run_naive(total, chunk; seed=42)
    rng = Xoshiro(seed)
    all = Float64[]
    for _ in 1:(total ÷ chunk)
        append!(all, next_chunk!(Vector{Float64}(undef, chunk), rng))
    end
    return mean(all), var(all), extrema(all), length(all)
end

run_streaming(10^5, 10^4); run_naive(10^5, 10^4)              # compile
big = 20_000_000
st = @timed run_streaming(big, 100_000)
s = st.value
@printf("streaming %d values: %.2f s, %.1f MiB allocated in total, state size %.1f KiB\n",
        s.n, st.time, st.bytes / 2^20, Base.summarysize(s) / 1024)
@printf("  mean %.5f (3)   std %.5f (1.5)   min %.3f   max %.3f\n", s.mean, sqrt(variance(s)), s.min, s.max)

small = 2_000_000
nv = @timed run_naive(small, 100_000)
sm = run_streaming(small, 100_000)
@printf("naive on %d values: %.1f MiB allocated (grows with the data)\n", small, nv.bytes / 2^20)
@printf("  same data: mean %.12f vs %.12f, variance %.12f vs %.12f\n",
        nv.value[1], sm.mean, nv.value[2], variance(sm))

println("\nhistogram of the 20 million values (each # ≈ 1% of the stream):")
edges = range(s.lo, s.hi; length=length(s.counts) + 1)
for (k, c) in enumerate(s.counts)
    @printf("  [%5.1f, %5.1f) %s\n", edges[k], edges[k+1], "#"^round(Int, 100c / s.n))
end
@printf("  under %d, over %d;  reservoir: %d values, mean %.3f\n",
        s.under, s.over, length(s.reservoir), mean(s.reservoir))
```

**Welford's algorithm.** The textbook formula var = (Σx² − n x̄²)/(n − 1) subtracts two huge, nearly equal numbers and loses most of its digits for large n (catastrophic cancellation, Module 2). Welford's update keeps the running mean and the running sum of squared deviations `m2`, each updated with quantities of normal size, and is accurate in one pass. The comparison with `Statistics.var` on the 2-million-value stream agrees to about 12 digits.

**Constant memory.** The streaming version allocates one 100 000-element buffer, reused for every chunk (`next_chunk!` fills it in place with `randn!` and a fused broadcast), plus a fixed-size state object of about 15 KiB. Twenty million values pass through without ever existing at once. The naive version must hold every value and keeps reallocating as `append!` grows its vector: its memory grows linearly with the data, which is why it runs here on a ten times smaller stream.

**Histogram and reservoir.** Binning maps x to `1 + floor((x − lo)/(hi − lo) × nbins)`, with values outside the range counted separately rather than silently dropped. **Reservoir sampling** keeps a uniform random sample of fixed size from a stream of unknown length: the n-th value replaces a random reservoir slot with probability 1000/n, so at every moment each value seen so far is in the sample with equal probability.

**Types.** `update!` has two methods, for a single value and for a chunk, and both are type-stable (the struct's fields are concretely typed), so the inner loop runs without allocation; `StreamStats` is mutable because its state changes with every value.
:::
