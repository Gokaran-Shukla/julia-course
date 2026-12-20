---
title: Modules, Packages and Projects
part: Part II · The Julia Way
focus: ★★ Important
time: 8 h
summary: Modules as namespaces; export and public; using versus import, qualified names and relative module paths; splitting code across files with include; the anatomy of a package (Project.toml, src, test, docs); environments, Project.toml and Manifest.toml, and reproducibility; the package manager (add, remove, update, status, instantiate, develop) and semantic versioning with [compat]; generating a package; testing with the Test standard library (@test, @testset, @test_throws, @inferred, approximate comparisons); docstrings and documentation; precompilation and the Revise workflow. Project: building and testing a small spectral-analysis package, file by file, in a temporary directory.
---

So far every program has been a single script. Real projects are split into **modules** (namespaces that group related code), **files**, and **packages** (modules with metadata, dependencies and tests, that others can install). Julia's package manager is one of its strongest features: every project can carry an exact record of its dependencies, so a computation can be reproduced years later on another machine. This module covers the language side (modules), the tooling side (environments and Pkg), and the discipline that makes code trustworthy (tests and documentation).

## 12.1 Modules

A **module** is a separate global namespace. Names defined inside it don't clash with names elsewhere, and the module decides which names it offers to users:

```julia
module Geometry

export area, perimeter          # names brought into scope by `using Geometry`
public Shape                    # part of the public API, but not exported (Julia 1.11)

abstract type Shape end
struct Circle <: Shape; r::Float64; end
struct Rect <: Shape; w::Float64; h::Float64; end

area(c::Circle) = π * c.r^2
area(r::Rect) = r.w * r.h
perimeter(c::Circle) = 2π * c.r
perimeter(r::Rect) = 2 * (r.w + r.h)

const DEFAULT_PRECISION = 6     # internal: neither exported nor public
roundto(x) = round(x; digits=DEFAULT_PRECISION)

end # module

using .Geometry                 # the dot: Geometry is defined in the current module (Main)
c = Geometry.Circle(1.0)        # non-exported names are reached with a qualified name
println(area(c), "  ", perimeter(Geometry.Rect(2, 3)))
println(Geometry.roundto(area(c)))
println(names(Geometry))        # the exported (and public) names
println(isdefined(Main, :area), " ", isdefined(Main, :roundto))
```

- `module Name … end` creates the namespace; by convention its body is not indented.
- `export` lists the names that `using` will make available unqualified. `public` (new in 1.11) marks names that are part of the supported API without exporting them. Everything else is reachable as `Geometry.name` but considered internal.
- `using .Geometry` loads a module defined in the current scope; `using Geometry` without the dot looks for an installed **package**.

### using versus import

| Statement | Effect |
|---|---|
| `using LinearAlgebra` | the module name *and* all its exported names become available |
| `using LinearAlgebra: norm, dot` | only `norm` and `dot` (plus nothing else, not even the module name) |
| `import LinearAlgebra` | only the module name: write `LinearAlgebra.norm` |
| `import LinearAlgebra: norm` | `norm` is available **and can be extended** with new methods by plain `norm(x::MyType) = …` |
| `import LinearAlgebra as LA` | the module under a short alias: `LA.norm` |

```julia
using LinearAlgebra: norm
import Statistics as St
println(norm([3, 4]), " ", St.mean([1, 2, 3]), " ", St.median([5, 1, 3]))

struct Vec2; x::Float64; y::Float64; end
import LinearAlgebra: dot
dot(a::Vec2, b::Vec2) = a.x * b.x + a.y * b.y     # extends LinearAlgebra.dot, thanks to import
println(dot(Vec2(1, 2), Vec2(3, 4)), " ", dot([1, 2], [3, 4]))
```

To add methods to a function from another module, either `import` it by name (as with `dot` above) or qualify it at the definition (`LinearAlgebra.dot(a::Vec2, b::Vec2) = …`), as Module 9 did with `Base.show`. The qualified form is usually clearer.

