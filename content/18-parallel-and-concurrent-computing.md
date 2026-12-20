---
title: Parallel and Concurrent Computing
part: Part III · Performance
focus: ★★★ Core
time: 9 h
summary: Concurrency versus parallelism; tasks (lightweight threads), @async, @sync, fetch and wait; channels and the producer–consumer pattern; multithreading with Threads.@threads and Threads.@spawn, scheduling, and task-based chunked reductions; data races, atomics, locks, and why "don't share" beats both; thread-safety pitfalls (threadid-indexed buffers, false sharing, BLAS threads); reproducible parallel random numbers; Amdahl's law and measuring speed-up; distributed computing with Distributed (addprocs, pmap, @distributed) and an overview of MPI and GPUs. Project: a reproducible parallel Monte Carlo engine that estimates π and the volume of high-dimensional balls, with measured speed-up.
---

Modern computers have many cores, and a single-threaded program uses one of them. Julia supports three levels of parallelism with one coherent model: **tasks** for concurrency within a thread, **multithreading** for shared-memory parallelism across cores, and **distributed computing** across processes and machines. This module focuses on tasks and threads, which every laptop can use, and the discipline that keeps parallel programs correct.

The examples marked "multithreaded" use several threads when there are several. The online runner gives each program **one thread**, so they run correctly there but without a speed-up, and the data race in 18.3 can't show itself. Copy them to your own machine and start Julia with `julia -t auto` (one thread per core) or `julia -t 4` to see the parallel behaviour.

## 18.1 Tasks: concurrency

A **task** (also called a coroutine or green thread) is a computation that can be suspended and resumed. Tasks let a program do several things *concurrently*, for example wait for several downloads at once, without them running simultaneously:

```julia
function fetch_data(name, delay)
    sleep(delay)                         # stands in for waiting on a network or a disk
    return "$name (after $(delay)s)"
end

t0 = time()
results = map(n -> fetch_data(n, 0.3), ["a", "b", "c"])          # one after another
println("sequential: ", round(time() - t0; digits=2), " s  ", results)

t0 = time()
tasks = [(@async fetch_data(n, 0.3)) for n in ["a", "b", "c"]]  # start all three
results = fetch.(tasks)                                           # wait for each result
println("concurrent: ", round(time() - t0; digits=2), " s  ", results)

t0 = time()
@sync for n in 1:5                    # @sync waits for every @async inside it
    @async (sleep(0.2); print(n, " "))
end
println("\n@sync block: ", round(time() - t0; digits=2), " s")
```

While a task waits (in `sleep`, I/O, or `wait`), it **yields** and others run, so three 0.3-second waits overlap into one. `@async` creates and schedules a task; `fetch(t)` waits for it and returns its value (rethrowing its exception, if any); `@sync` waits for all tasks started lexically inside it. Tasks are cheap (a few kilobytes each), so thousands are fine.

### Channels

A **Channel** is a thread-safe queue that tasks use to pass values: the standard producer–consumer pattern.

```julia
function producer(ch::Channel, n)
    for k in 1:n
        put!(ch, k^2)                   # blocks if the channel is full
    end
end                                     # the do-block form closes the channel at the end

squares = Channel{Int}(4) do ch         # a buffered channel of capacity 4, fed by a task
    producer(ch, 10)
end
total = 0
for x in squares                        # iterate until the channel is closed and empty
    global total += x
end
println("sum of squares 1..10 = ", total)

jobs = Channel{Int}(32)
results = Channel{Tuple{Int,Int}}(32)
for w in 1:3                            # three worker tasks share one job queue
    errormonitor(@async begin
        for j in jobs
            put!(results, (w, j * j))
            yield()                     # let the other workers take a turn
        end
    end)
end
foreach(j -> put!(jobs, j), 1:9); close(jobs)
got = [take!(results) for _ in 1:9]
println(sort(last.(got)), "  handled by workers ", sort(unique(first.(got))))
```

