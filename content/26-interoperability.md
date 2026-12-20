---
title: Interoperability
part: Part V · Data and Interoperability
focus: ★★ Important
time: 7 h
summary: Using code written in other languages — calling C with ccall and @ccall (types, Cstring, Ref, pointers, return values); passing Julia functions to C as callbacks with @cfunction; memory ownership, unsafe_wrap, unsafe_load and GC.@preserve; structs with C layout; calling Fortran (pass by reference, name mangling, column-major arrays) with BLAS as a real example; building and loading your own C or Fortran shared library; binary dependencies as JLL packages; running external programs with Cmd objects and pipelines; Python, R and C++ interop through PythonCall.jl, RCall.jl and CxxWrap.jl; embedding Julia in C. Project: calling Fortran BLAS and the C library directly — ddot, daxpy and dgemv wrappers validated against Julia, and qsort on an array of C-compatible structs.
---

Julia was designed to call C and Fortran **without glue code**: no wrapper generator, no compilation step, no overhead beyond the call itself. This matters for scientific computing, where decades of optimised libraries (LAPACK, FFTW, GSL, MPI, vendor codes) are written in C and Fortran, and for your own legacy codes. This module shows how the calls work, how to avoid the classic memory mistakes, and how to reach Python, R and C++ as well.

The examples call functions that every system already has: the C standard library (libc, libm) and the BLAS library that ships with Julia.

## 26.1 Calling C with ccall

`ccall((name, library), ReturnType, (ArgTypes...), args...)` calls a C function. The types must match the C declaration exactly; Julia provides aliases with the C meaning: `Cint`, `Clong`, `Csize_t`, `Cdouble` (= `Float64`), `Cchar`, `Cstring` (a NUL-terminated `char*` made from a Julia `String`), `Ptr{T}`, `Cvoid`. Functions in libc or libm, which are already loaded into the process, can be named without a library.

```julia
# double sin(double x);            from libm
println(ccall(:sin, Cdouble, (Cdouble,), 1.0), "  ", sin(1.0))
# size_t strlen(const char *s);    from libc
println(ccall(:strlen, Csize_t, (Cstring,), "hello, world"))
# The @ccall macro reads like the C prototype:
println(@ccall strlen("Julia"::Cstring)::Csize_t)
# int abs(int);  long labs(long);
println(@ccall(abs((-42)::Cint)::Cint), "  ", @ccall(labs((-7)::Clong)::Clong))
# char *getenv(const char *name);  returns NULL if unset, so check before converting
p = @ccall getenv("HOME"::Cstring)::Cstring
println(p == C_NULL ? "HOME not set" : "HOME = " * unsafe_string(p))
```

Julia converts each argument to the declared type (`Base.cconvert` then `Base.unsafe_convert`), so passing a `String` where `Cstring` is declared works, and a `String` containing a NUL byte raises an error instead of being silently truncated. The return value is converted back: a `Csize_t` arrives as a `UInt64`, and a `Cstring` or `Ptr{Cchar}` has to be copied into a Julia `String` with `unsafe_string`, after checking for `C_NULL`. The word "unsafe" marks every operation where Julia can't check that a pointer is valid.

A wrong signature doesn't produce an error message: it produces wrong numbers or a crash, exactly as in C. Always copy the types from the library's header file.

## 26.2 Pointers, output arguments and memory ownership

C functions often return extra results through pointer arguments. In Julia, pass a `Ref` (a small heap box) where C expects `T*`, then read it with `r[]`. Arrays are passed as `Ptr{T}` to their first element, with no copy, because a `Vector{Float64}` stores its elements contiguously exactly as a C `double[]` does.