## 12.2 Files and include

`include("file.jl")` evaluates a file's contents in the current module, as if pasted at that point. A module is typically one main file that includes the others:

```julia norun
# src/Spectra.jl — the package's main file
module Spectra

using LinearAlgebra, Statistics      # dependencies

export Spectrum, smooth, find_peaks

include("types.jl")                  # struct Spectrum, constructors, show
include("smoothing.jl")              # smooth(…)
include("peaks.jl")                  # find_peaks(…)

end
```

Each name belongs to the module the file is included into, so `types.jl` and `peaks.jl` share one namespace. `include` is meant for building a module out of files, once; don't `include` the same file from several places (that defines everything twice), and don't use it as a substitute for `using` a package.

## 12.3 Packages and environments

A **package** is a directory with a standard layout:

```text
Spectra/
├── Project.toml          name, uuid, version, dependencies, [compat] bounds
├── src/
│   ├── Spectra.jl        module Spectra … end
│   ├── types.jl
│   └── peaks.jl
├── test/
│   └── runtests.jl       run by `] test Spectra`
├── docs/                 documentation built with Documenter.jl
└── README.md
```

```toml
name = "Spectra"
uuid = "3f6e4c1e-8a1b-4d0e-9f2a-6c3b5d7e9a10"
authors = ["Ada Lovelace <ada@example.org>"]
version = "0.2.1"

[deps]
LinearAlgebra = "37e2e46d-f89d-539d-b4ee-838fcccc9c8e"
FFTW = "7a1cc6ca-52ef-59f5-83cd-3a7055c09341"

[compat]
FFTW = "1.5"            # any 1.x version from 1.5 on: semantic versioning
julia = "1.10"
```

An **environment** is a `Project.toml` (what you depend on) plus a `Manifest.toml` (the exact version of every package in the dependency tree, generated automatically). Every project should have its own environment, so that upgrading a package for one project can't break another, and so that committing both files to version control makes the computation **reproducible**: anyone can recreate the identical set of packages with `instantiate`.

The package manager has a REPL mode (press `]`) and an equivalent function API:

```jlcon
(@v1.11) pkg> activate .                 # use (or create) the environment in this folder
  Activating new project at `~/research/spectra-paper`

(spectra-paper) pkg> add FFTW Plots      # install and record dependencies
(spectra-paper) pkg> status              # what is installed
(spectra-paper) pkg> update              # newest versions allowed by [compat]
(spectra-paper) pkg> rm Plots
(spectra-paper) pkg> instantiate         # install exactly what Manifest.toml lists (on a new machine)
(spectra-paper) pkg> develop ~/code/Spectra   # use a local working copy of a package
(spectra-paper) pkg> test Spectra        # run a package's test suite
```

```julia norun
using Pkg
Pkg.activate(".")
Pkg.add(["FFTW", "Plots"])
Pkg.instantiate()
# or from the shell:  julia --project=. script.jl   runs a script in this folder's environment
```

**Semantic versioning** is how `[compat]` bounds work: versions are `MAJOR.MINOR.PATCH`, and a compat entry `"1.5"` allows `[1.5.0, 2.0.0)`: any later 1.x, because a new major version is the only one allowed to break the API. For 0.x packages, the minor version plays the role of the major one (`"0.3"` means `[0.3.0, 0.4.0)`). Registered packages must declare compat bounds for all dependencies, which is what lets the resolver pick a consistent set of versions.

To start a new package, `Pkg.generate("Spectra")` creates the minimal layout, and the package **PkgTemplates.jl** creates a complete one with tests, documentation and continuous integration (GitHub Actions) configured. Packages are made available to everyone by registering them in the **General** registry, via a GitHub app (Registrator) that opens a pull request.

