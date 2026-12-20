# Julia Mastery: Julia from first principles to high-performance scientific computing

An interactive course in Julia, from a first program to multiple dispatch, type-stable high-performance code, parallel computing, numerical methods and two research-style capstones (molecular dynamics and exact diagonalization of the Hubbard model). Every example runs in the browser with Julia 1.11, every concept has a quiz and an auto-graded coding exercise, and every module ends with a substantial project with a line-by-line solution.

**Website:** https://gokaran-shukla.github.io/julia-course/

## What makes it different

- **29 modules, about 260 hours**, weighted towards what separates fast, generic, composable Julia from code that merely works: the type system, multiple dispatch, type stability, allocation-free inner loops and working with arrays without copying them.
- **Run every example in the browser** (Julia 1.11 through Compiler Explorer): change the code, break it on purpose and read Julia's error messages and timings. Examples use only the standard library, so they behave exactly as on your own machine.
- **58 auto-graded exercises**: write the code in the page, press ▶ Run tests, see which checks pass; then read the line-by-line solution. Progress is saved in the browser.
- **59 quizzes** (single and multiple answer) with explanations, a **Practice Arena** with spaced repetition, and **challenge questions** with full answers in every module.
- **9 step-by-step memory diagrams** (bindings and mutation, argument passing, the call stack, shared references from `fill`, slices versus views, inline versus referenced struct storage, boxed numbers, the adjoint wrapper, the CSC sparse format) and **interactive widgets**: integer and floating-point bits, column-major layout, array slicing, cache behaviour, Amdahl's law.
- **29 projects** with complete, explained solutions, from a reverse-Polish calculator and an ASCII ray tracer to a units system built on type parameters, an `@einsum` macro, an N-body optimisation, planetary orbits, the Ising model, Levenberg–Marquardt fitting with home-made automatic differentiation, a Poisson solver, a Lennard-Jones liquid and the Hubbard model.
- **Science first.** Part IV and the capstones are written for physicists, chemists and engineers: linear algebra, numerical methods, ODEs and PDEs, Monte Carlo with honest error bars, optimisation, sparse and Krylov methods, each validated against exact results.
- **Everything is tested.** A checker runs every runnable example (expected errors and warnings included) and every exercise solution against its tests, and verifies that no starter code already passes.

## Syllabus

**Part I · Foundations**

