# Cheat sheet

The essentials of the whole course on one page. Each section links back to its module.

## Running Julia ([Module 1](modules/01-how-julia-works.html), [Module 12](modules/12-modules-packages-projects.html), [Module 29](modules/29-julia-in-practice.html))

| Purpose | Command |
|---|---|
| run a script | `julia script.jl arg1 arg2` (arguments in `ARGS`) |
| use a project environment | `julia --project=. script.jl` |
| threads | `julia -t auto` or `julia -t 4` (`Threads.nthreads()`) |
| bounds checking everywhere | `julia --check-bounds=yes` |
| REPL modes | `?` help · `]` packages · `;` shell · Backspace returns |
| package manager | `] activate .` · `add Pkg` · `rm Pkg` · `up` · `st` · `instantiate` · `test` |
| interactive development | `using Revise; includet("file.jl")` |
| introspection | `@which f(x)` · `methods(f)` · `@edit f(x)` · `@code_warntype f(x)` · `@code_llvm f(x)` |

## Values and types ([Module 2](modules/02-numbers-types-variables.html), [Module 8](modules/08-the-type-system.html))

```julia norun
x = 42              # Int64 (wraps on overflow!)        big(2)^100, widemul, Int128
y = 3.0             # Float64                           1e-3, 2.5f0 (Float32), NaN, Inf
z = 2 + 3im         # Complex{Int64}                     abs(z), angle(z), conj(z), cis(θ)
r = 3 // 4          # Rational{Int64}
c = 'λ'; s = "αβγ"  # Char, String (UTF-8: use eachindex/nextind, not byte arithmetic)
typeof(x), sizeof(x), typemax(Int), eps(1.0), x isa Integer, Float64 <: Real
convert(Float64, 3) # 3.0      Int(3.0) # 3      round(Int, 2.7) # 3      parse(Int, "17")
3 / 2 # 1.5   3 ÷ 2 # 1   3 % 2 # 1   2^10   √2   x ≈ y   isapprox(a, b; atol=1e-12)
const C = 299_792_458        # typed global constant
```

## Control flow and functions ([Module 3](modules/03-control-flow-and-functions.html), [Module 13](modules/13-functional-programming.html))

```julia norun
if a < b; …; elseif a == b; …; else; …; end         cond ? x : y        a && f()    a || error("…")
for i in 1:n, j in 1:m … end     for (k, v) in pairs(d)     for (i, x) in enumerate(v)     while …; break; continue
f(x, y=1; scale=2.0) = scale * (x + y)                # positional default, keyword argument
g(xs...) = sum(xs)                                     # varargs;  g(v...) splats
h = x -> x^2                                           # anonymous function
map(h, v); filter(iseven, v); reduce(+, v); mapreduce(abs2, +, v); foldl(op, v; init=0)
sort(v; by=abs, rev=true); sum(f, v); count(p, v); any(p, v); all(p, v); findfirst(p, v)
v |> sort |> unique;  (sqrt ∘ abs)(-4);  f.(v)  (broadcast);  do-blocks: map(v) do x … end
```

## Collections and arrays ([Module 5](modules/05-collections.html), [Module 6](modules/06-arrays-in-depth.html), [Module 16](modules/16-memory-and-allocation.html))

| Task | Code |
|---|---|
| vector, matrix, range | `[1, 2, 3]`, `[1 2; 3 4]`, `zeros(n, m)`, `fill(0.0, n)`, `1:2:9`, `range(0, 1; length=11)` |
| comprehension | `[i^2 for i in 1:n if isodd(i)]`, `[f(i, j) for i in 1:n, j in 1:m]` |
| grow / shrink | `push!`, `append!`, `pop!`, `insert!`, `deleteat!`, `resize!`, `sizehint!` |
| size and shape | `length`, `size(A, 1)`, `ndims`, `axes`, `eachindex`, `reshape(A, m, :)`, `vec`, `permutedims` |
| slices copy, views don't | `A[:, j]` copies · `@view A[:, j]` / `@views` share memory |
| fused broadcasting | `@. y = a * x + y` (in place, no temporaries) |
| column-major order | loop `for j in axes(A, 2), i in axes(A, 1)` (inner index first) |
| dictionaries and sets | `Dict("a" => 1)`, `get(d, k, default)`, `get!(d, k, v)`, `haskey`, `keys`, `values`, `Set`, `∪ ∩ ⊆` |
| tuples and named tuples | `(1, "a")`, `(x=1, y=2)`, `t.x`, destructuring `a, b = t`, `(; x, y) = nt` |