```julia
using Pkg
mktempdir() do dir
    cd(dir) do
        redirect_stdout(devnull) do
            Pkg.generate("Spectra")            # create a minimal package skeleton
        end
    end
    for (root, dirs, files) in walkdir(joinpath(dir, "Spectra"))
        for f in files
            println(relpath(joinpath(root, f), dir))
        end
    end
    print(read(joinpath(dir, "Spectra", "src", "Spectra.jl"), String))
    toml = read(joinpath(dir, "Spectra", "Project.toml"), String)
    println(join(filter(l -> !startswith(l, "authors"), split(toml, '\n')), '\n'))
end
```

:::quiz multi
Which statements about environments are true? (Select all that apply.)
- [x] `Project.toml` lists direct dependencies; `Manifest.toml` records the exact versions of the whole dependency tree
- [x] committing both files lets a collaborator reproduce the environment with `instantiate`
- [ ] packages installed in one environment are automatically visible in every other environment
- [x] a `[compat]` entry `"2.3"` allows version 2.7.1 but not 3.0.0
- [ ] `Manifest.toml` should be edited by hand to choose versions
> Each environment is isolated (apart from the default `@v1.x` environment, which stays on the load path for tools); that is the point. Semantic versioning makes `"2.3"` mean `[2.3.0, 3.0.0)`. The manifest is generated by the package manager; choose versions through `[compat]` bounds, `add Pkg@1.2.3` or `pin`.
:::

## 12.4 Testing

The `Test` standard library provides the macros used by every Julia package's test suite:

```julia
using Test

function trapezoid(f, a, b, n)
    n >= 1 || throw(ArgumentError("need at least one interval"))
    h = (b - a) / n
    return h * (f(a) / 2 + sum(f(a + k * h) for k in 1:n-1; init=0.0) + f(b) / 2)
end

@testset "trapezoid rule" begin
    @test trapezoid(x -> 2x, 0, 1, 1) == 1.0                 # exact for linear functions
    @test trapezoid(sin, 0, π, 1000) ≈ 2 atol = 1e-5          # approximate comparison
    @test trapezoid(exp, 0, 1, 100) ≈ ℯ - 1 rtol = 1e-4
    @test_throws ArgumentError trapezoid(sin, 0, 1, 0)
    @testset "convergence order" begin
        err(n) = abs(trapezoid(cos, 0, 1, n) - sin(1))
        @test 3.9 < err(50) / err(100) < 4.1                  # second order: halving h quarters the error
    end
    @test_broken trapezoid(x -> 1 / x, 0, 1, 10) isa Float64 && false   # a known limitation, recorded
end;
```

- `@test expr` passes if `expr` is `true`; on failure it prints the expression with the values of its parts. `@test a ≈ b atol=…` or `rtol=…` compares approximately.
- `@testset "name" begin … end` groups tests, prints a summary, and keeps going after a failure, so you see all failures at once. Testsets nest.
- `@test_throws ExceptionType expr` checks that an error is thrown; `@test_broken` records a test that is known to fail, so the suite still passes and you are notified when it starts working; `@test_logs` checks logged warnings; `@inferred f(x)` checks that the compiler can infer the return type (Module 15).
- A package's tests live in `test/runtests.jl` and run with `] test`, in a fresh process with the package's test dependencies.

A failing test shows exactly what went wrong:

```julia error
using Test
@testset "a failing test" begin
    x = 0.1 + 0.2
    @test x == 0.3
    @test x ≈ 0.3
end
```

Good tests check **properties** as well as values: exactness for simple cases (the trapezoid rule is exact for linear functions), the known convergence order, invariants (a sorted output is sorted and is a permutation of the input), and the error cases. Module 15 adds `@inferred` and allocation tests for performance-critical code.

## 12.5 Documentation

A string placed immediately before a definition is its **docstring**. It is written in Markdown, shown by `?name` in the REPL, and collected by **Documenter.jl** to build a package's website:

```julia
"""
    gaussian(x; μ=0.0, σ=1.0)

Evaluate the normal probability density with mean `μ` and standard deviation `σ` at `x`,
``f(x) = \\exp(-(x-μ)^2 / 2σ^2) / (σ\\sqrt{2π})``.

# Examples

    julia> gaussian(0.0)
    0.3989422804014327

See also `erf` in SpecialFunctions.jl for the cumulative distribution.
"""
gaussian(x; μ=0.0, σ=1.0) = exp(-(x - μ)^2 / (2σ^2)) / (σ * sqrt(2π))

println(gaussian(0.0))
println(@doc gaussian)                # what ?gaussian shows in the REPL
```

The conventions: the first line shows the **signature** indented by four spaces, then a one-sentence description, then details, an `# Examples` section and cross-references. Math goes between double backticks (LaTeX). In packages, examples are usually written as fenced code blocks marked `jldoctest`, which Documenter **executes** when the documentation is built and compares with the shown output, so examples in the docs can't silently go out of date. Document every exported function; for internal helpers a one-line comment is enough.

## 12.6 The development workflow

A productive Julia workflow avoids restarting Julia, because restarting means recompiling:

1. Create the package (PkgTemplates) and `] develop` it into your working environment.
2. Load **Revise.jl** first (`using Revise`, typically in `~/.julia/config/startup.jl`), then your package. Revise watches the source files and updates the running session when you save, including method redefinitions.
3. Experiment in the REPL or a notebook, and move what works into the package and its tests.
4. Run `] test` before committing; continuous integration runs it again on every push.

Load time is addressed by **precompilation**: when a package is first loaded, Julia compiles it and caches the result on disk, and since Julia 1.9 this cache includes native code. Package authors can add a workload with **PrecompileTools.jl** (`@compile_workload begin … end`) so that the methods users actually call are compiled ahead of time, making "time to first result" short. Module 14 explains the compiler side of this.

:::quiz single
You edit a function in your package's source file while a REPL session with the package loaded is running. Without Revise, what is the simplest way to use the new definition?
- [ ] it is used automatically on the next call
- [ ] call `using MyPackage` again
- [x] restart Julia (or re-`include` the file into the module), because loaded package code isn't reloaded
- [ ] run `] update`
> A second `using` does nothing for an already-loaded package, and `update` changes installed versions, not your working copy. Without Revise you must restart (or manually re-evaluate the changed code in the module), which costs recompilation time: that is exactly the problem Revise.jl solves by tracking file changes.
:::

## Exercises

:::exercise A small module with a clean API
Write a module `Temperature` that exports `Celsius`, `Kelvin` and `convert_to`, and keeps an internal constant and helper unexported:

- `struct Celsius; value::Float64; end` and `struct Kelvin; value::Float64; end`, both exported;
- an internal constant `ABSOLUTE_ZERO_C = -273.15` and an internal function `check_physical(k::Float64)` that throws a `DomainError` for negative kelvin values;
- `convert_to(::Type{Kelvin}, c::Celsius)` and `convert_to(::Type{Celsius}, k::Kelvin)`, which call `check_physical`;
- a `Base.show` method for each type printing e.g. `21.5 °C` and `294.65 K`.

The tests run `using .Temperature` and check what is and isn't exported.

```julia starter
module Temperature
struct Celsius; value::Float64; end
struct Kelvin; value::Float64; end
convert_to(T, x) = x
end
```

```julia solution
module Temperature

export Celsius, Kelvin, convert_to

const ABSOLUTE_ZERO_C = -273.15

struct Celsius
    value::Float64
end
struct Kelvin
    value::Float64
end

function check_physical(k::Float64)
    k >= 0 || throw(DomainError(k, "temperature below absolute zero"))
    return k
end

convert_to(::Type{Kelvin}, c::Celsius) = Kelvin(check_physical(c.value - ABSOLUTE_ZERO_C))
convert_to(::Type{Celsius}, k::Kelvin) = Celsius(check_physical(k.value) + ABSOLUTE_ZERO_C)

Base.show(io::IO, c::Celsius) = print(io, c.value, " °C")
Base.show(io::IO, k::Kelvin) = print(io, k.value, " K")

end # module
```