`put!` adds a value and `take!` removes one, blocking when the channel is full or empty; iterating over a channel takes values until it is closed. `errormonitor(task)` makes sure an exception in a background task is printed instead of silently killing the task.

## 18.2 Multithreading: parallelism

Tasks become truly **parallel** when they run on several operating-system threads at once. Julia starts with one thread unless told otherwise: `julia -t 4`, `julia -t auto`, or the `JULIA_NUM_THREADS` environment variable.

```julia threads
using Base.Threads
println("threads: ", nthreads())
function busy(n)                        # CPU-bound work
    s = 0.0
    for k in 1:n
        s += sin(k) * cos(k)
    end
    return s
end
busy(10)
n = 10_000_000
t1 = @elapsed s1 = busy(n) + busy(n)
t2 = @elapsed begin
    a = @spawn busy(n)                  # runs on any available thread
    b = @spawn busy(n)
    s2 = fetch(a) + fetch(b)
end
println("serial: ", round(t1; digits=3), " s   two spawned tasks: ", round(t2; digits=3), " s   same: ", s1 == s2)
```

`Threads.@spawn` creates a task that may run on any thread, in parallel with the current one. The two independent computations run simultaneously when two threads and two cores are available, so the time roughly halves. (Online, with one thread, the two timings come out about equal: the tasks take turns.)

For loops whose iterations are independent, `Threads.@threads` splits the iteration range among the threads:

```julia threads
using Base.Threads
results = zeros(16)
@threads for i in 1:16
    results[i] = sum(sin(k * i) for k in 1:200_000)     # each iteration writes its own slot
end
println(round.(results[1:4]; digits=4))
owner = zeros(Int, 16)
@threads :static for i in 1:16
    owner[i] = threadid()                                # :static: fixed contiguous blocks per thread
end
println("which thread ran each iteration (:static): ", owner)
```

Each iteration writes only its own `results[i]`, so there is no conflict. The default `:dynamic` schedule hands out chunks to whichever thread is free (better when iterations take unequal time); `:static` gives each thread one contiguous block.

### Parallel reductions: chunk, then combine

The idiomatic way to parallelise a reduction is to split the data into chunks, reduce each chunk in its own task, and combine the partial results:

```julia threads
using Base.Threads
function psum(f, xs; ntasks=nthreads())
    chunks = Iterators.partition(xs, cld(length(xs), ntasks))
    tasks = map(chunks) do chunk
        @spawn sum(f, chunk)             # each task returns its own partial sum
    end
    return sum(fetch, tasks)
end
xs = rand(10_000_000)
f(x) = sqrt(x) * exp(-x)
psum(f, xs); sum(f, xs)
t_serial = @elapsed r1 = sum(f, xs)
t_par = @elapsed r2 = psum(f, xs)
println("serial ", round(t_serial * 1e3; digits=1), " ms, parallel ", round(t_par * 1e3; digits=1),
        " ms, speed-up ×", round(t_serial / t_par; digits=2), ", results agree: ", r1 ≈ r2)
```

Nothing is shared except the read-only input, so no synchronisation is needed. This "split–compute–combine" structure (the `mapreduce` of Module 13 with an associative operator) is the most important pattern in parallel programming.

## 18.3 Data races and how to avoid them

A **data race** occurs when two threads access the same memory at the same time and at least one writes. The result depends on timing and is usually wrong:

```julia threads
using Base.Threads
function racy_count(n)
    counter = Ref(0)
    @threads for i in 1:n
        counter[] += 1                  # read, add, write: not atomic!
    end
    return counter[]
end
function atomic_count(n)
    counter = Atomic{Int}(0)
    @threads for i in 1:n
        atomic_add!(counter, 1)         # an indivisible read-modify-write
    end
    return counter[]
end
function locked_count(n)
    counter = Ref(0)
    lk = ReentrantLock()
    @threads for i in 1:n
        lock(lk) do
            counter[] += 1              # only one thread at a time in here
        end
    end
    return counter[]
end
function chunked_count(n)               # no shared state at all
    chunks = Iterators.partition(1:n, cld(n, nthreads()))
    return sum(fetch, [(@spawn length(c)) for c in chunks])
end
n = 1_000_000
println("racy:    ", racy_count(n), "   (expected $n; with several threads usually less, different every run)")
for f in (atomic_count, locked_count, chunked_count)
    f(10)
    t = @elapsed r = f(n)
    println(rpad(string(f), 14), r, "  in ", round(t * 1e3; digits=2), " ms")
end
```