## Types and dispatch ([Module 7](modules/07-composite-types.html), [Module 9](modules/09-multiple-dispatch.html), [Module 10](modules/10-interfaces-and-generic-programming.html))

```julia norun
struct Point{T<:Real}             # immutable, parametric, isbits if T is
    x::T
    y::T
end
mutable struct Counter; n::Int; end
abstract type Shape end
struct Circle <: Shape; r::Float64; end
area(c::Circle) = π * c.r^2                          # a method for one type
Base.:+(a::Point, b::Point) = Point(a.x + b.x, a.y + b.y)     # extend Base for your type
Base.show(io::IO, p::Point) = print(io, "(", p.x, ", ", p.y, ")")
(c::Circle)(θ) = (c.r * cos(θ), c.r * sin(θ))          # callable struct
Base.iterate, Base.length, Base.getindex, Base.size   # implement interfaces → generic code just works
promote_rule(::Type{MyNum}, ::Type{<:Real}) = MyNum   # + convert: mixed arithmetic
```

## Errors ([Module 11](modules/11-error-handling.html))

```julia norun
throw(ArgumentError("n must be positive"))      error("message")      @assert cond "message"
try … catch err; err isa DomainError && …; rethrow(); finally … end
struct MyError <: Exception; msg::String; end;  Base.showerror(io::IO, e::MyError) = print(io, e.msg)
tryparse(Float64, s) === nothing                  # no exception for expected failures
```

## Performance ([Module 14](modules/14-how-julia-compiles.html), [Module 15](modules/15-writing-fast-julia.html), [Module 16](modules/16-memory-and-allocation.html))

| Rule | How to check |
|---|---|
| put hot code in functions; no non-`const` globals | time inside vs outside a function |
| type stability: one concrete return type, variables don't change type | `@code_warntype f(x)`, `@inferred f(x)` (Test) |
| concrete containers and fields (`Vector{Float64}`, `struct S{T}; x::T; end`) | `isconcretetype(eltype(v))` |
| no allocation in inner loops: views, in-place `.=`, `mul!`, `ldiv!`, preallocated buffers | `@allocated`, `@time` |
| measure after compiling | call once, then `@time` / `@elapsed`; BenchmarkTools `@btime` |
| `@inbounds`, `@simd`, `@fastmath` only after correctness is proven | compare results |
| small fixed-size data: tuples / StaticArrays | allocation count |
| parallelise the outermost independent work | `Threads.@spawn`, chunk → compute → combine |

## Parallel computing ([Module 18](modules/18-parallel-and-concurrent-computing.html))

```julia norun
t = Threads.@spawn work(x); fetch(t)                         # a task on any thread
Threads.@threads for i in 1:n … end                           # split a loop (each i writes its own slot!)
chunks = Iterators.partition(xs, cld(length(xs), Threads.nthreads()))
sum(fetch, [Threads.@spawn sum(f, c) for c in chunks])        # race-free parallel reduction
a = Threads.Atomic{Int}(0); Threads.atomic_add!(a, 1)         # atomics;  lock(lk) do … end
ch = Channel{Int}(32); put!(ch, x); take!(ch); @sync for …; @async …; end
rng = Xoshiro(seed + chunk)                                    # reproducible per-chunk random streams
```

## Scientific computing ([Modules 19–24](modules/19-linear-algebra.html))