```julia tests
using .Temperature
@check_close convert_to(Kelvin, Celsius(21.5)).value 294.65 1e-9
@check_close convert_to(Celsius, Kelvin(0.0)).value -273.15 1e-12
@check_throws DomainError convert_to(Kelvin, Celsius(-300))
@check_throws DomainError convert_to(Celsius, Kelvin(-1))
@check_eq sprint(show, Celsius(21.5)) "21.5 °C"
@check_eq string(Kelvin(3)) "3.0 K"
exported = names(Temperature)
@check :convert_to in exported && :Celsius in exported && :Kelvin in exported
@check !(:check_physical in exported) && !(:ABSOLUTE_ZERO_C in exported)
@check isdefined(Temperature, :check_physical)
@check_close Temperature.ABSOLUTE_ZERO_C -273.15
check_done()
```

**Line by line.** `export` lists exactly the three names users need; `check_physical` and `ABSOLUTE_ZERO_C` still exist (`Temperature.check_physical` works), but they are not part of the API, so the module is free to change them. `convert_to(::Type{Kelvin}, c::Celsius)` dispatches on the *target type passed as a value* (Module 8's `::Type{T}` pattern), mirroring Base's `convert(T, x)`. Both conversions validate through the single helper, so the physical check lives in one place. `show` methods are added to `Base.show`, a function the module doesn't own, for types it does own: correct extension, not piracy. `names(Temperature)` lists the exported (and public) names plus the module's own name, which is what the tests inspect.
:::

:::exercise Documented and tested statistics helpers
Write a module `Describe` that exports `summarize` with a **docstring** containing the words `summary statistics`, and `zscores`:

- `summarize(v)` returns a named tuple `(n=…, mean=…, std=…, min=…, max=…)` for a non-empty vector of reals (use the **sample** standard deviation, dividing by n − 1; for n = 1 return `std = 0.0`); throw an `ArgumentError` for an empty vector;
- `zscores(v)` returns `(v .- mean) ./ std` using `summarize`; throw an `ArgumentError` if the standard deviation is zero.

Don't use the `Statistics` package: compute the values yourself.

```julia starter
module Describe
export summarize, zscores
summarize(v) = (n = 0, mean = 0.0, std = 0.0, min = 0.0, max = 0.0)
zscores(v) = v
end
```

```julia solution
module Describe

export summarize, zscores

"""
    summarize(v::AbstractVector{<:Real})

Return the summary statistics of `v` as a named tuple `(n, mean, std, min, max)`,
where `std` is the sample standard deviation (divisor n − 1).
"""
function summarize(v::AbstractVector{<:Real})
    n = length(v)
    n > 0 || throw(ArgumentError("summarize needs at least one value"))
    m = sum(v) / n
    s = n == 1 ? 0.0 : sqrt(sum(x -> (x - m)^2, v) / (n - 1))
    return (n = n, mean = m, std = s, min = minimum(v), max = maximum(v))
end

"""
    zscores(v)

Standardise `v`: subtract the mean and divide by the sample standard deviation.
"""
function zscores(v::AbstractVector{<:Real})
    s = summarize(v)
    s.std > 0 || throw(ArgumentError("zero standard deviation: z-scores are undefined"))
    return (v .- s.mean) ./ s.std
end

end # module
```

```julia tests
using .Describe
s = summarize([2.0, 4, 4, 4, 5, 5, 7, 9])
@check_eq s.n 8
@check_close s.mean 5.0
@check_close s.std 2.138089935299395 1e-12
@check_eq (s.min, s.max) (2.0, 9.0)
@check_eq summarize([3]).std 0.0
@check_throws ArgumentError summarize(Float64[])
z = zscores([1.0, 2.0, 3.0])
@check_close z [-1.0, 0.0, 1.0]
@check_close sum(zscores(randn(100))) 0.0 1e-10
@check_throws ArgumentError zscores([5, 5, 5])
@check occursin("summary statistics", string(@doc summarize))
check_done()
```

**Line by line.** The docstring goes immediately before the function and starts with the indented signature, following the convention of section 12.5; the test retrieves it with `@doc`. The mean and the sample variance are computed directly; `sum(x -> (x - m)^2, v)` applies the function inside the reduction without allocating a temporary array. The `n == 1` case avoids dividing by zero. Argument types are `AbstractVector{<:Real}`, so integer vectors, ranges and views work too. `zscores` reuses `summarize` instead of recomputing, and refuses constant data, for which z-scores are undefined (dividing by zero would silently produce NaN). A property test checks that z-scores of random data sum to zero.
:::

## Challenge questions

**1.** Why does Julia record exact versions in `Manifest.toml` when `Project.toml` already lists the dependencies?

:::answer Answer
`Project.toml` lists *direct* dependencies and the *ranges* of versions they are compatible with; many different concrete sets of package versions satisfy those ranges, and new versions are released all the time. The manifest pins the exact version (and git tree hash) of every package in the full dependency graph, including indirect ones, so `instantiate` recreates byte-for-byte the same code. For applications and research projects you commit the manifest to make results reproducible; for packages (libraries), the manifest is usually not committed, so that users resolve versions compatible with their own environments.
:::

**2.** What is wrong with putting `using Statistics` inside a function body, or with calling `include("utils.jl")` inside a loop?

:::answer Answer
`using` is a top-level statement: it can't appear inside a function (it is a syntax error), because which names are visible must be known when the function is compiled. Load packages at the top of the module. `include` evaluates the whole file each time: in a loop it redefines every function and type on every iteration (types can't even be redefined in Julia ≤ 1.11, so it would error), costs compilation each time, and invalidates compiled code. Code should be loaded once, at module definition time; runtime behaviour belongs in functions.
:::