`counter[] += 1` is three steps (load, add, store); when two threads interleave them, one increment is lost. Three remedies:

- **Atomics** (`Threads.Atomic`, `atomic_add!`, or `@atomic` fields in structs) make a single read-modify-write indivisible. Fast for one counter, but every thread still fights over the same memory.
- **Locks** (`ReentrantLock` with `lock(lk) do … end`) protect a whole block of code. General but slow if contended: threads wait for each other.
- **Not sharing**: give each task its own data and combine at the end. This is the fastest and the simplest to get right, and it should be your default.

:::quiz multi
Which of these parallel loops are free of data races? (Select all that apply.)
- [x] `@threads for i in eachindex(x); y[i] = 2x[i]; end`
- [ ] `@threads for i in 1:n; total += v[i]; end` with a shared variable `total`
- [x] `@threads for i in 1:n; a = Atomic ... atomic_add!(acc, v[i]); end` with `acc` an `Atomic{Float64}`
- [ ] `@threads for x in data; push!(results, f(x)); end` with a shared `Vector` `results`
- [x] spawning one task per chunk, each returning its own partial sum, and adding the fetched results
> Writing to distinct elements `y[i]` is safe. Updating a shared variable or pushing into a shared vector from several threads is a race (`push!` may even corrupt the vector when it resizes). Atomic operations and per-chunk partial results are safe.
:::

### Pitfalls

- **Don't index per-thread buffers with `threadid()`.** Since Julia 1.7, a task can migrate between threads while it runs, so `buffers[threadid()]` may be shared by two tasks. Allocate a buffer per *task* (per chunk) instead.
- **False sharing:** threads writing to different variables that sit on the same 64-byte cache line slow each other down dramatically, because the line bounces between cores. Accumulate in a local variable and write the result once.
- **Nested parallelism with BLAS:** linear algebra already uses its own threads (`LinearAlgebra.BLAS.get_num_threads()`). Running many threaded matrix operations from many Julia threads oversubscribes the cores; set `BLAS.set_num_threads(1)` in that case.
- **Thread-safety of libraries:** most of Base is safe for reading shared data from several threads, but mutating shared containers (`Dict`, `Vector` resize) is not.

## 18.4 Random numbers in parallel

Random number generation needs care: sharing one generator between tasks is a race, and the results should not depend on how many threads you happen to use. Give each **task** (chunk) its own generator, seeded deterministically from the chunk number:

```julia threads
using Base.Threads, Random
function mc_pi(nsamples; nchunks=8, seed=2024)
    per = cld(nsamples, nchunks)
    tasks = map(1:nchunks) do c
        @spawn begin
            rng = Xoshiro(seed + c)            # an independent, reproducible stream per chunk
            hits = 0
            for _ in 1:per
                x, y = rand(rng), rand(rng)
                hits += x^2 + y^2 <= 1
            end
            hits
        end
    end
    return 4 * sum(fetch, tasks) / (per * nchunks)
end
println(mc_pi(10_000_000), "  ", mc_pi(10_000_000), "  (same seed → same answer, whatever the number of threads)")
println("error: ", abs(mc_pi(10_000_000) - π))
```