| # | Module | Project | Time |
|---|---|---|---|
| 01 | [How Julia Works](https://gokaran-shukla.github.io/julia-course/modules/01-how-julia-works.html) | a reverse-Polish-notation calculator that reads commands from standard input | 8 h |
| 02 | [Numbers, Types and Variables](https://gokaran-shukla.github.io/julia-course/modules/02-numbers-types-variables.html) | a floating-point laboratory that measures machine constants and finds where the harmonic series "converges" | 9 h |
| 03 | [Control Flow and Functions](https://gokaran-shukla.github.io/julia-course/modules/03-control-flow-and-functions.html) | a number-theory toolkit with a sieve, factorisation, twin primes and Goldbach's conjecture | 9 h |
| 04 | [Strings and Text](https://gokaran-shukla.github.io/julia-course/modules/04-strings-and-text.html) | a reader for XYZ molecule files that reports the chemical formula, molar mass, centre of mass and bonds | 7 h |
| 05 | [Collections: Arrays, Tuples, Dictionaries and Sets](https://gokaran-shukla.github.io/julia-course/modules/05-collections.html) | grouping and analysing resistance measurements to find superconducting transition temperatures | 9 h |
| 06 | [Arrays in Depth](https://gokaran-shukla.github.io/julia-course/modules/06-arrays-in-depth.html) | heat diffusion on a 2-D plate with an explicit finite-difference scheme | 8 h |

**Part II · The Julia Way**

| # | Module | Project | Time |
|---|---|---|---|
| 07 | [Composite Types](https://gokaran-shukla.github.io/julia-course/modules/07-composite-types.html) | an ASCII ray tracer built from Vec3, Ray, Sphere, Light and Camera types | 9 h |
| 08 | [The Type System](https://gokaran-shukla.github.io/julia-course/modules/08-the-type-system.html) | a units-of-measurement system where dimensions are type parameters and dimensional mistakes become method errors | 10 h |
| 09 | [Multiple Dispatch](https://gokaran-shukla.github.io/julia-course/modules/09-multiple-dispatch.html) | a symbolic differentiator whose derivative and simplification rules are methods | 10 h |
| 10 | [Interfaces and Generic Programming](https://gokaran-shukla.github.io/julia-course/modules/10-interfaces-and-generic-programming.html) | a symmetric tridiagonal matrix type with an O(n) solver, used for the 1-D Poisson equation | 9 h |
| 11 | [Error Handling](https://gokaran-shukla.github.io/julia-course/modules/11-error-handling.html) | a fault-tolerant batch runner that classifies failures, retries transient errors and reports a summary | 7 h |
| 12 | [Modules, Packages and Projects](https://gokaran-shukla.github.io/julia-course/modules/12-modules-packages-projects.html) | building and testing a small spectral-analysis package, file by file, in a temporary directory | 8 h |
| 13 | [Functional Programming and Higher-Order Functions](https://gokaran-shukla.github.io/julia-course/modules/13-functional-programming.html) | a composable signal-processing pipeline that cleans a noisy pulse train and measures its frequency | 8 h |

**Part III · Performance**

| # | Module | Project | Time |
|---|---|---|---|
| 14 | [How Julia Compiles](https://gokaran-shukla.github.io/julia-course/modules/14-how-julia-compiles.html) | a compilation profiler that separates compile time from run time and flags functions whose return type can't be inferred | 9 h |
| 15 | [Writing Fast Julia](https://gokaran-shukla.github.io/julia-course/modules/15-writing-fast-julia.html) | optimising an N-body gravity simulation step by step, from a naive version to a fast one, verifying energy conservation at each step | 11 h |
| 16 | [Memory and Allocation](https://gokaran-shukla.github.io/julia-course/modules/16-memory-and-allocation.html) | a streaming statistics engine that processes millions of values in constant memory, compared with the load-everything approach | 8 h |
| 17 | [Metaprogramming](https://gokaran-shukla.github.io/julia-course/modules/17-metaprogramming.html) | an @einsum macro that turns Einstein-summation notation into efficient nested loops | 9 h |
| 18 | [Parallel and Concurrent Computing](https://gokaran-shukla.github.io/julia-course/modules/18-parallel-and-concurrent-computing.html) | a reproducible parallel Monte Carlo engine that estimates π and the volume of high-dimensional balls, with measured speed-up | 9 h |

**Part IV · Scientific Computing**

| # | Module | Project | Time |
|---|---|---|---|
| 19 | [Linear Algebra](https://gokaran-shukla.github.io/julia-course/modules/19-linear-algebra.html) | the finite-difference Schrödinger equation — energy levels of the particle in a box and the harmonic oscillator, convergence with grid spacing, and a hand-written shift-and-invert eigensolver | 9 h |
| 20 | [Numerical Methods](https://gokaran-shukla.github.io/julia-course/modules/20-numerical-methods.html) | the large-amplitude pendulum — its period as an elliptic integral computed three ways, and the amplitude at which the period is 10 % longer than the small-angle value | 9 h |
| 21 | [Differential Equations](https://gokaran-shukla.github.io/julia-course/modules/21-differential-equations.html) | planetary orbits — RK4, adaptive Dormand–Prince and Verlet compared over a thousand orbits, and the perihelion precession caused by a relativistic correction | 10 h |
| 22 | [Random Numbers, Statistics and Monte Carlo](https://gokaran-shukla.github.io/julia-course/modules/22-random-statistics-monte-carlo.html) | the two-dimensional Ising model — magnetisation, energy and specific heat across the phase transition, with honest error bars | 9 h |
| 23 | [Optimization and Automatic Differentiation](https://gokaran-shukla.github.io/julia-course/modules/23-optimization-and-autodiff.html) | fitting a damped oscillation to noisy data with Levenberg–Marquardt, using Jacobians from your own dual numbers, with parameter uncertainties | 9 h |
| 24 | [Sparse Matrices and Iterative Solvers](https://gokaran-shukla.github.io/julia-course/modules/24-sparse-and-iterative-solvers.html) | electrostatics in a box — the 2D Poisson equation with direct, CG and preconditioned CG solvers, scaling with grid size, and the vibration modes of a drum by Lanczos | 8 h |

**Part V · Data and Interoperability**

| # | Module | Project | Time |
|---|---|---|---|
| 25 | [Data, Files and Dates](https://gokaran-shukla.github.io/julia-course/modules/25-data-files-and-dates.html) | a sensor-log pipeline — parse a messy timestamped CSV with malformed lines and gaps, aggregate it per hour, and write a summary, a TOML report and a verified binary checkpoint | 7 h |
| 26 | [Interoperability](https://gokaran-shukla.github.io/julia-course/modules/26-interoperability.html) | calling Fortran BLAS and the C library directly — ddot, daxpy and dgemv wrappers validated against Julia, and qsort on an array of C-compatible structs | 7 h |

**Part VI · Capstones and Practice**

| # | Module | Project | Time |
|---|---|---|---|
| 27 | [Capstone: Molecular Dynamics](https://gokaran-shukla.github.io/julia-course/modules/27-capstone-molecular-dynamics.html) | a 3D Lennard-Jones liquid with equilibration, an energy-conserving production run, g(r), mean squared displacement and timing of the naive and cell-list force loops | 14 h |
| 28 | [Capstone: Quantum Lattice Models](https://gokaran-shukla.github.io/julia-course/modules/28-capstone-quantum-lattice-models.html) | the half-filled Hubbard ring — ground-state energy from weak to strong coupling, the free-fermion and Heisenberg limits, double occupancy, antiferromagnetic spin correlations, and the opening of the Mott charge gap | 14 h |
| 29 | [Julia in Practice](https://gokaran-shukla.github.io/julia-course/modules/29-julia-in-practice.html) | turning a numerical routine into a small, documented, tested, logged module with a test suite that runs in one call | 6 h |

## How to use it

1. Open the website and start with [Module 1](https://gokaran-shukla.github.io/julia-course/modules/01-how-julia-works.html), or jump to any module: the study plan on the home page lists the prerequisites.
2. Run every example, predict its output first, and modify it.
3. Solve each exercise until all its tests pass, then read the solution.
4. Build each module's project yourself before opening the solution.
5. Install Julia locally with [juliaup](https://github.com/JuliaLang/juliaup) and work in the REPL and VS Code alongside the course. The online runner has a 20-second limit and a single thread; examples marked *heavy* may exceed the limit online but run in seconds on your machine.

## Repository layout

| Path | Contents |
|---|---|
| `content/` | the course source: one Markdown file per module, the study plan and the cheat sheet |
| `tools/build.py` | generates the static website in `docs/` |
| `tools/check.py` | runs every example and exercise locally with `julia` |
| `assets/` | the in-browser runner, widgets, memory-diagram player, test harness and styles |
| `docs/` | the generated website served by GitHub Pages; `docs/_check.html` runs the same checks against the online runner |

Rebuild and check everything with:

```bash
python3 tools/build.py
python3 tools/check.py            # or a subset: python3 tools/check.py 07,19
```

## Author

**Gokaran Shukla** · https://gokaran-shukla.github.io

## Licence

See [LICENSE](LICENSE).