```julia
# long strtol(const char *s, char **endptr, int base);
endp = Ref{Ptr{Cchar}}(C_NULL)
s = "1234xyz"
v = GC.@preserve s ccall(:strtol, Clong, (Cstring, Ref{Ptr{Cchar}}, Cint), s, endp, 10)
rest = GC.@preserve s unsafe_string(endp[])          # endp points into s, so s must stay alive
println(v, "  rest = ", repr(rest))

# void *memset(void *s, int c, size_t n);  writes into a Julia array through its pointer
buf = zeros(UInt8, 8)
@ccall memset(buf::Ptr{UInt8}, 0x2a::Cint, 5::Csize_t)::Ptr{Cvoid}
println(buf)

# double frexp(double x, int *exp);  splits x into mantissa × 2^exp
e = Ref{Cint}(0)
m = @ccall frexp(48.0::Cdouble, e::Ref{Cint})::Cdouble
println("48 = ", m, " × 2^", e[])
```

Who owns memory matters:

- **Julia memory passed to C**: valid only while the Julia object is alive. During the `ccall` itself the arguments are protected, but if C *keeps* the pointer (to use later) or you use a pointer *after* the call, wrap the region in `GC.@preserve obj begin … end`, or the garbage collector may free the object while C still uses the pointer.
- **C memory returned to Julia**: wrap it as a Julia array without copying with `unsafe_wrap(Array, ptr, dims; own=true)` if it was allocated with `malloc` and Julia should `free` it, or `own=false` if the library frees it. Otherwise copy it (`unsafe_load`, `copy(unsafe_wrap(...))`) and free it with the library's own function.

```julia
n = 5
p = Ptr{Float64}(Libc.malloc(n * sizeof(Float64)))     # memory from C's malloc
for i in 1:n
    unsafe_store!(p, i^2, i)                            # write through the pointer (1-based index)
end
a = unsafe_wrap(Array, p, n; own=true)                  # a Julia Vector viewing that memory; Julia will free() it
println(a, "  ", typeof(a), "  sum = ", sum(a))
println(unsafe_load(p, 3))                              # reading through the raw pointer also works
```

:::quiz single
A C library function `void register_buffer(double *buf)` stores the pointer and writes into the buffer later, from another C function. You call it with a Julia `Vector{Float64}`. What must you ensure?
- [ ] nothing: Julia arrays never move or get freed
- [ ] pass `copy(v)` so that the library gets its own memory
- [x] keep a reference to the vector alive (for example in a global or a field) for as long as the library may use the pointer
- [ ] wrap the `ccall` in `GC.@preserve v`, which protects the vector forever
> The garbage collector frees an array once no Julia reference to it remains; the C library's stored pointer doesn't count. `GC.@preserve` protects only during the block, not afterwards. Passing a copy is even worse: nothing references the copy after the call. Store the vector somewhere reachable (a global `const`, a field of an object that lives as long as the registration) and unregister before letting it go.
:::

## 26.3 Callbacks: Julia functions called from C

Some C functions take a function pointer, such as `qsort` (comparison) or an ODE solver (right-hand side). `@cfunction(f, ReturnType, (ArgTypes...))` compiles a C-callable version of a Julia function:

```julia
function compare_desc(a::Ptr{Cdouble}, b::Ptr{Cdouble})::Cint
    x, y = unsafe_load(a), unsafe_load(b)
    return x < y ? 1 : (x > y ? -1 : 0)                  # descending order
end
v = [3.5, -1.0, 7.25, 0.0, 2.0]
cmp_c = @cfunction(compare_desc, Cint, (Ptr{Cdouble}, Ptr{Cdouble}))
# void qsort(void *base, size_t nmemb, size_t size, int (*compar)(const void *, const void *));
@ccall qsort(v::Ptr{Cdouble}, length(v)::Csize_t, sizeof(Cdouble)::Csize_t, cmp_c::Ptr{Cvoid})::Cvoid
println(v)
```

The callback must have concrete argument types matching what C passes, and its return type must be the declared C type (`::Cint` on the function makes the conversion explicit). A plain `@cfunction` can't capture local variables; for closures, the `$f` form creates a callable object that must be kept alive while C may call it. Libraries usually provide a `void *userdata` argument for passing context instead.

## 26.4 Structs with C layout