Because the work is divided into a fixed number of chunks with fixed seeds, the result is identical on 1 or 64 threads; only the time changes. (Julia's default generator is also task-local and safe to use from many tasks, but its streams depend on how tasks are created, so explicit per-chunk generators are the way to get reproducible results.)

## 18.5 How much faster can it get?

If a fraction p of a program's run time can be parallelised perfectly over N cores, the speed-up is at most

S(N) = 1 / ((1 − p) + p / N)     (**Amdahl's law**).

With p = 0.95, even infinitely many cores give at most 20×: the serial 5 % dominates. Explore it:

:::widget amdahl
:::

Measured speed-ups are usually lower still, because of overheads: creating tasks, memory bandwidth shared by all cores (memory-bound loops such as a simple sum scale poorly), load imbalance, and synchronisation. Always measure, and parallelise the **outermost** level of independent work you have (whole simulations, parameter values, files) before trying to parallelise inner loops.

:::quiz single
A program spends 30 s in an embarrassingly parallel loop and 10 s in serial file reading. What is the best possible run time on 8 cores, and the speed-up?
- [ ] 5 s, a speed-up of 8×
- [x] 13.75 s, a speed-up of about 2.9×
- [ ] 10 s, a speed-up of 4×
- [ ] 30 s, because file reading can't be parallelised
> The parallel part takes at best 30/8 = 3.75 s, but the 10 s of serial work remains: 13.75 s in total, versus 40 s originally, about 2.9×. Here the next improvement is to speed up (or overlap, with tasks) the file reading, not to add cores.
:::

## 18.6 Distributed computing, MPI and GPUs

Threads share one process's memory. For more cores than one machine has, or for isolation, Julia's **Distributed** standard library runs code in several Julia **processes** (on one machine or many) that communicate by messages:

```julia norun
using Distributed
addprocs(4)                                  # start 4 worker processes (or on a cluster: addprocs(SlurmManager(64)))
@everywhere function simulate(seed)          # define the function on every worker
    rng = Random.Xoshiro(seed)
    return sum(rand(rng) for _ in 1:10^7)
end
results = pmap(simulate, 1:100)              # distribute 100 jobs over the workers, dynamically
total = @distributed (+) for i in 1:10^8     # a parallel reduction over processes
    sin(i)^2
end
r = remotecall_fetch(sum, 2, rand(10))       # call a function on worker 2 and fetch the result
```

Each worker is a separate process with its own memory, so data must be sent to it explicitly (which costs time), but there are no data races. `pmap` is ideal for many independent, substantial jobs, such as a parameter sweep.

Two further ecosystems are worth knowing:

- **MPI.jl** wraps the Message Passing Interface used by every large simulation code on supercomputers (`MPI.Allreduce`, domain decomposition). Julia programs using MPI.jl run on hundreds of thousands of cores.
- **GPU computing**: CUDA.jl (NVIDIA), AMDGPU.jl, oneAPI.jl and Metal.jl let you write GPU kernels *in Julia*, and `CuArray`s support broadcasting and most array operations directly: `y .= a .* x .+ y` on `CuArray`s runs on the GPU. KernelAbstractions.jl writes one kernel for all vendors and for CPU threads.

```julia norun
using CUDA
x = CUDA.rand(10^8); y = CUDA.rand(10^8)
y .= 2f0 .* x .+ y                 # one fused GPU kernel, generated from the broadcast expression
s = sum(abs2, x)                   # reductions run on the GPU too
```

## Exercises

:::exercise A parallel map-reduce
Write `pmapreduce(f, op, xs; ntasks=Threads.nthreads())` that splits `xs` into `ntasks` chunks of nearly equal size, reduces each chunk with `mapreduce(f, op, chunk)` in its own task created with `Threads.@spawn`, and combines the partial results with `reduce(op, …)`. It must give the same result as `mapreduce(f, op, xs)` for associative `op` (up to floating-point rounding), work for any `ntasks >= 1` (including more tasks than elements), and throw an `ArgumentError` for an empty `xs`.

```julia starter
pmapreduce(f, op, xs; ntasks=Threads.nthreads()) = mapreduce(f, op, xs[1:1])
```

```julia solution
function pmapreduce(f, op, xs; ntasks=Threads.nthreads())
    isempty(xs) && throw(ArgumentError("pmapreduce over an empty collection"))
    ntasks >= 1 || throw(ArgumentError("ntasks must be ≥ 1"))
    chunk_size = cld(length(xs), ntasks)
    tasks = [Threads.@spawn mapreduce(f, op, chunk) for chunk in Iterators.partition(xs, chunk_size)]
    return reduce(op, fetch.(tasks))
end
```

```julia tests
xs = rand(100_000)
@check_close pmapreduce(x -> x^2, +, xs) mapreduce(x -> x^2, +, xs) 1e-8
@check_eq pmapreduce(identity, max, xs; ntasks=7) maximum(xs)
@check_eq pmapreduce(x -> 2x, +, 1:10; ntasks=3) 110
@check_eq pmapreduce(identity, +, 1:5; ntasks=20) 15
@check_eq pmapreduce(identity, +, [42]; ntasks=4) 42
@check_eq pmapreduce(string, *, ["a", "b", "c", "d"]; ntasks=2) "abcd"
@check_throws ArgumentError pmapreduce(identity, +, Int[])
check_done()
```

**Line by line.** `cld` rounds the chunk size up, so `Iterators.partition` produces at most `ntasks` chunks, none empty, even when there are more tasks than elements (then each chunk has one element). Each chunk gets a task that computes its partial result with the ordinary serial `mapreduce`; `fetch.(tasks)` waits for all of them and collects the partial results **in chunk order**, so even a non-commutative but associative operation such as string concatenation gives the right answer. The empty case is rejected explicitly because `reduce` of no partial results has no answer without an `init`. With one thread the tasks simply run one after another, so the function is correct (if not faster) everywhere; the online runner tests it that way.
:::

:::exercise A race-free parallel histogram
Write `phistogram(data, edges; ntasks=4)` that counts how many values fall into each bin `[edges[k], edges[k+1])` (values outside `[first(edges), last(edges))` are ignored) and returns a `Vector{Int}` of length `length(edges) - 1`. Use `ntasks` tasks, each filling **its own** count vector, then add the vectors. `edges` is a sorted vector or range; use `searchsortedlast` to find the bin. The result must equal the serial histogram for any `ntasks`.

```julia starter
function phistogram(data, edges; ntasks=4)
    counts = zeros(Int, length(edges) - 1)
    Threads.@threads for x in data
        k = searchsortedfirst(edges, x)
        1 <= k < length(edges) && (counts[k] += 1)      # shared counts: a data race
    end
    return counts
end
```

```julia solution
function count_chunk(chunk, edges)
    counts = zeros(Int, length(edges) - 1)
    for x in chunk
        k = searchsortedlast(edges, x)
        1 <= k < length(edges) && (counts[k] += 1)
    end
    return counts
end

function phistogram(data, edges; ntasks=4)
    chunks = Iterators.partition(data, cld(length(data), ntasks))
    tasks = [Threads.@spawn count_chunk(c, edges) for c in chunks]
    return sum(fetch.(tasks))                 # element-wise sum of the partial histograms
end
```

```julia tests
data = randn(200_000)
edges = -3:0.5:3
serial = [count(x -> edges[k] <= x < edges[k+1], data) for k in 1:length(edges)-1]
@check_eq phistogram(data, edges) serial
@check_eq phistogram(data, edges; ntasks=1) serial
@check_eq phistogram(data, edges; ntasks=13) serial
@check_eq phistogram([0.0, 1.0, 2.0, 3.0], [0.0, 1.0, 2.0, 3.0]) [1, 1, 1]
@check_eq sum(phistogram(data, edges)) count(x -> -3 <= x < 3, data)
@check phistogram(data, edges) isa Vector{Int}
check_done()
```

**Line by line.** The serial work is isolated in `count_chunk`, which owns its `counts` vector, so no two tasks ever write to the same memory. `searchsortedlast(edges, x)` returns the index of the last edge ≤ x by binary search, which is the bin number for values inside the range; values below the first edge give 0 and values at or above the last edge give `length(edges)`, both excluded by the test `1 <= k < length(edges)`. `sum` over the fetched vectors adds them element-wise into the final histogram. The starter has two bugs. `searchsortedfirst` returns the first edge ≥ x, which puts most values one bin too high. The shared `counts[k] += 1` is a data race: with several threads it loses counts, but not on every run, so a test can't rely on catching it. That's why races are dangerous. Splitting the work by chunk is faster than a lock or atomics because the tasks never wait for each other.
:::

## Challenge questions

**1.** What is the difference between concurrency and parallelism, and which does `@async` give you?

:::answer Answer
Concurrency is structuring a program as several tasks whose lifetimes overlap, interleaving their progress (useful for waiting on many things at once: I/O, network, user input). Parallelism is executing computations simultaneously on several cores to finish CPU work faster. `@async` creates a task that runs on the same thread as its parent, interleaved at yield points (sleep, I/O, `wait`, `yield`): concurrency, no parallelism. `Threads.@spawn` creates a task that may run on another thread: parallelism (and concurrency).
:::

**2.** A threaded loop allocates a buffer per thread as `bufs = [zeros(n) for _ in 1:nthreads()]` and uses `bufs[threadid()]` inside `@threads`. Why can this be wrong in modern Julia, and what is the fix?

:::answer Answer
Since Julia 1.7, tasks can migrate between threads at yield points, and `@threads :dynamic` (the default) may run several tasks on one thread interleaved; therefore two tasks can observe the same `threadid()` while both are active, and share a buffer, causing a data race. (Also `threadid()` can exceed `nthreads()` with interactive threads.) The fix is to allocate buffers per task or per chunk: split the work into chunks explicitly, create one task per chunk with `@spawn`, and allocate the buffer inside the task (or pass a dedicated buffer to each task).
:::

**3.** Parallelising a simple `sum(x)` over a 10⁸-element array across 16 cores gives only a 3× speed-up. Why?

:::answer Answer
A sum does one addition per 8 bytes loaded, so it is limited by **memory bandwidth**, not by arithmetic: one core can nearly saturate the memory bus already, and all 16 cores share the same bus, so adding cores stops helping once bandwidth is exhausted. Compute-bound work (many operations per element, e.g. evaluating transcendental functions) scales much better. Other factors are task overhead and imbalance, but for streaming reductions bandwidth is the dominant limit.
:::

## Module project: a reproducible parallel Monte Carlo engine

**Goal.** Monte Carlo integration estimates an integral by averaging a function at random points; its error falls like 1/√N, so many samples are needed, and the samples are independent: ideal for parallelism. Build an engine that

1. splits N samples into a fixed number of chunks, each with its own `Xoshiro` generator seeded from (seed, chunk), so results are **identical for any number of threads**;
2. runs the chunks as tasks with `Threads.@spawn` and combines per-chunk sums of f and f² to report the estimate **and its standard error**;
3. estimates π (quarter circle) and the volume of the unit ball in 2, 5 and 10 dimensions, compared with the exact πᵈᐟ²/Γ(d/2 + 1);
4. measures the speed-up of the parallel version over a serial loop.

:::answer Full solution with line-by-line explanation
```julia threads
using Base.Threads, Random, Printf

struct MCResult
    estimate::Float64
    stderr::Float64
    n::Int
end

"Sum of f and f² over `n` random points in [0,1]^d, using its own generator."
function chunk_sums(f, d, n, rng)
    s = 0.0
    s2 = 0.0
    x = zeros(d)                               # one buffer per task, reused for every point
    for _ in 1:n
        rand!(rng, x)
        v = f(x)
        s += v
        s2 += v * v
    end
    return s, s2
end

function mc_integrate(f, d, N; nchunks=64, seed=1, parallel=true)
    per = cld(N, nchunks)
    run_chunk(c) = chunk_sums(f, d, per, Xoshiro(seed * 1_000_003 + c))   # (seed, chunk) → a distinct stream
    parts = parallel ? fetch.([(@spawn run_chunk(c)) for c in 1:nchunks]) : map(run_chunk, 1:nchunks)
    n = per * nchunks
    s = sum(first, parts)
    s2 = sum(last, parts)
    mean = s / n
    var = s2 / n - mean^2
    return MCResult(mean, sqrt(var / n), n)
end

# the unit ball in d dimensions, sampled in the cube [-1, 1]^d (volume 2^d)
in_ball(x) = sum(t -> (2t - 1)^2, x) <= 1 ? 1.0 : 0.0
exact_ball(d) = π^(d / 2) / gamma_half(d)
gamma_half(d) = iseven(d) ? factorial(d ÷ 2) : prod((k / 2 for k in 1:2:d))*sqrt(π)   # Γ(d/2 + 1)

println("threads: ", nthreads())
r = mc_integrate(x -> x[1]^2 + x[2]^2 <= 1 ? 4.0 : 0.0, 2, 4_000_000)
@printf("π ≈ %.5f ± %.5f   (true %.5f, error %.1f standard errors)\n",
        r.estimate, r.stderr, π, abs(r.estimate - π) / r.stderr)

for d in (2, 5, 10)
    res = mc_integrate(in_ball, d, 2_000_000)
    est, se = 2.0^d * res.estimate, 2.0^d * res.stderr
    @printf("volume of the %2d-ball ≈ %.4f ± %.4f   exact %.4f\n", d, est, se, exact_ball(d))
end

f(x) = exp(-sum(abs2, x))                                    # a smooth 5-D integrand
mc_integrate(f, 5, 1000); mc_integrate(f, 5, 1000; parallel=false)
ts = @elapsed rs = mc_integrate(f, 5, 4_000_000; parallel=false)
tp = @elapsed rp = mc_integrate(f, 5, 4_000_000; parallel=true)
@printf("\n∫ exp(-|x|²) over [0,1]^5 ≈ %.6f (exact %.6f)\n", rp.estimate, (sqrt(π) / 2 * 0.8427007929497149)^5)
@printf("serial %.3f s, parallel %.3f s: speed-up ×%.2f on %d threads; identical results: %s\n",
        ts, tp, ts / tp, nthreads(), rs.estimate == rp.estimate)
```

**Reproducibility.** Each chunk creates `Xoshiro(seed * 1_000_003 + c)`, a generator whose stream is determined by the seed and the chunk number alone (Xoshiro passes its integer seed through SHA-256, so neighbouring seeds give unrelated streams). The number of chunks is fixed (64), independent of the thread count, so the same samples are drawn in the same chunks whether they run on 1 thread or 64, and the serial and parallel results are bit-for-bit identical, which the last line checks. This is the property that makes parallel Monte Carlo results debuggable and publishable.

**Error bars.** Each chunk returns the sums of f and f², so the combined mean and variance give the **standard error** σ/√n: an estimate is only meaningful with its error bar. The π estimate typically lands within one or two standard errors of the true value, as it should.

**Physics of high dimensions.** The ball's volume is estimated as the fraction of the cube [−1, 1]ᵈ inside it times the cube's volume 2ᵈ. The exact values πᵈᐟ²/Γ(d/2 + 1) are 3.1416, 5.2638 and 2.5502 for d = 2, 5 and 10: in high dimensions almost all of a cube's volume lies in its corners, so the hit fraction (and the relative accuracy for a fixed number of samples) drops quickly, the curse of dimensionality in one table.

**Speed-up.** Each chunk does independent CPU-bound work with no shared state, the ideal case for threads: online, with one thread, there is none, but on a laptop with `julia -t auto` the speed-up grows with the number of cores until memory or the 64-chunk granularity limits it.
:::