**3.** Why does a test suite check properties such as "halving h divides the error by 4" rather than only comparing outputs with fixed numbers?

:::answer Answer
Fixed expected numbers only show that the code reproduces one previous result, which may itself be wrong, and they break on harmless changes (a different but equally valid summation order changes the last digits). Property tests encode what must be true mathematically: exactness for simple inputs, symmetries, conservation laws, invariants, and convergence rates. A convergence-order test in particular catches subtle bugs (an off-by-one boundary term in a quadrature rule reduces second-order convergence to first order while still giving plausible numbers) and keeps passing under legitimate refactoring.
:::

## Module project: building and testing a package

**Goal.** Create a complete small package, **Spectra**, for analysing 1-D spectra (intensity versus energy), file by file, inside a temporary directory, then load it and run its test suite exactly as `] test` would:

1. `Project.toml` with a name, a UUID and a version;
2. `src/Spectra.jl`, a module that `include`s `src/types.jl` (a `Spectrum` struct with validation and `show`) and `src/analysis.jl` (moving-average `smooth`, local-maximum `find_peaks` with a prominence threshold, and trapezoidal `integrate`);
3. docstrings for every exported function;
4. `test/runtests.jl` with nested `@testset`s covering normal behaviour, properties and errors;
5. a driver that writes the files, loads the module with `include`, runs the tests, and analyses a synthetic spectrum with two peaks on a noisy background.