A Julia `struct` whose fields are all isbits types has the **same memory layout as the corresponding C struct** (same field order, same alignment and padding), so arrays of such structs can be passed to C directly. `fieldoffset` and `sizeof` let you verify the layout against the C header:

```julia
struct Particle                 # struct particle { double x, y; int32_t id; float mass; };
    x::Cdouble
    y::Cdouble
    id::Int32
    mass::Cfloat
end
println("sizeof = ", sizeof(Particle), "   offsets: ", [fieldoffset(Particle, i) for i in 1:fieldcount(Particle)])
ps = [Particle(rand(), rand(), Int32(i), Float32(i)) for i in 1:4]
# The array is a contiguous block of 24-byte records, exactly like `struct particle ps[4]` in C:
base = pointer(ps)
println("second particle's id read through a raw pointer: ",
        GC.@preserve ps unsafe_load(Ptr{Int32}(base + sizeof(Particle) + fieldoffset(Particle, 3))))
```

`mutable struct`s are heap objects referenced by pointer, which matches a C `struct*` but not an inline C struct. Pass a single immutable struct to C by value as the struct type itself, and by pointer as `Ref{Particle}`.

## 26.5 Calling Fortran

Fortran differs from C in three ways that matter for calls:

1. **Everything is passed by reference**: scalars too. In `ccall`, declare scalar arguments as `Ref{T}` and pass plain values; Julia boxes them.
2. **Symbol names are mangled**: most compilers lower-case the name and append an underscore (`DDOT` becomes `ddot_`). Check with `nm -D libfoo.so`.
3. **Arrays are column-major**, like Julia's, so matrices pass without transposition, with the **leading dimension** given explicitly. Character arguments carry hidden length arguments at the end.

The BLAS library that ships with Julia is a Fortran-interface library, so you can call it directly. Julia's build uses 64-bit integers for BLAS, and the symbols carry a `64_` suffix, which the `@blasfunc` macro adds for you:

```julia
using LinearAlgebra
const libblas = BLAS.libblastrampoline
const BlasInt = LinearAlgebra.BlasInt                 # Int64 here: an "ILP64" BLAS
println("symbol: ", BLAS.@blasfunc(ddot_), "   integer type: ", BlasInt)
# DOUBLE PRECISION FUNCTION DDOT(N, DX, INCX, DY, INCY)
function my_ddot(x::Vector{Float64}, y::Vector{Float64})
    length(x) == length(y) || throw(DimensionMismatch("lengths differ"))
    return ccall((BLAS.@blasfunc(ddot_), libblas), Float64,
                 (Ref{BlasInt}, Ptr{Float64}, Ref{BlasInt}, Ptr{Float64}, Ref{BlasInt}),
                 length(x), x, 1, y, 1)
end
x = collect(1.0:5.0); y = fill(2.0, 5)
println(my_ddot(x, y), " == ", dot(x, y))
# strides: every second element of x with the first three of y
println(ccall((BLAS.@blasfunc(ddot_), libblas), Float64,
              (Ref{BlasInt}, Ptr{Float64}, Ref{BlasInt}, Ptr{Float64}, Ref{BlasInt}), 3, x, 2, y, 1),
        " == ", dot(x[1:2:5], y[1:3]))
```

This is exactly how `LinearAlgebra.BLAS` and `LinearAlgebra.LAPACK` are written: thin Julia functions around `ccall`, which you can read with `@less BLAS.dot(x, y)` or `@edit` in the REPL.

## 26.6 Your own C and Fortran libraries

To call your own code, compile it as a **shared library** and point `ccall` at the file. Display only (compiling needs a C or Fortran compiler on your machine):

```c
/* kernels.c   →   gcc -O2 -fPIC -shared kernels.c -o libkernels.so */
#include <stddef.h>
double weighted_sum(const double *x, const double *w, size_t n) {
    double s = 0.0;
    for (size_t i = 0; i < n; i++) s += w[i] * x[i];
    return s;
}
```