| Task | Code |
|---|---|
| linear system | `A \ b` (never `inv(A) * b`); reuse `F = lu(A)` / `cholesky(A)` / `qr(A)`, then `F \ b` |
| structure | `Diagonal`, `Tridiagonal`, `SymTridiagonal`, `Symmetric`, `Hermitian`, `UpperTriangular`, `I` |
| eigen, SVD | `eigen(Hermitian(H))`, `eigvals(T, 1:k)`, `svd(A)`, `svdvals`, `cond(A)`, `opnorm(A)` |
| least squares | `A \ y` with a tall `A` (QR) |
| in place | `mul!(C, A, B, α, β)`, `ldiv!(F, b)`, `lu!`, `cholesky!` |
| sparse | `sparse(I, J, V, m, n)`, `spdiagm(0 => d, 1 => e)`, `kron`, `nnz`, `findnz`, `cholesky(A)` (CHOLMOD) |
| iterative | CG / GMRES with Krylov.jl; Lanczos / ARPACK / KrylovKit for a few eigenvalues |
| random numbers | `rng = Xoshiro(seed)`, `rand(rng)`, `randn(rng, n)`, `randexp`, `shuffle`, `randperm` |
| statistics | `mean`, `median`, `std`, `var`, `quantile(x, p)`, `cov`, `cor`, `skipmissing` |
| error bars | `std(x)/sqrt(n)` for independent samples; binning for correlated (MCMC, MD) data |
| ODEs | RK4 / adaptive RK, implicit for stiff, Verlet for Hamiltonian; DifferentialEquations.jl in practice |
| derivatives | dual numbers / ForwardDiff (few inputs), reverse mode / Enzyme, Zygote (many inputs); complex step |
| optimisation | BFGS, Levenberg–Marquardt; Optim.jl, LsqFit.jl, JuMP |

## Data and files ([Module 25](modules/25-data-files-and-dates.html))

```julia norun
open(path, "w") do io; println(io, x); end          read(path, String)      for line in eachline(path) … end
readdlm(path, ','; header=true); writedlm(path, A, ',')              # DelimitedFiles
TOML.parsefile("config.toml"); TOML.print(io, dict)                  # configuration
write(io, A); read!(io, B); Mmap.mmap(io, Matrix{Float64}, dims)     # raw binary, exact
serialize(path, obj); deserialize(path)                              # same-project checkpoints only
bytes2hex(open(sha256, path))                                        # SHA, integrity
missing, ismissing, skipmissing, coalesce.(x, 0.0)
Date(2026, 12, 20) + Month(1); DateTime(s, dateformat"yyyy-mm-dd HH:MM"); floor(t, Hour)
```

## Calling other languages ([Module 26](modules/26-interoperability.html))

```julia norun
ccall(:strlen, Csize_t, (Cstring,), "hi")                  @ccall lib.f(x::Cdouble, v::Ptr{Cdouble})::Cint
r = Ref{Cint}(0)  # output argument   GC.@preserve obj …   unsafe_wrap(Array, ptr, n; own=true)
@cfunction(f, Cint, (Ptr{Cdouble}, Ptr{Cdouble}))          # Julia callback for C
Fortran: pass everything by reference (Ref{T}), symbol names like :dgemv_, hidden CHARACTER lengths
run(`cmd $arg`); read(`cmd`, String); pipeline(a, b)       # external programs, no shell
PythonCall.jl · RCall.jl · CxxWrap.jl
```

## Testing and practice ([Module 29](modules/29-julia-in-practice.html))

```julia norun
using Test
@testset "name" begin
    @test f(1) == 2
    @test g(x) ≈ 1.0 atol=1e-10
    @test_throws ArgumentError f(-1)
    @test @inferred(f(1.0)) isa Float64
    @test_logs (:warn, r"pattern") h()
end
@debug "details" x; @info "progress" k; @warn "suspicious" value
```