:::answer Full solution with line-by-line explanation
```julia
using Random, Test

const FILES = Dict(
"Project.toml" => """
name = "Spectra"
uuid = "3f6e4c1e-8a1b-4d0e-9f2a-6c3b5d7e9a10"
version = "0.1.0"
""",

"src/Spectra.jl" => """
module Spectra

export Spectrum, smooth, find_peaks, integrate

include("types.jl")
include("analysis.jl")

end
""",

"src/types.jl" => """
\"\"\"
    Spectrum(energy, intensity)

A sampled spectrum: strictly increasing `energy` values and the measured `intensity` at each.
\"\"\"
struct Spectrum
    energy::Vector{Float64}
    intensity::Vector{Float64}
    function Spectrum(e, i)
        length(e) == length(i) || throw(DimensionMismatch("energy and intensity lengths differ"))
        length(e) >= 3 || throw(ArgumentError("a spectrum needs at least 3 points"))
        all(diff(e) .> 0) || throw(ArgumentError("energies must be strictly increasing"))
        return new(collect(float.(e)), collect(float.(i)))
    end
end

Base.length(s::Spectrum) = length(s.energy)
Base.show(io::IO, s::Spectrum) =
    print(io, "Spectrum(", length(s), " points, ", first(s.energy), "–", last(s.energy), ")")
""",

"src/analysis.jl" => """
\"\"\"
    smooth(s::Spectrum, w::Integer)

Moving average over a window of `2w + 1` points (shrinking at the edges).
\"\"\"
function smooth(s::Spectrum, w::Integer)
    w >= 0 || throw(ArgumentError("window half-width must be ≥ 0"))
    n = length(s)
    out = similar(s.intensity)
    for k in 1:n
        lo, hi = max(1, k - w), min(n, k + w)
        out[k] = sum(@view s.intensity[lo:hi]) / (hi - lo + 1)
    end
    return Spectrum(s.energy, out)
end

\"\"\"
    find_peaks(s::Spectrum; prominence)

Energies of the local maxima that rise at least `prominence` above the lower of the
lowest points between them and the neighbouring higher peaks (or the ends of the spectrum).
\"\"\"
function find_peaks(s::Spectrum; prominence::Real)
    y = s.intensity
    n = length(y)
    peaks = Float64[]
    for k in 2:n-1
        (y[k] > y[k-1] && y[k] >= y[k+1]) || continue
        left = k
        lmin = y[k]
        while left > 1 && y[left-1] <= y[k]
            left -= 1
            lmin = min(lmin, y[left])
        end
        right = k
        rmin = y[k]
        while right < n && y[right+1] <= y[k]
            right += 1
            rmin = min(rmin, y[right])
        end
        y[k] - max(lmin, rmin) >= prominence && push!(peaks, s.energy[k])
    end
    return peaks
end

\"\"\"
    integrate(s::Spectrum)

Area under the spectrum by the trapezoidal rule.
\"\"\"
integrate(s::Spectrum) =
    sum((s.energy[k+1] - s.energy[k]) * (s.intensity[k] + s.intensity[k+1]) / 2 for k in 1:length(s)-1)
""",

"test/runtests.jl" => """
using Test
# in a real package: using Spectra

@testset "Spectra" begin
    @testset "construction" begin
        s = Spectrum(1:5, [0, 1, 0, 1, 0])
        @test length(s) == 5
        @test s.energy isa Vector{Float64}
        @test_throws DimensionMismatch Spectrum(1:3, [1, 2])
        @test_throws ArgumentError Spectrum([1, 3, 2], [0, 0, 0])
        @test occursin("5 points", string(s))
    end
    @testset "integrate" begin
        @test integrate(Spectrum(0:2, [1, 1, 1])) == 2.0              # constant
        @test integrate(Spectrum(0:0.5:2, 2 .* (0:0.5:2))) ≈ 4.0      # linear: exact
        g = Spectrum(range(-8, 8; length=2001), exp.(-range(-8, 8; length=2001) .^ 2))
        @test integrate(g) ≈ sqrt(π) rtol = 1e-6                     # Gaussian
    end
    @testset "smooth" begin
        s = Spectrum(1:7, [0, 0, 0, 7, 0, 0, 0])
        @test smooth(s, 0).intensity == s.intensity                  # w = 0 changes nothing
        @test smooth(s, 1).intensity[3:5] ≈ [7 / 3, 7 / 3, 7 / 3]
        @test sum(smooth(Spectrum(1:9, ones(9)), 2).intensity) ≈ 9   # constants are preserved
        @test_throws ArgumentError smooth(s, -1)
    end
    @testset "find_peaks" begin
        x = 0:0.1:10
        y = 3 .* exp.(-(x .- 3) .^ 2 ./ 0.1) .+ exp.(-(x .- 7) .^ 2 ./ 0.1)
        @test find_peaks(Spectrum(x, y); prominence=0.5) ≈ [3.0, 7.0]
        @test find_peaks(Spectrum(x, y); prominence=2.0) ≈ [3.0]
        @test isempty(find_peaks(Spectrum(1:5, [1, 2, 3, 4, 5]); prominence=0.1))
    end
end
""")

mktempdir() do root
    pkg = joinpath(root, "Spectra")
    for (rel, text) in FILES
        path = joinpath(pkg, rel)
        mkpath(dirname(path))
        write(path, text)
    end
    println("package files:")
    for (dir, _, files) in walkdir(pkg), f in sort(files)
        println("  ", relpath(joinpath(dir, f), root))
    end

    include(joinpath(pkg, "src", "Spectra.jl"))        # defines module Main.Spectra
    @eval using .Spectra
    println("\nexported: ", names(Spectra))
    @eval begin
        println("\nrunning test/runtests.jl:")
        include($(joinpath(pkg, "test", "runtests.jl")))
    end
    println("\n", @doc find_peaks)
end

# ---- use the package on a synthetic measurement ----
rng = MersenneTwister(7)
E = collect(range(0, 20; length=801))
signal = @. 50exp(-(E - 6.2)^2 / 0.08) + 30exp(-(E - 13.5)^2 / 0.3) + 5 + 0.3E
raw = Spectrum(E, signal .+ 2 .* randn(rng, length(E)))
sm = smooth(raw, 6)
println(raw, " → peaks in raw data: ", length(find_peaks(raw; prominence=5)),
        ", after smoothing: ", round.(find_peaks(sm; prominence=5); digits=2))
println("integrated intensity: raw ", round(integrate(raw); digits=1), ", smoothed ", round(integrate(sm); digits=1))
```