```julia norun
const libk = joinpath(@__DIR__, "libkernels.so")
weighted_sum(x, w) = @ccall libk.weighted_sum(x::Ptr{Cdouble}, w::Ptr{Cdouble}, length(x)::Csize_t)::Cdouble
weighted_sum([1.0, 2.0, 3.0], [0.5, 0.25, 0.25])         # 1.75
```

```text
! kernels.f90   →   gfortran -O2 -fPIC -shared kernels.f90 -o libfkernels.so
subroutine scale_add(n, a, x, y) bind(C, name="scale_add")   ! bind(C): a C name and C calling convention
  use iso_c_binding
  integer(c_int), value :: n               ! value: passed by value, like C
  real(c_double), value :: a
  real(c_double), intent(in) :: x(n)
  real(c_double), intent(inout) :: y(n)
  y = y + a * x
end subroutine
```

```julia norun
const libf = joinpath(@__DIR__, "libfkernels.so")
y = ones(3)
@ccall libf.scale_add(3::Cint, 2.0::Cdouble, [1.0, 2.0, 3.0]::Ptr{Cdouble}, y::Ptr{Cdouble})::Cvoid
y                                                       # [3.0, 5.0, 7.0]
```

With modern Fortran, `bind(C)` and `iso_c_binding` give C-compatible names and value arguments, which removes the guesswork about mangling. To distribute binary dependencies, the Julia ecosystem uses **JLL packages** (built by BinaryBuilder.jl for every platform): `using FFTW_jll` gives you a path to `libfftw3` that works on Linux, macOS and Windows without the user installing anything.

## 26.7 Running external programs

Backticks create a `Cmd` object: a command **not run by a shell**, so there is no shell injection and no quoting trouble. Interpolated variables become separate arguments, safely escaped. Display only (the online runner can't start other programs):

```julia norun
file = "my data.txt"
cmd = `wc -l $file`                       # one argument "my data.txt", spaces and all
run(cmd)                                  # run, inherit stdout; throws if the exit code is non-zero
out = read(`git rev-parse HEAD`, String)  # capture the output
run(pipeline(`sort data.txt`, `uniq -c`, "counts.txt"))   # a pipeline into a file
success(`test -d /tmp`)                   # true/false instead of an exception
p = run(`./simulate --steps 1000`; wait=false)              # start in the background
wait(p); p.exitcode
withenv("OMP_NUM_THREADS" => "4") do      # set environment variables for child processes
    run(`./fortran_solver input.nml`)
end
```

Driving an existing simulation code from Julia (prepare input files, run, parse the output) is often the first step in moving a workflow to Julia.

## 26.8 Python, R and C++

Packages make the other big ecosystems available (display only):

```julia norun
using PythonCall                          # Python, in the same process; numpy arrays share memory
np = pyimport("numpy")
x = np.linspace(0, 1, 5)                  # a Python object
v = pyconvert(Vector{Float64}, x)         # to a Julia vector
sp = pyimport("scipy.special")
sp.jv(0, 2.4048)                          # Bessel J₀ near its first zero

using RCall                               # R, also in-process
R"fit <- lm(mpg ~ wt, data = mtcars)"
coef = rcopy(R"coef(fit)")

using CxxWrap                             # C++ classes, wrapped on the C++ side with jlcxx
```

PythonCall's companion **juliacall** goes the other way, letting Python call Julia: a common route for speeding up the slow kernel of a Python project. Julia can also be **embedded** in a C or C++ program through `julia.h` (`jl_init`, `jl_eval_string`, `jl_call`), so an existing application can use Julia as a numerical engine.

:::quiz multi
Which statements are true? (Select all that apply.)
- [x] a `Vector{Float64}` can be passed to a C function expecting `double *` without copying
- [x] Fortran routines receive scalar arguments by reference, so in `ccall` they are declared as `Ref{T}`
- [ ] Julia strings may be passed as `Cstring` even if they contain NUL bytes; C will see the whole string
- [x] an immutable struct with only isbits fields has the same layout as the corresponding C struct
- [ ] commands in backticks are run through the system shell, so `*.txt` is expanded
> Contiguous isbits arrays have C layout. Fortran passes by reference unless `bind(C)` with `value` says otherwise. Converting a string with an embedded NUL to `Cstring` throws an error (C would see a truncated string). Julia's `Cmd` doesn't use a shell: no globbing, no pipes inside the backticks, which is safer; use `pipeline` and `readdir` instead.
:::

## Exercises

:::exercise Parse a number prefix with strtod
Write `c_strtod(s)` that calls the C function `double strtod(const char *nptr, char **endptr)` to parse the longest prefix of `s` that is a floating-point number. Return a tuple `(value, rest)` where `rest` is the unparsed remainder of the string, or `nothing` if no number could be parsed (strtod sets `*endptr == nptr` in that case). Keep the string alive while you use the pointers.

```julia starter
function c_strtod(s::String)
    v = tryparse(Float64, s)
    return v === nothing ? nothing : (v, "")
end
```

```julia solution
function c_strtod(s::String)
    endp = Ref{Ptr{Cchar}}(C_NULL)
    GC.@preserve s begin
        start = Base.unsafe_convert(Cstring, s)               # pointer to the first byte of s
        v = ccall(:strtod, Cdouble, (Cstring, Ref{Ptr{Cchar}}), s, endp)
        endp[] == Ptr{Cchar}(start) && return nothing       # nothing was consumed
        return (v, unsafe_string(endp[]))
    end
end
```

```julia tests
@check c_strtod("3.25 metres") == (3.25, " metres")
@check c_strtod("-1e-3") == (-0.001, "")
@check c_strtod("abc") === nothing
@check c_strtod("") === nothing
r = c_strtod("  42xyz")
@check r[1] == 42.0 && r[2] == "xyz"                       # leading spaces are skipped by strtod
@check c_strtod("0x1p4 hex") == (16.0, " hex")              # C99 hexadecimal floats
@check c_strtod("inf!")[1] == Inf
check_done()
```

**Line by line.** `endp` is a `Ref` that C fills with a pointer into the string, so the string must not be freed or moved while that pointer is used: `GC.@preserve s` guarantees it for the whole block. `Base.unsafe_convert(Cstring, s)` gives the address of the string's first byte (what C receives as `nptr`), so comparing it with `endp[]` detects that nothing was parsed. `unsafe_string` copies the C string starting at `endp[]` into a new Julia `String`. The tests show behaviour that Julia's own `parse` doesn't have: leading whitespace, trailing text and hexadecimal floats. The starter's `tryparse` fails on any trailing text.
:::

:::exercise A BLAS daxpy wrapper
Write `my_daxpy!(a, x, y)` that computes y ← a·x + y in place by calling the Fortran BLAS routine `DAXPY(N, DA, DX, INCX, DY, INCY)` through `ccall` (use `BLAS.@blasfunc(daxpy_)`, the library `BLAS.libblastrampoline` and the integer type `LinearAlgebra.BlasInt`), and returns `y`. Check that the lengths agree (throw `DimensionMismatch` otherwise). Also accept a stride keyword `incx=1`, in which case `x` must have at least `1 + (n-1)*incx` elements with n = `length(y)`.

```julia starter
using LinearAlgebra
my_daxpy!(a, x, y; incx=1) = (y .= a .* x[1:incx:end] .+ y; y)
```

```julia solution
using LinearAlgebra
function my_daxpy!(a::Real, x::Vector{Float64}, y::Vector{Float64}; incx::Integer=1)
    n = length(y)
    length(x) >= 1 + (n - 1) * incx || throw(DimensionMismatch("x is too short for n = $n and incx = $incx"))
    ccall((BLAS.@blasfunc(daxpy_), BLAS.libblastrampoline), Cvoid,
          (Ref{LinearAlgebra.BlasInt}, Ref{Float64}, Ptr{Float64}, Ref{LinearAlgebra.BlasInt},
           Ptr{Float64}, Ref{LinearAlgebra.BlasInt}),
          n, a, x, incx, y, 1)
    return y
end
```

```julia tests
using LinearAlgebra
x = [1.0, 2.0, 3.0]; y = [10.0, 20.0, 30.0]
@check my_daxpy!(2.0, x, y) === y
@check y == [12.0, 24.0, 36.0]
@check_throws DimensionMismatch my_daxpy!(1.0, [1.0, 2.0], zeros(3))
z = zeros(3)
my_daxpy!(1.0, collect(1.0:6.0), z; incx=2)
@check z == [1.0, 3.0, 5.0]
@check_throws DimensionMismatch my_daxpy!(1.0, collect(1.0:4.0), zeros(3); incx=2)
xs = rand(1000); ys = rand(1000); ref = 0.5 .* xs .+ ys
@check_close my_daxpy!(0.5, xs, ys) ref tol=1e-14
@check my_daxpy!(3, [1.0], [1.0]) == [4.0]                  # an integer scale factor is converted
@check (@allocated my_daxpy!(0.5, xs, ys)) == 0              # in place, no temporaries
check_done()
```

**Line by line.** Every argument of the Fortran routine is passed by reference: the scalars `n`, `a`, `incx` and `1` are declared `Ref{…}` and Julia boxes them, while the arrays are passed as `Ptr{Float64}` to their data. The integer type must be `BlasInt` (64-bit here), because passing a 32-bit integer to a routine expecting 64 bits would make it read garbage in the upper half. The length check matters: BLAS doesn't know the array lengths and would read past the end of `x` with a stride that is too large, which is undefined behaviour rather than an exception. `a::Real` is converted to `Float64` by the `Ref{Float64}` declaration. The starter computes the right answer in Julia, but it doesn't call BLAS and allocates temporaries (`x[1:incx:end]` copies), which the last test detects.
:::

## Challenge questions

**1.** A wrapper declares a C function `int count(const int *v, int n)` as `ccall(:count, Cint, (Ptr{Int}, Cint), v, n)` with `v::Vector{Int}`. It returns nonsense. Why?

:::answer Answer
On a 64-bit system Julia's `Int` is `Int64` (8 bytes) while C's `int` is 32 bits. The C function reads the array as 4-byte integers, so it sees the low and high halves of each Julia integer as separate elements: the values are wrong and only half the array is covered. Declare the argument as `Ptr{Cint}` and pass a `Vector{Cint}` (`Int32` on all common platforms), converting with `Cint.(v)` if necessary. The same trap exists with `long` (64 bits on Linux and macOS, 32 on Windows), which is why `Clong` exists.
:::

**2.** Why can Julia call C functions with no overhead beyond the call itself, while calling C from Python typically costs far more per call?

:::answer Answer
Julia compiles `ccall` to a direct native call instruction with the arguments in registers or on the stack, exactly as a C compiler would, because the argument types are known at compile time; the call can even be inlined into a loop. Python's foreign function interfaces (ctypes, cffi, and to a lesser extent C extensions) must convert dynamically typed Python objects into C values at run time on every call, check types, manage reference counts and release or acquire the interpreter lock. That costs hundreds of nanoseconds or more per call, so Python code is fast only when each C call does a lot of work, while Julia can call small C functions in tight loops.
:::

**3.** What problems arise when Julia code and an external library both use threads, for example OpenBLAS and Julia's `@threads`?

:::answer Answer
Each runtime has its own thread pool and doesn't know about the other. With Julia using all cores and each Julia thread calling a BLAS routine that itself starts all cores, the machine is oversubscribed (cores × cores threads), causing heavy context switching and cache thrashing, often slower than serial. The usual fix is to set `BLAS.set_num_threads(1)` when parallelising at the Julia level, or keep Julia single-threaded and let BLAS parallelise a few large operations. Libraries using OpenMP respond to `OMP_NUM_THREADS`. Callbacks from foreign threads into Julia also need care: they must be adopted by the Julia runtime (`@cfunction` with thread adoption, Julia ≥ 1.9) before running Julia code.
:::

## Module project: Fortran BLAS and the C library, directly

**Goal.** Write a small, safe binding layer the way `LinearAlgebra.BLAS` itself is written, and use the C library for sorting records.

1. Wrap three Fortran BLAS routines with `ccall`: `DDOT` (dot product), `DAXPY` (y ← αx + y) and `DGEMV` (y ← α·op(A)·x + β·y, with op = identity or transpose, given as a character argument). Check dimensions in Julia before calling, and handle the character argument correctly (Fortran passes a hidden length).
2. Validate each wrapper against Julia's own operations on random data, including the transposed `dgemv`.
3. Measure the call overhead: a `ccall` to `ddot` on 3-element vectors versus a pure-Julia loop, and on 10⁶ elements.
4. Sort an array of C-layout `struct Star { double mag; int32_t id; }` records by magnitude with libc's `qsort` and a Julia callback, and check the result against Julia's `sort`.

:::answer Full solution with line-by-line explanation
```julia
using LinearAlgebra, Random

const libblas = BLAS.libblastrampoline
const BInt = LinearAlgebra.BlasInt

function ddot(x::Vector{Float64}, y::Vector{Float64})
    length(x) == length(y) || throw(DimensionMismatch("ddot: lengths $(length(x)) and $(length(y))"))
    return ccall((BLAS.@blasfunc(ddot_), libblas), Float64,
                 (Ref{BInt}, Ptr{Float64}, Ref{BInt}, Ptr{Float64}, Ref{BInt}),
                 length(x), x, 1, y, 1)
end

function daxpy!(α::Real, x::Vector{Float64}, y::Vector{Float64})
    length(x) == length(y) || throw(DimensionMismatch("daxpy!: lengths $(length(x)) and $(length(y))"))
    ccall((BLAS.@blasfunc(daxpy_), libblas), Cvoid,
          (Ref{BInt}, Ref{Float64}, Ptr{Float64}, Ref{BInt}, Ptr{Float64}, Ref{BInt}),
          length(x), α, x, 1, y, 1)
    return y
end

"y ← α op(A) x + β y, with trans = 'N' (op(A) = A) or 'T' (op(A) = Aᵀ)."
function dgemv!(trans::Char, α::Real, A::Matrix{Float64}, x::Vector{Float64}, β::Real, y::Vector{Float64})
    m, n = size(A)
    trans in ('N', 'T') || throw(ArgumentError("trans must be 'N' or 'T'"))
    (lx, ly) = trans == 'N' ? (n, m) : (m, n)
    (length(x) == lx && length(y) == ly) || throw(DimensionMismatch("dgemv!: A is $m×$n, x has $(length(x)), y has $(length(y))"))
    ccall((BLAS.@blasfunc(dgemv_), libblas), Cvoid,
          (Ref{UInt8}, Ref{BInt}, Ref{BInt}, Ref{Float64}, Ptr{Float64}, Ref{BInt},
           Ptr{Float64}, Ref{BInt}, Ref{Float64}, Ptr{Float64}, Ref{BInt}, Clong),
          trans, m, n, α, A, max(1, stride(A, 2)), x, 1, β, y, 1, 1)   # last: hidden length of the CHARACTER argument
    return y
end

rng = Xoshiro(2026)
x, y = rand(rng, 1000), rand(rng, 1000)
println("ddot   matches: ", ddot(x, y) ≈ dot(x, y))
y2 = copy(y)
println("daxpy  matches: ", daxpy!(-0.5, x, y2) ≈ y .- 0.5 .* x)
A = rand(rng, 300, 200); u = rand(rng, 200); w = rand(rng, 300)
println("dgemv N matches: ", dgemv!('N', 2.0, A, u, 0.5, copy(w)) ≈ 2.0 * A * u + 0.5 * w)
println("dgemv T matches: ", dgemv!('T', 1.0, A, w, 0.0, zeros(200)) ≈ A' * w)
try
    dgemv!('N', 1.0, A, w, 0.0, zeros(300))
catch err
    println("caught before calling BLAS: ", sprint(showerror, err))
end

# ---- call overhead ----
function julia_dot(x, y)
    s = 0.0
    @inbounds @simd for i in eachindex(x, y)
        s += x[i] * y[i]
    end
    return s
end
function per_call_ns(f, a, b, reps)
    s = f(a, b)
    t = @elapsed for _ in 1:reps
        s += f(a, b)                 # use every result, so the compiler can't skip the calls
    end
    SINK[] = s
    return t / reps * 1e9
end
const SINK = Ref(0.0)
a3, b3 = rand(3), rand(3)
println("\n3 elements:   ccall ddot ", round(per_call_ns(ddot, a3, b3, 10^6); digits=1), " ns,  Julia loop ",
        round(per_call_ns(julia_dot, a3, b3, 10^6); digits=1), " ns per call")
a6, b6 = rand(10^6), rand(10^6)
println("10⁶ elements: ccall ddot ", round(per_call_ns(ddot, a6, b6, 50) / 1e3; digits=1), " µs,  Julia loop ",
        round(per_call_ns(julia_dot, a6, b6, 50) / 1e3; digits=1), " µs per call")

# ---- qsort on C-layout structs ----
struct Star                      # struct Star { double mag; int32_t id; };   (16 bytes with padding)
    mag::Cdouble
    id::Int32
end
function by_mag(a::Ptr{Star}, b::Ptr{Star})::Cint
    ma, mb = unsafe_load(a).mag, unsafe_load(b).mag
    return ma < mb ? -1 : (ma > mb ? 1 : 0)
end
stars = [Star(round(15 * rand(rng) - 1.5; digits=2), Int32(i)) for i in 1:10]
expected = sort(stars; by = s -> s.mag)
cmp_c = @cfunction(by_mag, Cint, (Ptr{Star}, Ptr{Star}))      # (not `cmp`: that name belongs to Base)
@ccall qsort(stars::Ptr{Star}, length(stars)::Csize_t, sizeof(Star)::Csize_t, cmp_c::Ptr{Cvoid})::Cvoid
println("\nsizeof(Star) = ", sizeof(Star), " bytes; brightest three: ", [(s.id, s.mag) for s in stars[1:3]])
println("qsort agrees with Julia's sort: ", [s.mag for s in stars] == [s.mag for s in expected])
```

**Results.** All three wrappers agree with Julia's operations, including the transposed `dgemv`, and the dimension mismatch is caught in Julia with a clear message rather than corrupting memory inside BLAS. For 3-element vectors the `ccall` costs a few nanoseconds more than an inlined Julia loop (the BLAS routine's own setup dominates, not the call); for 10⁶ elements both are limited by memory bandwidth and take about the same time. `qsort` with the Julia callback orders the records by magnitude exactly as `sort` does.