**The package files.** The driver keeps every file's contents in a `Dict` and writes them into a fresh directory created by `mktempdir` (deleted automatically at the end of the do-block). Inside the stored strings, `\"\"\"` produces the triple quotes of the docstrings. The main file `src/Spectra.jl` only declares the API (`export`) and `include`s the implementation files, the standard package structure of section 12.2.

**Loading.** A registered or `] develop`ed package would be loaded with `using Spectra` after Pkg makes it known to the environment. Here, to stay self-contained (and avoid precompiling into a read-only depot on the course's server), the driver `include`s the main file directly, which defines `Main.Spectra`, and then `using .Spectra`. Because these happen inside a function (the do-block), `@eval` evaluates the `using` and the test `include` at the top level, where such statements are allowed.

**Validation and types.** The inner constructor of `Spectrum` checks lengths, size and monotonic energies, and stores `Vector{Float64}` copies, so every function can assume a valid spectrum.

**The algorithms.** `smooth` is a moving average with a window that shrinks at the edges, using views to avoid copying. `find_peaks` uses **topographic prominence**: walk left and right from each local maximum while the signal stays below the peak, record the lowest point on each side, and accept the peak if it rises at least `prominence` above the higher of those two minima. Noise creates many tiny local maxima, and prominence is what filters them out (this is how `scipy.signal.find_peaks` and Peaks.jl work). `integrate` is the trapezoidal rule.

**The tests** follow section 12.4: exact cases (constants and linear functions for the trapezoid rule), a known integral (∫e^{−x²} = √π), invariants (smoothing preserves constants, w = 0 changes nothing), the error cases, and peak finding at two prominence thresholds.

**The demonstration** adds noise to two Gaussian peaks on a sloped background: the raw data contain hundreds of tiny local maxima, and the prominence threshold alone can't reliably separate noise from signal, but after smoothing, a prominence of 5 finds exactly the two physical peaks near 6.2 and 13.5. Smoothing preserves the integrated intensity, as the moving average's test promised.
:::