**Line by line.**

- `ddot` and `daxpy!` follow the exercise: dimensions are checked in Julia, then all arguments go by reference.
- `dgemv!` passes `trans` as `Ref{UInt8}` (a Fortran `CHARACTER*1` is one byte, and Julia converts a `Char` to `UInt8` here). Because Fortran passes character arguments with a **hidden length** argument appended at the end, the declaration ends with an extra `Clong` set to 1. Omitting it usually works by luck on x86-64 but is undefined behaviour; `LinearAlgebra.BLAS` passes it too. The leading dimension `stride(A, 2)` is the distance between columns, equal to the number of rows for a `Matrix`, and must be at least 1 even for empty matrices.
- The `try`/`catch` demonstrates why the checks matter: BLAS has no idea how long your arrays are.
- `per_call_ns` calls each function once to compile it, then times many calls. Results vary by machine; the point is the order of magnitude: a `ccall` costs about as much as a Julia function call that isn't inlined.
- `Star` has a `Float64` and an `Int32`, padded to 16 bytes so that the next record's `Float64` is 8-byte aligned, which is the C layout too; `sizeof(Star)` confirms it. The callback receives pointers to records inside the array and loads the whole record with `unsafe_load`. `qsort` rearranges the records in place in the Julia array's memory.
:::
